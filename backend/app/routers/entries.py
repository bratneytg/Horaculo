from __future__ import annotations

import re
import unicodedata
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import jobs
from ..ai.services import analyze_entry
from ..config import get_settings
from ..db import get_db
from ..domain import CATEGORIES, PERIODS, entry_xp
from ..models import AudioClip, Entry, Question, User, now
from ..security import require_user

router = APIRouter(prefix="/api/entries", tags=["entries"], dependencies=[Depends(require_user)])

MAX_BODY = 60_000


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def entry_out(e: Entry, full: bool = True) -> dict:
    d = {
        "id": e.id, "kind": e.kind, "category": e.category, "period": e.period,
        "intensity": e.intensity, "valence": e.valence, "private": e.private,
        "title": e.title, "question": e.question, "tags": e.tags or [],
        "word_count": e.word_count, "xp": e.xp, "created_at": e.created_at, "updated_at": e.updated_at,
        "analyzed": e.analyzed_at is not None,
    }
    a = e.analysis or {}
    if full:
        d["body"] = e.body
        d["analysis"] = e.analysis
    else:
        d["excerpt"] = e.body[:220] + ("…" if len(e.body) > 220 else "")
        d["summary"] = a.get("summary")
        d["insight_labels"] = [{"label": i["label"], "polarity": i["polarity"], "type": i["type"]}
                               for i in a.get("insights", [])[:5]]
    return d


class EntryIn(BaseModel):
    kind: Literal["question", "story", "audio"] = "story"
    category: str = "otros"
    period: str = "presente"
    intensity: int = Field(3, ge=1, le=5)
    valence: int = Field(0, ge=-2, le=2)
    private: bool = False
    title: str | None = Field(None, max_length=200)
    question: str | None = Field(None, max_length=1000)
    question_id: int | None = None
    audio_id: str | None = Field(None, max_length=32)
    body: str = Field(min_length=1, max_length=MAX_BODY)
    tags: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("category")
    @classmethod
    def _cat(cls, v: str) -> str:
        if v not in CATEGORIES:
            raise ValueError("categoría desconocida")
        return v

    @field_validator("period")
    @classmethod
    def _period(cls, v: str) -> str:
        if v not in PERIODS:
            raise ValueError("etapa desconocida")
        return v

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str]) -> list[str]:
        return [t.strip()[:40] for t in v if t.strip()]


def _maybe_analyze(db: Session, e: Entry) -> str | None:
    s = get_settings()
    if e.private or not s.ai_enabled or not s.auto_analyze:
        return None
    return jobs.submit(db, "analyze_entry", analyze_entry, ref_id=str(e.id), entry_id=e.id).id


@router.get("")
def list_entries(category: str | None = None, kind: str | None = None, q: str | None = None,
                 limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    stmt = select(Entry).order_by(Entry.created_at.desc())
    if category:
        stmt = stmt.where(Entry.category == category)
    if kind:
        stmt = stmt.where(Entry.kind == kind)
    rows = db.scalars(stmt).all()
    if q:
        needle = _fold(q.strip())
        rows = [e for e in rows if needle in _fold(" ".join(filter(None, [e.title, e.question, e.body, " ".join(e.tags or [])])))]
    total = len(rows)
    limit = max(1, min(limit, 200))
    return {"total": total, "items": [entry_out(e, full=False) for e in rows[offset:offset + limit]]}


@router.post("")
def create_entry(body: EntryIn, db: Session = Depends(get_db), user: User = Depends(require_user)):
    e, job_id = save_entry(db, body)
    return {"entry": entry_out(e), "job_id": job_id, "xp_gained": e.xp}


def save_entry(db: Session, body: EntryIn) -> tuple[Entry, str | None]:
    """Crea la entrada, marca la pregunta como respondida, enlaza el audio y lanza el análisis."""
    words = len(re.findall(r"\w+", body.body))
    e = Entry(kind=body.kind, category=body.category, period=body.period, intensity=body.intensity,
              valence=body.valence, private=body.private, title=body.title or None, question=body.question,
              body=body.body.strip(), tags=body.tags, word_count=words, xp=entry_xp(words, body.kind))
    db.add(e)
    db.flush()
    if body.question_id:
        qrow = db.get(Question, body.question_id)
        if qrow:
            qrow.status = "answered"
            qrow.entry_id = e.id
            if not e.question:
                e.question = qrow.text
    if body.audio_id:
        clip = db.get(AudioClip, body.audio_id)
        if clip:
            clip.entry_id = e.id
    db.commit()
    return e, _maybe_analyze(db, e)


@router.get("/{entry_id}")
def get_entry(entry_id: int, db: Session = Depends(get_db)):
    e = db.get(Entry, entry_id)
    if not e:
        raise HTTPException(404, "No existe")
    out = entry_out(e)
    clip = db.scalars(select(AudioClip).where(AudioClip.entry_id == e.id)).first()
    out["audio"] = {"id": clip.id, "has_file": clip.has_file, "duration": clip.duration} if clip else None
    return out


class EntryPatch(BaseModel):
    category: str | None = None
    period: str | None = None
    intensity: int | None = Field(None, ge=1, le=5)
    valence: int | None = Field(None, ge=-2, le=2)
    private: bool | None = None
    title: str | None = Field(None, max_length=200)
    body: str | None = Field(None, min_length=1, max_length=MAX_BODY)
    tags: list[str] | None = Field(None, max_length=20)
    reanalyze: bool = False


@router.patch("/{entry_id}")
def update_entry(entry_id: int, body: EntryPatch, db: Session = Depends(get_db)):
    e = db.get(Entry, entry_id)
    if not e:
        raise HTTPException(404, "No existe")
    if body.category is not None:
        if body.category not in CATEGORIES:
            raise HTTPException(400, "categoría desconocida")
        e.category = body.category
    if body.period is not None:
        if body.period not in PERIODS:
            raise HTTPException(400, "etapa desconocida")
        e.period = body.period
    for f in ("intensity", "valence", "private", "title", "tags"):
        v = getattr(body, f)
        if v is not None:
            setattr(e, f, v)
    if body.body is not None and body.body.strip() != e.body:
        e.body = body.body.strip()
        e.word_count = len(re.findall(r"\w+", e.body))
    if e.private:
        e.analysis = None
        e.analyzed_at = None
        for i in list(e.insights):
            db.delete(i)
    e.updated_at = now()
    db.commit()
    job_id = _maybe_analyze(db, e) if body.reanalyze else None
    return {"entry": entry_out(e), "job_id": job_id}


@router.post("/{entry_id}/analyze")
def reanalyze(entry_id: int, db: Session = Depends(get_db)):
    e = db.get(Entry, entry_id)
    if not e:
        raise HTTPException(404, "No existe")
    if e.private:
        raise HTTPException(400, "Las entradas privadas no se envían a la IA")
    if not get_settings().ai_enabled:
        raise HTTPException(400, "La IA no está configurada")
    job = jobs.submit(db, "analyze_entry", analyze_entry, ref_id=str(e.id), entry_id=e.id)
    return {"job_id": job.id}


@router.delete("/{entry_id}")
def delete_entry(entry_id: int, db: Session = Depends(get_db)):
    from ..transcribe import delete_audio

    e = db.get(Entry, entry_id)
    if not e:
        raise HTTPException(404, "No existe")
    for clip in db.scalars(select(AudioClip).where(AudioClip.entry_id == e.id)):
        delete_audio(clip.id)
        db.delete(clip)
    db.delete(e)
    db.commit()
    return {"ok": True}
