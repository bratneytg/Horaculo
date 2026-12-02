"""Trabajos en segundo plano (llamadas a Claude y transcripciones)."""
from __future__ import annotations

import json
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from sqlalchemy import update
from sqlalchemy.orm import Session

from .db import db_session
from .models import Job, now

log = logging.getLogger("horaculo.jobs")

_pools: dict[str, ThreadPoolExecutor] = {}


def _pool(heavy: bool) -> ThreadPoolExecutor:
    # IA: 2 en paralelo; transcripción (CPU intensiva): de una en una.
    name = "whisper" if heavy else "ai"
    if name not in _pools:
        _pools[name] = ThreadPoolExecutor(max_workers=1 if heavy else 2, thread_name_prefix=name)
    return _pools[name]


class JobError(Exception):
    """Error con mensaje apto para mostrar al usuario."""


def submit(db: Session, kind: str, fn: Callable[..., Any], *, ref_id: str | None = None,
           heavy: bool = False, **kwargs: Any) -> Job:
    job = Job(kind=kind, ref_id=ref_id)
    db.add(job)
    db.commit()
    _pool(heavy).submit(_run, job.id, fn, kwargs)
    return job


def set_progress(job_id: str | None, text: str) -> None:
    if not job_id:
        return
    with db_session() as db:
        db.execute(update(Job).where(Job.id == job_id).values(progress=text))
        db.commit()


def _run(job_id: str, fn: Callable[..., Any], kwargs: dict) -> None:
    with db_session() as db:
        db.execute(update(Job).where(Job.id == job_id).values(status="running"))
        db.commit()
    try:
        with db_session() as db:
            result = fn(db, job_id=job_id, **kwargs)
        with db_session() as db:
            db.execute(update(Job).where(Job.id == job_id).values(
                status="done", finished_at=now(), progress=None,
                result=json.dumps(result) if result is not None else None,
            ))
            db.commit()
    except Exception as exc:  # noqa: BLE001
        msg = str(exc) if isinstance(exc, JobError) else _public_error(exc)
        log.error("Job %s falló: %s\n%s", job_id, exc, traceback.format_exc())
        with db_session() as db:
            db.execute(update(Job).where(Job.id == job_id).values(
                status="error", finished_at=now(), error=msg[:500], progress=None,
            ))
            db.commit()


def _public_error(exc: Exception) -> str:
    name = type(exc).__name__
    msg = str(getattr(exc, "message", "") or exc).lower()
    if "Authentication" in name:
        return "La API key de Anthropic no es válida. Pruébala o cámbiala en el servidor con: bash scripts/servidor.sh ia cambiar"
    if "PermissionDenied" in name:
        return "Tu API key no tiene permiso para este modelo. Revisa con: bash scripts/servidor.sh ia"
    if "NotFound" in name:
        return "El modelo configurado no está disponible para tu API key. Revisa con: bash scripts/servidor.sh ia"
    if "credit" in msg or "billing" in msg or "balance" in msg:
        return "Tu cuenta de Anthropic no tiene saldo. Añádelo en console.anthropic.com (Plans & Billing)."
    if "RateLimit" in name:
        return "Límite de uso de la API alcanzado. Inténtalo en un rato."
    if "Overloaded" in name or "InternalServer" in name or "APIStatus" in name:
        return "La API de Claude no respondió bien. Vuelve a intentarlo."
    if "Connection" in name or "Timeout" in name:
        return "No se pudo conectar con la API de Claude."
    return "Error interno procesando la tarea (mira los logs del servidor)."


def recover_interrupted() -> None:
    with db_session() as db:
        db.execute(
            update(Job).where(Job.status.in_(["queued", "running"])).values(
                status="error", error="Interrumpido por un reinicio del servidor.", finished_at=now()
            )
        )
        db.commit()


def shutdown() -> None:
    for pool in _pools.values():
        pool.shutdown(wait=False, cancel_futures=True)
    _pools.clear()
