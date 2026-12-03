from __future__ import annotations

import json
from datetime import timedelta

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import select
from fastapi.responses import Response
from sqlalchemy.orm import Session

from .. import jobs
from ..config import get_settings
from ..db import get_db
from ..models import AudioClip, now
from ..security import require_user
from ..transcribe import delete_audio, load_audio, store_audio, transcribe_clip

router = APIRouter(prefix="/api/audio", tags=["audio"], dependencies=[Depends(require_user)])

ALLOWED = ("audio/webm", "audio/ogg", "audio/mpeg", "audio/mp4", "audio/x-m4a", "audio/m4a", "audio/wav",
           "audio/x-wav", "audio/wave", "audio/aac", "audio/flac", "video/webm", "video/mp4")
# Firmas de formato para no aceptar cualquier cosa con content-type de audio
MAGIC = (b"\x1a\x45\xdf\xa3", b"OggS", b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"RIFF", b"fLaC", b"\xff\xf1", b"\xff\xf9")


def _looks_like_audio(head: bytes) -> bool:
    return head.startswith(MAGIC) or head[4:8] == b"ftyp"


def clip_out(c: AudioClip) -> dict:
    return {"id": c.id, "status": c.status, "transcript": c.transcript, "title": c.title, "error": c.error,
            "duration": c.duration, "has_file": c.has_file, "entry_id": c.entry_id, "created_at": c.created_at,
            "auto": c.auto_entry is not None}


@router.get("/pending")
def pending(db: Session = Depends(get_db)):
    """Audios de los últimos 7 días que aún no son entrada: en curso o transcritos sin guardar."""
    rows = db.scalars(select(AudioClip).where(AudioClip.entry_id.is_(None), AudioClip.created_at > now() - timedelta(days=7))
                      .order_by(AudioClip.created_at.desc())).all()
    return [clip_out(c) for c in rows if c.status != "error" or c.has_file]


@router.post("")
async def upload(file: UploadFile = File(...), auto_entry: str | None = Form(None), db: Session = Depends(get_db)):
    s = get_settings()
    auto = None
    if auto_entry:
        from .entries import EntryIn
        try:
            # Se valida ya con un cuerpo provisional: el de verdad será la transcripción
            auto = EntryIn(**{**json.loads(auto_entry), "body": "-"}).model_dump(exclude={"body", "audio_id"})
        except (ValueError, ValidationError) as exc:
            raise HTTPException(422, f"Datos de la entrada no válidos: {exc}") from exc
    mime = (file.content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED:
        raise HTTPException(415, f"Formato no admitido ({mime or 'desconocido'})")
    limit = s.max_audio_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"El audio supera {s.max_audio_mb} MB")
    if len(data) < 64 or not _looks_like_audio(data[:16]):
        raise HTTPException(415, "El fichero no parece un audio válido")
    clip = AudioClip(mime=mime, size=len(data), auto_entry=auto)
    db.add(clip)
    db.flush()
    store_audio(clip.id, data)
    db.commit()
    job = jobs.submit(db, "transcribe", transcribe_clip, ref_id=clip.id, heavy=True, clip_id=clip.id)
    return {"clip": clip_out(clip), "job_id": job.id}


@router.get("/{clip_id}")
def get_clip(clip_id: str, db: Session = Depends(get_db)):
    c = db.get(AudioClip, clip_id)
    if not c:
        raise HTTPException(404, "No existe")
    return clip_out(c)


@router.get("/{clip_id}/file")
def get_file(clip_id: str, db: Session = Depends(get_db)):
    c = db.get(AudioClip, clip_id)
    if not c or not c.has_file:
        raise HTTPException(404, "Audio no disponible")
    return Response(load_audio(c.id), media_type=c.mime, headers={"Cache-Control": "no-store"})


@router.post("/{clip_id}/retry")
def retry(clip_id: str, db: Session = Depends(get_db)):
    c = db.get(AudioClip, clip_id)
    if not c or not c.has_file:
        raise HTTPException(404, "Audio no disponible")
    c.status = "pending"
    c.error = None
    db.commit()
    job = jobs.submit(db, "transcribe", transcribe_clip, ref_id=c.id, heavy=True, clip_id=c.id)
    return {"job_id": job.id}


@router.delete("/{clip_id}")
def delete_clip(clip_id: str, db: Session = Depends(get_db)):
    c = db.get(AudioClip, clip_id)
    if not c:
        raise HTTPException(404, "No existe")
    delete_audio(c.id)
    db.delete(c)
    db.commit()
    return {"ok": True}
