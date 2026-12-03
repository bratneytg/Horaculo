"""Datos que enseña el panel. Solo estado y metadatos: nunca el contenido de tus relatos."""
from __future__ import annotations

import json
import os
import platform
import resource
import shutil
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..ai import models_cfg
from ..ai.client import estimate_cost, is_mock
from ..config import get_settings
from ..dbcheck import quick
from ..models import (
    AIUsage, AudioClip, AuthEvent, AuthSession, Device, Entry, Job, ProfileVersion, Question, Scenario, now,
)

STARTED = time.time()
ESTADO_DIR = Path(os.environ.get("HORACULO_ESTADO_DIR", "/estado"))
TASK_LABEL = {t: label for t, (_, label) in models_cfg.TASKS.items()}
JOB_LABEL = {"transcribe": "Transcripción", "analyze_entry": "Análisis de entrada", "questions": "Preguntas",
             "profile": "Perfil", "scenario": "Simulación"}


def _key_hint(key: str) -> str:
    return f"{key[:10]}…{key[-4:]}" if len(key) > 16 else ("(vacía)" if not key else "(muy corta)")


def _meminfo() -> dict:
    out = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, v = line.split(":", 1)
            out[k] = int(v.split()[0]) * 1024
    except OSError:
        pass
    return out


def _host(data_dir: Path) -> dict:
    mem = _meminfo()
    try:
        load = [round(x, 2) for x in os.getloadavg()]
    except OSError:
        load = None
    try:
        du = shutil.disk_usage(str(data_dir))
        disk = {"total": du.total, "free": du.free}
    except OSError:
        disk = None
    return {"cpus": os.cpu_count() or 1, "load": load, "mem_total": mem.get("MemTotal"),
            "mem_available": mem.get("MemAvailable"), "disk": disk}


def _dir_size(p: Path) -> int:
    total = 0
    if p.exists():
        for f in p.rglob("*"):
            try:
                if f.is_file():
                    total += f.stat().st_size
            except OSError:
                pass
    return total


def _update_state() -> dict | None:
    f = ESTADO_DIR / "actualizacion.json"
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return None


def overview(db: Session) -> dict:
    s = get_settings()
    t_now = now()
    cfg = models_cfg.current(db)

    # --- IA: uso de los últimos 30 días -------------------------------------
    since = t_now - timedelta(days=30)
    rows = db.scalars(select(AIUsage).where(AIUsage.ts >= since, AIUsage.mock.is_(False))).all()
    by_model: dict[str, dict] = defaultdict(lambda: {"calls": 0, "input": 0, "output": 0, "cost": 0.0})
    by_task: dict[str, dict] = defaultdict(lambda: {"calls": 0, "cost": 0.0})
    by_day: dict[str, float] = defaultdict(float)
    month_start = t_now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    month_cost = 0.0
    for r in rows:
        c = estimate_cost(r.model, r.input_tokens, r.output_tokens, r.cache_read_tokens, r.cache_write_tokens)
        m = by_model[r.model]
        m["calls"] += 1
        m["input"] += r.input_tokens + r.cache_read_tokens + r.cache_write_tokens
        m["output"] += r.output_tokens
        m["cost"] += c
        k = r.kind if r.kind in TASK_LABEL else "otros"
        by_task[k]["calls"] += 1
        by_task[k]["cost"] += c
        ts = r.ts if r.ts.tzinfo else r.ts.replace(tzinfo=timezone.utc)
        by_day[ts.date().isoformat()] += c
        if ts >= month_start:
            month_cost += c
    days = [(t_now.date() - timedelta(days=i)).isoformat() for i in range(29, -1, -1)]

    # --- Trabajos -----------------------------------------------------------
    week = t_now - timedelta(days=7)
    job_counts = dict(db.execute(
        select(Job.status, func.count()).where(Job.created_at >= week).group_by(Job.status)).all())
    active = db.scalars(select(Job).where(Job.status.in_(["queued", "running"])).order_by(Job.created_at)).all()
    errors = db.scalars(select(Job).where(Job.status == "error").order_by(Job.created_at.desc()).limit(12)).all()

    def job_out(j: Job) -> dict:
        return {"kind": JOB_LABEL.get(j.kind, j.kind), "status": j.status, "progress": j.progress,
                "error": j.error, "created_at": j.created_at, "finished_at": j.finished_at}

    # --- Seguridad ------------------------------------------------------------
    day = t_now - timedelta(days=1)
    fails_24h = db.scalar(select(func.count()).select_from(AuthEvent).where(
        AuthEvent.ok.is_(False), AuthEvent.ts >= day)) or 0
    events = db.scalars(select(AuthEvent).order_by(AuthEvent.id.desc()).limit(25)).all()
    sessions = db.scalars(select(AuthSession).where(AuthSession.expires_at > t_now)
                          .order_by(AuthSession.last_seen.desc())).all()
    devices = db.scalars(select(Device).order_by(Device.created_at)).all()

    # --- Contenido (solo recuentos) -----------------------------------------
    count = lambda q: db.scalar(q) or 0  # noqa: E731
    pending_analysis = count(select(func.count()).select_from(Entry).where(
        Entry.private.is_(False), Entry.analysis.is_(None)))
    audio_failed = count(select(func.count()).select_from(AudioClip).where(
        AudioClip.status == "error", AudioClip.has_file.is_(True)))

    key = s.anthropic_api_key or ""
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {
        "app": {
            "commit": os.environ.get("HORACULO_COMMIT") or None,
            "built_at": os.environ.get("HORACULO_BUILT_AT") or None,
            "started_at": datetime.fromtimestamp(STARTED, timezone.utc),
            "uptime_s": int(time.time() - STARTED),
            "python": platform.python_version(),
            "rss_mb": round(usage.ru_maxrss / 1024),
            "update": _update_state(),
        },
        "host": _host(s.data_dir),
        "storage": {"audio": _dir_size(s.audio_dir), "models": _dir_size(s.models_dir)},
        "db": quick(),
        "counts": {
            "entries": count(select(func.count()).select_from(Entry)),
            "words": count(select(func.sum(Entry.word_count))),
            "profiles": count(select(func.count()).select_from(ProfileVersion)),
            "scenarios": count(select(func.count()).select_from(Scenario)),
            "questions_open": count(select(func.count()).select_from(Question).where(Question.status == "open")),
            "pending_analysis": pending_analysis,
            "audio_failed": audio_failed,
        },
        "ai": {
            "enabled": s.ai_enabled, "mock": is_mock(), "key_hint": _key_hint(key) if key else None,
            "tasks": [{"task": t, "label": label, "group": g, "model": cfg["models"][t],
                       "default": models_cfg.defaults()[t], "override": t in cfg["overrides"]}
                      for t, (g, label) in models_cfg.TASKS.items()],
            "known": models_cfg.KNOWN, "polish": cfg["polish"],
            "auto_analyze": s.auto_analyze,
            "month_cost": round(month_cost, 4),
            "by_model": sorted(({"model": k, **{kk: (round(vv, 4) if isinstance(vv, float) else vv)
                                                 for kk, vv in v.items()}} for k, v in by_model.items()),
                               key=lambda x: -x["cost"]),
            "by_task": [{"task": k, "label": TASK_LABEL.get(k, "Otros"), "calls": v["calls"],
                         "cost": round(v["cost"], 4)} for k, v in sorted(by_task.items(), key=lambda kv: -kv[1]["cost"])],
            "by_day": [{"day": d, "cost": round(by_day.get(d, 0.0), 4)} for d in days],
        },
        "voice": {"transcribe": s.transcribe, "whisper_model": s.whisper_model, "keep_audio": s.keep_audio,
                  "downloaded": _dir_size(s.models_dir) > 1_000_000},
        "jobs": {"week": job_counts, "active": [job_out(j) for j in active],
                 "errors": [job_out(j) for j in errors]},
        "security": {
            "fails_24h": fails_24h,
            "events": [{"event": e.event, "ok": e.ok, "ts": e.ts, "ip": e.ip} for e in events],
            "sessions": [{"id": x.token_hash[:12], "created_at": x.created_at, "last_seen": x.last_seen,
                          "ip": x.ip, "user_agent": (x.user_agent or "")[:120]} for x in sessions],
            "devices": [{"id": d.id, "name": d.name, "created_at": d.created_at, "last_used": d.last_used}
                        for d in devices],
        },
    }
