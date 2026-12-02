from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import jobs
from ..ai.services import simulate
from ..config import get_settings
from ..db import get_db
from ..domain import HORIZONS
from ..models import Scenario
from ..security import require_user

router = APIRouter(prefix="/api/scenarios", tags=["scenarios"], dependencies=[Depends(require_user)])


def sc_out(s: Scenario, full: bool = True) -> dict:
    d = {"id": s.id, "parent_id": s.parent_id, "status": s.status, "horizon": s.horizon,
         "situation": s.situation, "options": s.options, "created_at": s.created_at, "model": s.model,
         "title": (s.result or {}).get("title") or s.situation[:70]}
    if full:
        d["context"] = s.context
        d["result"] = s.result
    else:
        r = s.result or {}
        d["recommended"] = (r.get("recommendation") or {}).get("path_name")
        d["paths"] = len(r.get("paths", []))
    return d


class ScenarioIn(BaseModel):
    situation: str = Field(min_length=10, max_length=8000)
    options: list[str] = Field(default_factory=list, max_length=6)
    horizon: str = "6m"
    context: str | None = Field(None, max_length=4000)
    parent_id: int | None = None

    @field_validator("horizon")
    @classmethod
    def _h(cls, v: str) -> str:
        if v not in HORIZONS:
            raise ValueError("horizonte desconocido")
        return v

    @field_validator("options")
    @classmethod
    def _opts(cls, v: list[str]) -> list[str]:
        return [o.strip()[:300] for o in v if o.strip()]


@router.get("")
def list_scenarios(db: Session = Depends(get_db)):
    rows = db.scalars(select(Scenario).order_by(Scenario.id.desc()).limit(100)).all()
    return [sc_out(s, full=False) for s in rows]


@router.post("")
def create(body: ScenarioIn, db: Session = Depends(get_db)):
    if not get_settings().ai_enabled:
        raise HTTPException(400, "La IA no está configurada (falta ANTHROPIC_API_KEY)")
    if body.parent_id and not db.get(Scenario, body.parent_id):
        raise HTTPException(404, "Escenario padre no encontrado")
    sc = Scenario(situation=body.situation.strip(), options=body.options, horizon=body.horizon,
                  context=(body.context or "").strip() or None, parent_id=body.parent_id)
    db.add(sc)
    db.commit()
    job = jobs.submit(db, "scenario", simulate, ref_id=str(sc.id), scenario_id=sc.id)
    return {"scenario": sc_out(sc), "job_id": job.id}


@router.get("/{sid}")
def get(sid: int, db: Session = Depends(get_db)):
    s = db.get(Scenario, sid)
    if not s:
        raise HTTPException(404, "No existe")
    out = sc_out(s)
    out["children"] = [sc_out(c, full=False) for c in db.scalars(select(Scenario).where(Scenario.parent_id == s.id))]
    return out


@router.delete("/{sid}")
def delete(sid: int, db: Session = Depends(get_db)):
    s = db.get(Scenario, sid)
    if not s:
        raise HTTPException(404, "No existe")
    db.delete(s)
    db.commit()
    return {"ok": True}
