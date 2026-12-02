"""Pruebas: catálogo, sesiones (empezar, guardar, terminar), resultados, lecturas y experimentos."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import jobs
from ..ai.pruebas import design_experiment, read_test
from ..config import get_settings
from ..db import get_db
from ..domain import entry_xp
from ..models import CustomTest, Entry, Job, TestSession, now
from ..psico import GROUPS, INSTRUMENTS, RECOMMENDED_ORDER, AnswerError, fields, n_fields, public_definition, score, summary_card
from ..psico.context import definition_for
from ..security import require_user
from .entries import _maybe_analyze

router = APIRouter(prefix="/api/pruebas", tags=["pruebas"], dependencies=[Depends(require_user)])

MAX_ANSWERS_BYTES = 400_000
OPEN_ONE_ENTRY = {"frases"}  # todas las respuestas en una sola entrada


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _progress(defn: dict, answers: dict) -> dict:
    total = n_fields(defn)
    done = sum(1 for fid, *_ in fields(defn) if answers.get(fid) not in (None, ""))
    return {"answered": done, "total": total}


def _all_definitions(db: Session) -> list[dict]:
    out = list(INSTRUMENTS)
    for ct in db.scalars(select(CustomTest).order_by(CustomTest.id.desc())):
        out.append({**ct.definition, "id": f"exp{ct.id}"})
    return out


def _result_brief(ts: TestSession) -> dict:
    r = ts.result or {}
    return {"id": ts.id, "completed_at": ts.completed_at, "headline": r.get("headline"), "private": ts.private,
            "has_reading": ts.reading is not None,
            "key": [{"label": s["label"], "display": s["display"], "band": s["band"], "pct": s["pct"]}
                    for s in (r.get("scales") or [])[:4]]}


def _get_defn(db: Session, iid: str) -> dict:
    defn = definition_for(db, iid)
    if not defn:
        raise HTTPException(404, "Esa prueba no existe")
    return defn


# ------------------------------------------------------------------ catálogo
@router.get("")
def catalog(db: Session = Depends(get_db)):
    sessions = db.scalars(select(TestSession).order_by(TestSession.id.desc())).all()
    by_inst: dict[str, list[TestSession]] = {}
    for t in sessions:
        by_inst.setdefault(t.instrument, []).append(t)
    nowd = datetime.now(timezone.utc)
    items = []
    for defn in _all_definitions(db):
        rows = by_inst.get(defn["id"], [])
        done = [t for t in rows if t.status == "done"]
        prog = next((t for t in rows if t.status == "in_progress"), None)
        last = done[0] if done else None
        due = bool(last and defn.get("repeat_days") and nowd - _aware(last.completed_at) > timedelta(days=defn["repeat_days"]))
        items.append({
            **summary_card(defn),
            "runs": len(done),
            "last": _result_brief(last) if last else None,
            "in_progress": {"id": prog.id, **_progress(defn, prog.answers or {})} if prog else None,
            "due": due,
        })
    done_ids = {i["id"] for i in items if i["runs"]}
    nxt = next((i for i in RECOMMENDED_ORDER if i not in done_ids), None)
    if not nxt:
        overdue = [i for i in items if i["due"]]
        nxt = overdue[0]["id"] if overdue else None
    xp = sum(t.xp for t in sessions if t.status == "done")
    return {"groups": GROUPS, "items": items, "recommended": nxt, "done_count": len(done_ids),
            "total": len(INSTRUMENTS), "xp": xp, "ai_enabled": get_settings().ai_enabled}


@router.get("/ficha")
def ficha(db: Session = Depends(get_db)):
    """Lo último de cada prueba, en corto: para el perfil y el panel."""
    latest: dict[str, TestSession] = {}
    for t in db.scalars(select(TestSession).where(TestSession.status == "done").order_by(TestSession.completed_at.desc())):
        latest.setdefault(t.instrument, t)
    out = []
    for iid, t in latest.items():
        defn = definition_for(db, iid)
        if not defn:
            continue
        r = t.result or {}
        out.append({"instrument": iid, "name": defn["name"], "group": defn["group"], "icon": defn.get("icon"), **_result_brief(t),
                    "data": r.get("data") if iid in ("bigfive", "apego", "valores") else None})
    order = {k: i for i, k in enumerate(RECOMMENDED_ORDER)}
    out.sort(key=lambda x: order.get(x["instrument"], 999))
    return {"items": out}


# ------------------------------------------------------------------ una prueba
@router.get("/i/{iid}")
def instrument(iid: str, db: Session = Depends(get_db)):
    defn = _get_defn(db, iid)
    rows = db.scalars(select(TestSession).where(TestSession.instrument == iid).order_by(TestSession.id.desc())).all()
    prog = next((t for t in rows if t.status == "in_progress"), None)
    return {
        "definition": public_definition(defn),
        "history": [_result_brief(t) for t in rows if t.status == "done"],
        "in_progress": {"id": prog.id, "started_at": prog.started_at, **_progress(defn, prog.answers or {})} if prog else None,
    }


class StartIn(BaseModel):
    private: bool = False
    fresh: bool = False


def _session_out(ts: TestSession) -> dict:
    return {"id": ts.id, "instrument": ts.instrument, "status": ts.status, "private": ts.private,
            "answers": ts.answers or {}, "started_at": ts.started_at}


@router.post("/i/{iid}/start")
def start(iid: str, body: StartIn, db: Session = Depends(get_db)):
    _get_defn(db, iid)
    prog = db.scalars(select(TestSession).where(TestSession.instrument == iid, TestSession.status == "in_progress")
                      .order_by(TestSession.id.desc())).first()
    if prog and body.fresh:
        db.delete(prog)
        prog = None
    if prog:
        if body.private and not prog.private:
            prog.private = True
            db.commit()
        return _session_out(prog)
    custom_id = int(iid[3:]) if iid.startswith("exp") else None
    ts = TestSession(instrument=iid, custom_id=custom_id, private=body.private, answers={})
    db.add(ts)
    db.commit()
    return _session_out(ts)


class SaveIn(BaseModel):
    answers: dict
    private: bool | None = None


def _get_session(db: Session, sid: int) -> TestSession:
    ts = db.get(TestSession, sid)
    if not ts:
        raise HTTPException(404, "No existe")
    return ts


@router.put("/s/{sid}")
def save(sid: int, body: SaveIn, db: Session = Depends(get_db)):
    ts = _get_session(db, sid)
    if ts.status != "in_progress":
        raise HTTPException(400, "Esta prueba ya está terminada")
    if len(json.dumps(body.answers)) > MAX_ANSWERS_BYTES:
        raise HTTPException(413, "Demasiados datos")
    ts.answers = body.answers
    if body.private is not None:
        ts.private = body.private
    ts.updated_at = now()
    db.commit()
    return {"ok": True}


def _open_entries(db: Session, ts: TestSession, defn: dict, answers: dict) -> list[Entry]:
    """Las preguntas abiertas se guardan en el diario para que el oráculo las analice como relatos."""
    created = []
    tags = ["prueba", defn["name"]]
    if defn["id"] in OPEN_ONE_ENTRY:
        lines = []
        for fid, kind, it, _ in fields(defn):
            if kind == "text" and answers.get(fid):
                stem = it["text"].rstrip("…").rstrip(".")
                lines.append(f"{stem}… {answers[fid]}")
        if lines:
            body = "\n".join(lines)
            words = len(re.findall(r"\w+", body))
            created.append(Entry(kind="question", category="mente", period="atemporal", intensity=3, valence=0, private=ts.private,
                                 title=defn["name"], question=f"{defn['name']}: termina cada frase con lo primero que se te ocurra.",
                                 body=body, tags=tags, word_count=words, xp=entry_xp(words, "question")))
    else:
        for fid, kind, it, _ in fields(defn):
            if kind == "text" and answers.get(fid):
                body = answers[fid]
                words = len(re.findall(r"\w+", body))
                created.append(Entry(kind="question", category=it.get("category", "otros"), period=it.get("period", "presente"),
                                     intensity=3, valence=0, private=ts.private, question=it["text"], body=body, tags=tags,
                                     word_count=words, xp=entry_xp(words, "question")))
    for e in created:
        db.add(e)
    db.flush()
    return created


@router.post("/s/{sid}/complete")
def complete(sid: int, db: Session = Depends(get_db)):
    ts = _get_session(db, sid)
    if ts.status == "done":
        return {"session_id": ts.id, "result": ts.result, "jobs": []}
    defn = _get_defn(db, ts.instrument)
    try:
        clean, res = score(defn, ts.answers or {})
    except AnswerError as exc:
        raise HTTPException(400, str(exc)) from exc
    recent = db.scalars(select(TestSession).where(TestSession.instrument == ts.instrument, TestSession.status == "done",
                                                  TestSession.completed_at > now() - timedelta(hours=24))).first()
    ts.answers = clean
    ts.result = res
    ts.status = "done"
    ts.completed_at = now()
    ts.xp = 5 if recent else int(defn.get("xp", 20))
    job_ids = []
    if defn.get("visual") == "open":
        entries = _open_entries(db, ts, defn, clean)
        ts.entry_ids = [e.id for e in entries]
        res = {**res, "entries": [{"id": e.id, "question": e.question, "category": e.category} for e in entries]}
        ts.result = res
    db.commit()
    for e in db.scalars(select(Entry).where(Entry.id.in_(ts.entry_ids or []))):
        jid = _maybe_analyze(db, e)
        if jid:
            job_ids.append(jid)
    if defn.get("custom") and not ts.private and get_settings().ai_enabled:
        job_ids.append(jobs.submit(db, "test_reading", read_test, ref_id=str(ts.id), session_id=ts.id).id)
    return {"session_id": ts.id, "result": res, "xp_gained": ts.xp, "jobs": job_ids}


@router.delete("/s/{sid}")
def delete_session(sid: int, db: Session = Depends(get_db)):
    ts = _get_session(db, sid)
    db.delete(ts)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ resultados
@router.get("/r/{sid}")
def get_result(sid: int, db: Session = Depends(get_db)):
    ts = _get_session(db, sid)
    if ts.status != "done":
        raise HTTPException(400, "Esta prueba no está terminada")
    defn = _get_defn(db, ts.instrument)
    history = db.scalars(select(TestSession).where(TestSession.instrument == ts.instrument, TestSession.status == "done")
                         .order_by(TestSession.completed_at)).all()
    running = db.scalars(select(Job).where(Job.kind == "test_reading", Job.ref_id == str(ts.id),
                                           Job.status.in_(["queued", "running"]))).first()
    return {
        "id": ts.id, "instrument": ts.instrument, "private": ts.private, "completed_at": ts.completed_at, "xp": ts.xp,
        "definition": {**summary_card(defn), "source": defn.get("source"),
                       "hypotheses": [{"key": h["key"], "statement": h["statement"]} for h in defn.get("hypotheses", [])]},
        "result": ts.result, "reading": ts.reading, "reading_at": ts.reading_at,
        "reading_job": running.id if running else None,
        "history": [{"id": h.id, "completed_at": h.completed_at, "headline": (h.result or {}).get("headline"),
                     "scales": {s["key"]: s["pct"] for s in (h.result or {}).get("scales", [])}} for h in history],
    }


class ResultPatch(BaseModel):
    private: bool


@router.patch("/r/{sid}")
def patch_result(sid: int, body: ResultPatch, db: Session = Depends(get_db)):
    ts = _get_session(db, sid)
    ts.private = body.private
    if body.private:
        ts.reading = None
        ts.reading_at = None
    for e in db.scalars(select(Entry).where(Entry.id.in_(ts.entry_ids or []))):
        e.private = body.private
        if body.private:
            e.analysis = None
            e.analyzed_at = None
            for i in list(e.insights):
                db.delete(i)
    db.commit()
    return {"ok": True, "private": ts.private}


@router.post("/r/{sid}/lectura")
def reading(sid: int, db: Session = Depends(get_db)):
    ts = _get_session(db, sid)
    if ts.status != "done":
        raise HTTPException(400, "Esta prueba no está terminada")
    if ts.private:
        raise HTTPException(400, "Esta prueba es privada: no se envía a la IA")
    if not get_settings().ai_enabled:
        raise HTTPException(400, "La IA no está configurada")
    running = db.scalars(select(Job).where(Job.kind == "test_reading", Job.ref_id == str(ts.id),
                                           Job.status.in_(["queued", "running"]))).first()
    if running:
        return {"job_id": running.id}
    job = jobs.submit(db, "test_reading", read_test, ref_id=str(ts.id), session_id=ts.id)
    return {"job_id": job.id}


# ------------------------------------------------------------------ experimentos del oráculo
class ExperimentIn(BaseModel):
    focus: str | None = Field(None, max_length=500)


@router.post("/experimentos")
def new_experiment(body: ExperimentIn, db: Session = Depends(get_db)):
    if not get_settings().ai_enabled:
        raise HTTPException(400, "La IA no está configurada")
    running = db.scalars(select(Job).where(Job.kind == "experiment", Job.status.in_(["queued", "running"]))).first()
    if running:
        return {"job_id": running.id}
    job = jobs.submit(db, "experiment", design_experiment, focus=(body.focus or "").strip() or None)
    return {"job_id": job.id}


@router.delete("/experimentos/{cid}")
def delete_experiment(cid: int, db: Session = Depends(get_db)):
    ct = db.get(CustomTest, cid)
    if not ct:
        raise HTTPException(404, "No existe")
    db.execute(delete(TestSession).where(TestSession.custom_id == cid))
    db.delete(ct)
    db.commit()
    return {"ok": True}
