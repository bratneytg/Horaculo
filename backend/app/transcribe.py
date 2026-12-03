"""Transcripción local con faster-whisper: el audio nunca sale de tu servidor."""
from __future__ import annotations

import logging
import os
import tempfile
import threading
from pathlib import Path

from sqlalchemy.orm import Session

from .config import get_settings
from .crypto import vault
from .jobs import JobError, set_progress
from .models import AudioClip

log = logging.getLogger("horaculo.transcribe")
_model = None
_lock = threading.Lock()


def audio_path(clip_id: str) -> Path:
    return get_settings().audio_dir / f"{clip_id}.bin"


def store_audio(clip_id: str, data: bytes) -> None:
    p = audio_path(clip_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    blob = vault().encrypt_bytes(data, f"audio:{clip_id}")
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(blob)


def load_audio(clip_id: str) -> bytes:
    return vault().decrypt_bytes(audio_path(clip_id).read_bytes(), f"audio:{clip_id}")


def delete_audio(clip_id: str) -> None:
    p = audio_path(clip_id)
    if p.exists():
        size = p.stat().st_size
        with open(p, "r+b") as f:  # sobrescribe antes de borrar
            f.write(os.urandom(min(size, 64 * 1024 * 1024)))
        p.unlink()


def _get_model():
    global _model
    with _lock:
        if _model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise JobError("faster-whisper no está instalado en el servidor.") from exc
            s = get_settings()
            s.models_dir.mkdir(parents=True, exist_ok=True)
            _model = WhisperModel(s.whisper_model, device=s.whisper_device, compute_type=s.whisper_compute,
                                  download_root=str(s.models_dir))
        return _model


def _polish(raw: str, job_id: str | None) -> tuple[str, str | None]:
    """Puntuación y párrafos con Haiku (si hay IA y está activado). Nunca hace fallar la transcripción."""
    from .ai import models_cfg
    from .ai.services import polish_transcript

    if not get_settings().ai_enabled or not models_cfg.current()["polish"]:
        return raw, None
    set_progress(job_id, "Puliendo la transcripción…")
    try:
        return polish_transcript(raw, job_id=job_id)
    except Exception:  # noqa: BLE001
        log.exception("No se pudo pulir la transcripción; se guarda tal cual")
        return raw, None


def transcribe_clip(db: Session, *, job_id: str | None = None, clip_id: str) -> dict:
    s = get_settings()
    clip = db.get(AudioClip, clip_id)
    if not clip:
        raise JobError("El audio ya no existe.")
    if not s.transcribe:
        clip.status = "error"
        clip.error = "La transcripción está desactivada en este servidor."
        db.commit()
        raise JobError(clip.error)
    clip.status = "transcribing"
    db.commit()
    tmp = None
    try:
        set_progress(job_id, "Cargando el modelo de voz (la primera vez tarda en descargarse)…")
        model = _get_model()
        data = load_audio(clip_id)
        # Fichero temporal en RAM si existe /dev/shm; se borra siempre.
        tmpdir = "/dev/shm" if os.path.isdir("/dev/shm") else None
        fd, tmp = tempfile.mkstemp(suffix=".audio", dir=tmpdir)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        set_progress(job_id, "Transcribiendo…")
        segments, info = model.transcribe(tmp, language=s.whisper_language or None, vad_filter=True, beam_size=5)
        parts = []
        for seg in segments:
            parts.append(seg.text.strip())
            if info.duration:
                set_progress(job_id, f"Transcribiendo… {min(99, int(100 * seg.end / info.duration))}%")
        raw = " ".join(p for p in parts if p).strip()
        clip.duration = float(info.duration or 0)
        if not raw:
            raise JobError("No se ha reconocido voz en el audio (se conserva para que puedas reintentarlo).")
        clip.transcript, clip.title = _polish(raw, job_id)
        clip.status = "done"
        clip.error = None
        if not s.keep_audio:
            delete_audio(clip_id)
            clip.has_file = False
        db.commit()
        result = {"clip_id": clip_id}
        if clip.auto_entry and not clip.entry_id:
            set_progress(job_id, "Guardando tu entrada…")
            from .routers.entries import EntryIn, save_entry

            data = {**clip.auto_entry, "body": clip.transcript, "audio_id": clip.id}
            if not data.get("title") and clip.title:
                data["title"] = clip.title
            entry, _ = save_entry(db, EntryIn(**data))
            result["entry_id"] = entry.id
        return result
    except Exception as exc:
        clip.status = "error"
        clip.error = str(exc)[:300] if isinstance(exc, JobError) else "No se pudo transcribir el audio."
        db.commit()
        raise
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
