"""Qué modelo de Claude hace cada tarea.

- Recogida de datos (barato y rápido, se usa mucho): análisis de cada entrada, preguntas nuevas
  y pulido de transcripciones → Haiku.
- Análisis profundo (pocas veces, donde más importa la calidad): perfil psicológico y simulador → Opus.

Los valores iniciales salen de la configuración (.env); el panel puede cambiarlos en caliente y se
guardan cifrados en la tabla de ajustes.
"""
from __future__ import annotations

import re
import threading
import time

from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import db_session
from ..models import Setting

# tarea → (grupo, descripción para el panel)
TASKS: dict[str, tuple[str, str]] = {
    "entry": ("fast", "Análisis de cada entrada"),
    "questions": ("fast", "Preguntas del oráculo"),
    "transcript": ("fast", "Pulido de transcripciones"),
    "profile": ("deep", "Perfil psicológico"),
    "scenario": ("deep", "Simulador de escenarios"),
}

KNOWN = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5", "claude-fable-5-2"]
_VALID = re.compile(r"^claude-[a-z0-9][a-z0-9.\-]{2,60}$")
_KEY = "ai_models"
_cache: tuple[float, dict] | None = None
_lock = threading.Lock()


def defaults() -> dict[str, str]:
    s = get_settings()
    return {
        "entry": s.model_fast,
        "questions": s.model_fast,
        "transcript": s.model_fast,
        "profile": s.model_profile or s.model_deep,
        "scenario": s.model_scenario or s.model_deep,
    }


def _stored(db: Session) -> dict:
    row = db.get(Setting, _KEY)
    return dict(row.value) if row and isinstance(row.value, dict) else {}


def current(db: Session | None = None) -> dict:
    """{"models": {tarea: modelo}, "polish": bool, "overrides": [tareas cambiadas en el panel]}"""
    global _cache
    with _lock:
        if db is None and _cache and time.monotonic() - _cache[0] < 5:
            return _cache[1]
    if db is None:
        with db_session() as d:
            stored = _stored(d)
    else:
        stored = _stored(db)
    models = defaults()
    overrides = []
    for task, model in (stored.get("models") or {}).items():
        if task in models and isinstance(model, str) and _VALID.match(model):
            models[task] = model
            overrides.append(task)
    polish = stored.get("polish")
    out = {"models": models, "polish": get_settings().polish_transcripts if polish is None else bool(polish),
           "overrides": overrides}
    with _lock:
        _cache = (time.monotonic(), out)
    return out


def reset_cache() -> None:
    global _cache
    with _lock:
        _cache = None


def model_for(task: str) -> str:
    return current()["models"][task]


def save(db: Session, *, models: dict[str, str | None] | None = None, polish: bool | None = None) -> dict:
    """Guarda cambios. Un modelo vacío o None vuelve al valor por defecto."""
    global _cache
    stored = _stored(db)
    cur = dict(stored.get("models") or {})
    for task, model in (models or {}).items():
        if task not in TASKS:
            raise ValueError(f"Tarea desconocida: {task}")
        if not model:
            cur.pop(task, None)
        elif not _VALID.match(model):
            raise ValueError(f"Nombre de modelo no válido: {model}")
        else:
            cur[task] = model
    stored["models"] = cur
    if polish is not None:
        stored["polish"] = bool(polish)
    row = db.get(Setting, _KEY)
    if row:
        row.value = stored
    else:
        db.add(Setting(key=_KEY, value=stored))
    db.commit()
    with _lock:
        _cache = None
    return current(db)


def migrate_old_defaults(db: Session) -> bool:
    """Una sola vez: las instalaciones antiguas copiaron HORACULO_MODEL_FAST=claude-sonnet-5-5 del
    .env de ejemplo. La recogida de datos pasa a Haiku (se puede volver a cambiar en el panel)."""
    from ..models import Meta

    if db.get(Meta, "models_v2"):
        return False
    changed = False
    if get_settings().model_fast == "claude-sonnet-5-5" and not (_stored(db).get("models") or {}):
        save(db, models={t: "claude-haiku-5-5" for t, (g, _) in TASKS.items() if g == "fast"})
        changed = True
    db.add(Meta(key="models_v2", value="1"))
    db.commit()
    return changed
