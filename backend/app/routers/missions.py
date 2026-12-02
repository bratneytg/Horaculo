from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..domain import CATEGORIES, MISSION_XP
from ..models import Mission, now
from ..security import require_user

router = APIRouter(prefix="/api/missions", tags=["missions"], dependencies=[Depends(require_user)])


def m_out(m: Mission) -> dict:
    return {"id": m.id, "source": m.source, "area": m.area, "priority": m.priority, "difficulty": m.difficulty,
            "status": m.status, "xp": m.xp, "title": m.title, "detail": m.detail, "why": m.why,
            "first_step": m.first_step, "profile_id": m.profile_id, "scenario_id": m.scenario_id,
            "created_at": m.created_at, "completed_at": m.completed_at}


@router.get("")
def list_missions(db: Session = Depends(get_db)):
    rows = db.scalars(select(Mission).where(Mission.status != "dismissed").order_by(Mission.id.desc())).all()
    order = {"alta": 0, "media": 1, "baja": 2}
    rows = sorted(rows, key=lambda m: (order.get(m.priority, 1), -m.id))
    return [m_out(m) for m in rows]


class MissionIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    detail: str | None = Field(None, max_length=2000)
    first_step: str | None = Field(None, max_length=500)
    area: str = "otros"
    priority: Literal["alta", "media", "baja"] = "media"
    difficulty: Literal["facil", "media", "dificil"] = "media"
    source: Literal["manual", "scenario"] = "manual"
    scenario_id: int | None = None


@router.post("")
def create(body: MissionIn, db: Session = Depends(get_db)):
    if body.area not in CATEGORIES:
        raise HTTPException(400, "área desconocida")
    m = Mission(source=body.source, area=body.area, priority=body.priority, difficulty=body.difficulty,
                xp=MISSION_XP[body.difficulty], title=body.title.strip(), detail=body.detail,
                first_step=body.first_step, scenario_id=body.scenario_id)
    db.add(m)
    db.commit()
    return m_out(m)


class MissionPatch(BaseModel):
    status: Literal["todo", "doing", "done", "dismissed"] | None = None
    priority: Literal["alta", "media", "baja"] | None = None


@router.patch("/{mid}")
def update(mid: int, body: MissionPatch, db: Session = Depends(get_db)):
    m = db.get(Mission, mid)
    if not m:
        raise HTTPException(404, "No existe")
    gained = 0
    if body.status:
        if body.status == "done" and m.status != "done":
            m.completed_at = now()
            gained = m.xp
        elif body.status != "done":
            m.completed_at = None
        m.status = body.status
    if body.priority:
        m.priority = body.priority
    db.commit()
    return {"mission": m_out(m), "xp_gained": gained}


@router.delete("/{mid}")
def delete(mid: int, db: Session = Depends(get_db)):
    m = db.get(Mission, mid)
    if not m:
        raise HTTPException(404, "No existe")
    db.delete(m)
    db.commit()
    return {"ok": True}
