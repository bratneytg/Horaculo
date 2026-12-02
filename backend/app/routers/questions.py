from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import jobs
from ..ai.services import generate_questions
from ..config import get_settings
from ..db import get_db
from ..domain import CATEGORIES
from ..models import Entry, Question
from ..question_bank import BANK
from ..security import require_user

router = APIRouter(prefix="/api/questions", tags=["questions"], dependencies=[Depends(require_user)])

SOURCE_ORDER = {"followup": 0, "ai": 1, "bank": 2}
DEPTH_ORDER = {"ligera": 0, "profunda": 1, "incomoda": 2}


def seed_bank(db: Session) -> None:
    have = set(db.scalars(select(Question.bank_key).where(Question.bank_key.is_not(None))))
    for key, cat, depth, text in BANK:
        if key not in have:
            db.add(Question(source="bank", bank_key=key, category=cat, depth=depth, text=text, status="open"))
    db.commit()


def q_out(q: Question, db: Session | None = None) -> dict:
    d = {"id": q.id, "text": q.text, "category": q.category, "depth": q.depth, "source": q.source,
         "rationale": q.rationale, "status": q.status, "created_at": q.created_at, "from_entry": None}
    if db is not None and q.from_entry_id:
        e = db.get(Entry, q.from_entry_id)
        if e:
            d["from_entry"] = {"id": e.id, "title": e.title or e.question or (e.body[:70] + ("…" if len(e.body) > 70 else ""))}
    return d


@router.get("/next")
def next_questions(category: str | None = None, limit: int = 12, db: Session = Depends(get_db)):
    stmt = select(Question).where(Question.status == "open")
    if category:
        stmt = stmt.where(Question.category == category)
    open_qs = db.scalars(stmt).all()
    counts = Counter(db.scalars(select(Entry.category)))
    n_entries = sum(counts.values())

    def key(q: Question):
        depth_penalty = DEPTH_ORDER.get(q.depth, 1) if n_entries < 8 else 0  # al principio, primero lo ligero
        return (SOURCE_ORDER.get(q.source, 3), counts.get(q.category, 0) + depth_penalty, -q.id)

    open_qs.sort(key=key)
    # variedad: no más de 2 seguidas de la misma categoría
    picked, per_cat = [], Counter()
    for q in open_qs:
        if per_cat[q.category] >= 2 and q.source == "bank":
            continue
        picked.append(q)
        per_cat[q.category] += 1
        if len(picked) >= limit:
            break
    return {"items": [q_out(q, db) for q in picked], "open_total": len(open_qs)}


@router.post("/{qid}/skip")
def skip(qid: int, db: Session = Depends(get_db)):
    q = db.get(Question, qid)
    if not q:
        raise HTTPException(404, "No existe")
    q.status = "skipped"
    db.commit()
    return {"ok": True}


@router.post("/reset-skipped")
def reset_skipped(db: Session = Depends(get_db)):
    for q in db.scalars(select(Question).where(Question.status == "skipped")):
        q.status = "open"
    db.commit()
    return {"ok": True}


class GenIn(BaseModel):
    count: int = Field(6, ge=1, le=12)
    category: str | None = None


@router.post("/generate")
def generate(body: GenIn, db: Session = Depends(get_db)):
    if not get_settings().ai_enabled:
        raise HTTPException(400, "La IA no está configurada")
    if body.category and body.category not in CATEGORIES:
        raise HTTPException(400, "categoría desconocida")
    job = jobs.submit(db, "questions", generate_questions, count=body.count, category=body.category)
    return {"job_id": job.id}
