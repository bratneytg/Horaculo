from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import jobs
from ..ai.services import synthesize_profile
from ..config import get_settings
from ..db import get_db
from ..models import Entry, Insight, Job, ProfileVersion
from ..psico.context import done_sessions
from ..security import require_user

router = APIRouter(prefix="/api", tags=["profile"], dependencies=[Depends(require_user)])


def _meta(db: Session, p: ProfileVersion) -> dict:
    since = db.scalar(select(func.count()).select_from(Entry).where(Entry.created_at > p.created_at, Entry.private.is_(False)))
    return {"id": p.id, "created_at": p.created_at, "model": p.model, "entry_count": p.entry_count,
            "new_entries_since": since or 0}


@router.get("/profile")
def get_profile(db: Session = Depends(get_db)):
    p = db.scalars(select(ProfileVersion).order_by(ProfileVersion.id.desc()).limit(1)).first()
    running = db.scalars(select(Job).where(Job.kind == "profile", Job.status.in_(["queued", "running"]))).first()
    if not p:
        return {"profile": None, "meta": None, "running_job": running.id if running else None}
    return {"profile": p.data, "meta": _meta(db, p), "running_job": running.id if running else None}


@router.get("/profile/history")
def history(db: Session = Depends(get_db)):
    rows = db.scalars(select(ProfileVersion).order_by(ProfileVersion.id)).all()
    return [{
        "id": p.id, "created_at": p.created_at, "entry_count": p.entry_count, "headline": p.data.get("headline"),
        "big_five": {b["trait"]: b["score"] for b in p.data.get("big_five", [])},
        "dimensions": {d["name"]: d["score"] for d in p.data.get("dimensions", [])},
        "strengths": len(p.data.get("strengths", [])), "weaknesses": len(p.data.get("weaknesses", [])),
    } for p in rows]


@router.get("/profile/{pid}")
def get_version(pid: int, db: Session = Depends(get_db)):
    p = db.get(ProfileVersion, pid)
    if not p:
        raise HTTPException(404, "No existe")
    return {"profile": p.data, "meta": _meta(db, p)}


@router.post("/profile/generate")
def generate(db: Session = Depends(get_db)):
    if not get_settings().ai_enabled:
        raise HTTPException(400, "La IA no está configurada (falta ANTHROPIC_API_KEY)")
    running = db.scalars(select(Job).where(Job.kind == "profile", Job.status.in_(["queued", "running"]))).first()
    if running:
        return {"job_id": running.id}
    n = db.scalar(select(func.count()).select_from(Entry).where(Entry.private.is_(False))) or 0
    n += len({t.instrument for t in done_sessions(db)})
    if n < 3:
        raise HTTPException(400, "Escribe al menos 3 entradas o completa pruebas (no privadas) antes de consultar al oráculo")
    job = jobs.submit(db, "profile", synthesize_profile)
    return {"job_id": job.id}


@router.get("/insights/summary")
def insights_summary(db: Session = Depends(get_db)):
    """Agrega las observaciones por etiqueta: lo que el oráculo va viendo antes del perfil completo."""
    agg: dict[tuple[str, str], dict] = {}
    by_type: dict[str, int] = defaultdict(int)
    for ins in db.scalars(select(Insight)):
        k = (ins.type, ins.label.strip().lower())
        a = agg.setdefault(k, {"type": ins.type, "label": ins.label, "count": 0, "pos": 0, "neg": 0, "entries": set()})
        a["count"] += 1
        a["entries"].add(ins.entry_id)
        if ins.polarity == "positivo":
            a["pos"] += 1
        elif ins.polarity == "negativo":
            a["neg"] += 1
        by_type[ins.type] += 1
    items = sorted(agg.values(), key=lambda a: (-a["count"], a["label"]))
    for a in items:
        a["entries"] = sorted(a["entries"])
        a["polarity"] = "positivo" if a["pos"] > a["neg"] else "negativo" if a["neg"] > a["pos"] else "neutro"
    return {"items": items[:80], "by_type": by_type, "total": sum(by_type.values())}
