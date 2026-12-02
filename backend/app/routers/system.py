from __future__ import annotations

import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from ..ai.client import estimate_cost, is_mock
from ..config import get_settings
from ..db import engine, get_db
from ..domain import CATEGORIES, HORIZONS, PERIODS, level_for
from ..models import (
    AIUsage, AuthEvent, AudioClip, Entry, Insight, Job, Mission, ProfileVersion, Question, Scenario, Setting, User,
)
from ..security import client_ip, log_event, require_user, verify_totp
from ..transcribe import delete_audio

router = APIRouter(prefix="/api", tags=["system"])
auth = [Depends(require_user)]


def _local_date(dt: datetime) -> date:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ZoneInfo(get_settings().tz)).date()


def _streaks(days: set[date]) -> tuple[int, int]:
    if not days:
        return 0, 0
    today = _local_date(datetime.now(timezone.utc))
    cur = 0
    d = today if today in days else today - timedelta(days=1)
    while d in days:
        cur += 1
        d -= timedelta(days=1)
    best, run, prev = 0, 0, None
    for d in sorted(days):
        run = run + 1 if prev and d - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = d
    return cur, best


@router.get("/meta")
def meta():
    """Catálogos para el frontend (no requiere sesión, no contiene datos personales)."""
    return {"categories": CATEGORIES, "periods": PERIODS, "horizons": HORIZONS}


@router.get("/stats", dependencies=auth)
def stats(db: Session = Depends(get_db)):
    entries = db.scalars(select(Entry).order_by(Entry.created_at)).all()
    by_cat = Counter(e.category for e in entries)
    days = {_local_date(e.created_at) for e in entries}
    cur_streak, best_streak = _streaks(days)
    missions_done = db.scalars(select(Mission).where(Mission.status == "done")).all()
    n_profiles = db.scalar(select(func.count()).select_from(ProfileVersion)) or 0
    n_scen = db.scalar(select(func.count()).select_from(Scenario).where(Scenario.status == "done")) or 0
    xp = sum(e.xp for e in entries) + sum(m.xp for m in missions_done) + n_profiles * 15 + n_scen * 5
    words = sum(e.word_count for e in entries)
    hard_answered = db.scalar(select(func.count()).select_from(Question).where(
        Question.status == "answered", Question.depth == "incomoda")) or 0
    n_audio = sum(1 for e in entries if e.kind == "audio")
    covered = sum(1 for c in CATEGORIES if c != "otros" and by_cat.get(c))
    achievements = [
        ("primera_luz", "Primera luz", "Escribe tu primera entrada", len(entries) >= 1),
        ("voz_propia", "Voz propia", "Graba tu primer relato de voz", n_audio >= 1),
        ("diez", "Diez verdades", "10 entradas", len(entries) >= 10),
        ("cincuenta", "Archivo vivo", "50 entradas", len(entries) >= 50),
        ("mapa", "Mapa completo", "Escribe en todas las áreas de vida", covered >= len(CATEGORIES) - 1),
        ("racha7", "Constancia", "Racha de 7 días", best_streak >= 7),
        ("racha30", "Ritual", "Racha de 30 días", best_streak >= 30),
        ("perfil", "Primer espejo", "Genera tu primer perfil", n_profiles >= 1),
        ("futuro", "Viajero del tiempo", "Haz tu primera simulación", n_scen >= 1),
        ("valiente", "Sin anestesia", "Responde 5 preguntas incómodas", hard_answered >= 5),
        ("cumplidor", "Del dicho al hecho", "Completa 5 misiones", len(missions_done) >= 5),
        ("novela", "Novela propia", "10.000 palabras escritas", words >= 10_000),
    ]
    last_profile = db.scalars(select(ProfileVersion).order_by(ProfileVersion.id.desc()).limit(1)).first()
    since_profile = sum(1 for e in entries if last_profile and e.created_at > last_profile.created_at) if last_profile else len(entries)
    recent_ins, seen_labels = [], set()
    for ins in db.scalars(select(Insight).order_by(Insight.id.desc()).limit(60)):
        k = ins.label.strip().lower()
        if k not in seen_labels:
            seen_labels.add(k)
            recent_ins.append(ins)
        if len(recent_ins) >= 10:
            break
    activity = Counter(_local_date(e.created_at).isoformat() for e in entries)
    from ..security import PASSWORD_ALERT
    alerts = sum(1 for ev in db.scalars(select(AuthEvent).where(
        AuthEvent.ok.is_(False), AuthEvent.event == "login", AuthEvent.ts > datetime.now(timezone.utc) - timedelta(days=7)))
        if ev.detail == PASSWORD_ALERT)
    return {
        "entries": len(entries), "words": words, "audio_entries": n_audio,
        "private_entries": sum(1 for e in entries if e.private),
        "by_category": {c: by_cat.get(c, 0) for c in CATEGORIES},
        "by_period": {p: sum(1 for e in entries if e.period == p) for p in PERIODS},
        "coverage": covered, "coverage_total": len(CATEGORIES) - 1,
        "streak": cur_streak, "best_streak": best_streak,
        "level": level_for(xp),
        "achievements": [{"key": k, "name": n, "desc": d, "unlocked": u} for k, n, d, u in achievements],
        "profiles": n_profiles, "scenarios": n_scen,
        "missions_done": len(missions_done),
        "missions_open": db.scalar(select(func.count()).select_from(Mission).where(Mission.status.in_(["todo", "doing"]))) or 0,
        "last_profile": {"id": last_profile.id, "created_at": last_profile.created_at,
                         "headline": last_profile.data.get("headline"),
                         "archetype": last_profile.data.get("archetype")} if last_profile else None,
        "entries_since_profile": since_profile,
        "recent_insights": [{"label": i.label, "type": i.type, "polarity": i.polarity, "entry_id": i.entry_id} for i in recent_ins],
        "activity": activity,
        "security_alerts": alerts,
        "valence_avg": round(sum(e.valence for e in entries) / len(entries), 2) if entries else 0,
    }


@router.get("/timeline", dependencies=auth)
def timeline(db: Session = Depends(get_db)):
    rows = db.scalars(select(Entry).order_by(Entry.created_at)).all()
    return [{"id": e.id, "period": e.period, "category": e.category, "valence": e.valence, "intensity": e.intensity,
             "title": e.title or (e.question or e.body)[:80], "kind": e.kind, "private": e.private,
             "created_at": e.created_at, "summary": (e.analysis or {}).get("summary")} for e in rows]


@router.get("/jobs/{job_id}", dependencies=auth)
def get_job(job_id: str, db: Session = Depends(get_db)):
    j = db.get(Job, job_id)
    if not j:
        raise HTTPException(404, "No existe")
    return {"id": j.id, "kind": j.kind, "status": j.status, "progress": j.progress, "ref_id": j.ref_id,
            "result": json.loads(j.result) if j.result else None, "error": j.error,
            "created_at": j.created_at, "finished_at": j.finished_at}


@router.get("/jobs", dependencies=auth)
def active_jobs(db: Session = Depends(get_db)):
    rows = db.scalars(select(Job).where(Job.status.in_(["queued", "running"])).order_by(Job.created_at)).all()
    return [{"id": j.id, "kind": j.kind, "status": j.status, "progress": j.progress, "ref_id": j.ref_id} for j in rows]


class AboutIn(BaseModel):
    name: str | None = Field(None, max_length=80)
    birth_year: int | None = Field(None, ge=1900, le=2100)
    context: str | None = Field(None, max_length=3000)


@router.get("/settings/about", dependencies=auth)
def get_about(db: Session = Depends(get_db)):
    st = db.get(Setting, "about")
    return st.value if st else {}


@router.put("/settings/about", dependencies=auth)
def put_about(body: AboutIn, db: Session = Depends(get_db)):
    st = db.get(Setting, "about")
    val = body.model_dump()
    if st:
        st.value = val
    else:
        db.add(Setting(key="about", value=val))
    db.commit()
    return val


def _key_hint(key: str) -> str:
    return f"{key[:14]}…{key[-4:]}" if len(key) > 24 else "(muy corta)"


@router.post("/ai/test", dependencies=auth)
def ai_test():
    """Comprueba la API key y que los dos modelos configurados existen (sin gastar tokens)."""
    s = get_settings()
    if is_mock():
        return {"ok": True, "mock": True, "message": "Modo demo: no se usa la API."}
    key = s.anthropic_api_key or ""
    out: dict = {"ok": False, "key_hint": _key_hint(key), "checks": []}
    if key.startswith("sk-ant-oat"):
        out["message"] = ("Esa clave es un token de suscripción (Claude Pro / Claude Code), no una clave de API. "
                          "Crea una en console.anthropic.com → API keys.")
        return out
    import anthropic

    client = anthropic.Anthropic(api_key=key, timeout=20.0, max_retries=0)
    for model in dict.fromkeys([s.model_deep, s.model_fast]):
        try:
            client.models.retrieve(model)
            out["checks"].append({"model": model, "ok": True})
        except anthropic.AuthenticationError:
            out["message"] = "Anthropic dice que la clave no es válida (401). Revisa que la copiaste entera o crea otra."
            return out
        except anthropic.PermissionDeniedError:
            out["checks"].append({"model": model, "ok": False, "error": "sin permiso para este modelo"})
        except anthropic.NotFoundError:
            out["checks"].append({"model": model, "ok": False, "error": "modelo no encontrado"})
        except anthropic.APIConnectionError:
            out["message"] = "El servidor no consigue conectar con api.anthropic.com."
            return out
        except anthropic.APIStatusError as exc:
            out["checks"].append({"model": model, "ok": False, "error": f"error {exc.status_code}"})
    out["ok"] = all(c["ok"] for c in out["checks"])
    out["message"] = "La clave funciona y los modelos están disponibles." if out["ok"] else "La clave funciona, pero algún modelo no está disponible."
    return out


@router.get("/ai/status", dependencies=auth)
def ai_status(db: Session = Depends(get_db)):
    s = get_settings()
    month_start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    rows = db.scalars(select(AIUsage).where(AIUsage.ts >= month_start, AIUsage.mock.is_(False))).all()
    cost = sum(estimate_cost(r.model, r.input_tokens, r.output_tokens, r.cache_read_tokens, r.cache_write_tokens) for r in rows)
    return {
        "enabled": s.ai_enabled, "mock": is_mock(), "model_deep": s.model_deep, "model_fast": s.model_fast,
        "auto_analyze": s.auto_analyze, "transcribe": s.transcribe, "whisper_model": s.whisper_model,
        "keep_audio": s.keep_audio,
        "month": {"calls": len(rows), "input_tokens": sum(r.input_tokens for r in rows),
                  "output_tokens": sum(r.output_tokens for r in rows), "cost_usd": round(cost, 3)},
    }


class CodeIn(BaseModel):
    code: str = Field(max_length=12)


@router.post("/export")
def export(body: CodeIn, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    if not verify_totp(user, body.code):
        raise HTTPException(400, "Código incorrecto")
    log_event(db, "export", True, client_ip(request))
    db.commit()
    data = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "about": (db.get(Setting, "about").value if db.get(Setting, "about") else {}),
        "entries": [{"id": e.id, "kind": e.kind, "category": e.category, "period": e.period, "intensity": e.intensity,
                     "valence": e.valence, "private": e.private, "title": e.title, "question": e.question, "body": e.body,
                     "tags": e.tags, "analysis": e.analysis, "created_at": e.created_at.isoformat()}
                    for e in db.scalars(select(Entry).order_by(Entry.id))],
        "profiles": [{"id": p.id, "created_at": p.created_at.isoformat(), "model": p.model, "data": p.data}
                     for p in db.scalars(select(ProfileVersion).order_by(ProfileVersion.id))],
        "scenarios": [{"id": s.id, "parent_id": s.parent_id, "situation": s.situation, "options": s.options,
                       "horizon": s.horizon, "context": s.context, "result": s.result, "created_at": s.created_at.isoformat()}
                      for s in db.scalars(select(Scenario).order_by(Scenario.id))],
        "missions": [{"title": m.title, "detail": m.detail, "area": m.area, "status": m.status, "difficulty": m.difficulty,
                      "created_at": m.created_at.isoformat()} for m in db.scalars(select(Mission))],
    }
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="horaculo-export.json"', "Cache-Control": "no-store"})


class WipeIn(BaseModel):
    code: str = Field(max_length=12)
    confirm: str


@router.post("/wipe")
def wipe(body: WipeIn, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    if body.confirm != "BORRAR TODO":
        raise HTTPException(400, "Escribe BORRAR TODO para confirmar")
    if not verify_totp(user, body.code):
        raise HTTPException(400, "Código incorrecto")
    for clip in db.scalars(select(AudioClip)):
        delete_audio(clip.id)
    for model in (Insight, AudioClip, Mission, Scenario, Entry, Question, ProfileVersion, Job, AIUsage, Setting):
        db.execute(delete(model))
    log_event(db, "wipe", True, client_ip(request))
    db.commit()
    with engine().connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("VACUUM"))
    from .questions import seed_bank
    seed_bank(db)
    return {"ok": True}
