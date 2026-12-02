"""Catálogos del dominio: áreas de vida, etapas, tipos de insight, XP y niveles."""
from __future__ import annotations

import math

CATEGORIES: dict[str, str] = {
    "infancia": "Infancia",
    "familia": "Familia",
    "pareja": "Relaciones de pareja",
    "amistades": "Amistades y vida social",
    "trabajo": "Trabajo y carrera",
    "dinero": "Dinero",
    "salud": "Salud y cuerpo",
    "mente": "Mente y emociones",
    "hobbies": "Hobbies y ocio",
    "capacidades": "Capacidades y talentos",
    "valores": "Valores y creencias",
    "miedos": "Miedos y heridas",
    "suenos": "Sueños y metas",
    "decisiones": "Decisiones pasadas",
    "otros": "Otros",
}

PERIODS: dict[str, str] = {
    "primera_infancia": "Primera infancia (0-6)",
    "infancia": "Infancia (7-12)",
    "adolescencia": "Adolescencia (13-17)",
    "juventud": "Juventud (18-25)",
    "adultez": "Adultez (26-40)",
    "madurez": "Madurez (41+)",
    "presente": "Presente",
    "atemporal": "Atemporal",
}

INSIGHT_TYPES = [
    "rasgo", "patron", "valor", "miedo", "fortaleza", "debilidad",
    "creencia", "habilidad", "relacion", "contradiccion", "herida", "deseo",
]

POLARITIES = ["positivo", "negativo", "neutro", "ambivalente"]
CONFIDENCE = ["baja", "media", "alta"]
DEPTHS = ["ligera", "profunda", "incomoda"]
PRIORITIES = ["alta", "media", "baja"]
DIFFICULTIES = ["facil", "media", "dificil"]
HORIZONS = {"1m": "1 mes", "6m": "6 meses", "1a": "1 año", "5a": "5 años"}

MISSION_XP = {"facil": 20, "media": 40, "dificil": 80}

LEVELS = [
    (0, "Neófito"),
    (100, "Curioso"),
    (300, "Buscador"),
    (650, "Iniciado"),
    (1200, "Introspectivo"),
    (2000, "Vidente"),
    (3200, "Augur"),
    (5000, "Oráculo"),
]


def entry_xp(word_count: int, kind: str) -> int:
    base = 10 + min(30, word_count // 25)
    if kind == "audio":
        base += 5
    if kind == "question":
        base += 5
    return base


def level_for(xp: int) -> dict:
    idx = 0
    for i, (threshold, _) in enumerate(LEVELS):
        if xp >= threshold:
            idx = i
    cur_t, name = LEVELS[idx]
    nxt = LEVELS[idx + 1] if idx + 1 < len(LEVELS) else None
    progress = 1.0 if not nxt else (xp - cur_t) / max(1, nxt[0] - cur_t)
    return {
        "level": idx + 1,
        "name": name,
        "xp": xp,
        "current_threshold": cur_t,
        "next_threshold": nxt[0] if nxt else None,
        "next_name": nxt[1] if nxt else None,
        "progress": round(min(1.0, max(0.0, progress)), 4),
    }


def clamp(v, lo, hi, default=None):
    try:
        x = float(v)
        if math.isnan(x):
            raise ValueError
    except (TypeError, ValueError):
        return default if default is not None else lo
    return max(lo, min(hi, x))
