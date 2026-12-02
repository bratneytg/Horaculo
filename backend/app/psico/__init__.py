"""Pruebas psicológicas, juegos de decisión y exploración vital de Horaculo."""
from __future__ import annotations

from .defs import BY_ID, GROUPS, INSTRUMENTS, RECOMMENDED_ORDER
from .scales import SCALES
from .scoring import AnswerError, fields, score

__all__ = ["BY_ID", "GROUPS", "INSTRUMENTS", "RECOMMENDED_ORDER", "AnswerError", "fields", "score",
           "public_definition", "summary_card", "n_fields"]

_ITEM_KEYS = ("id", "type", "text", "unit", "min", "max", "step", "short", "a", "b")
_SECTION_KEYS = ("key", "type", "title", "intro", "scale", "labels", "budget", "step", "game", "params")


def n_fields(defn: dict) -> int:
    return sum(1 for _ in fields(defn))


def _item(it: dict) -> dict:
    out = {k: it[k] for k in _ITEM_KEYS if k in it}
    if "options" in it:
        out["options"] = [{"value": o["value"], "text": o["text"]} for o in it["options"]]
    return out


def public_definition(defn: dict) -> dict:
    """La definición tal como la necesita el frontend: sin claves de puntuación."""
    secs, used = [], set()
    for sec in defn["sections"]:
        s = {k: sec[k] for k in _SECTION_KEYS if k in sec}
        s.setdefault("type", "likert")
        if sec.get("scale"):
            used.add(sec["scale"])
        if "items" in sec:
            s["items"] = [_item(it) for it in sec["items"]]
        if "rows" in sec:
            s["rows"] = [{"id": r["id"], "a": r["a"], "b": r["b"]} for r in sec["rows"]]
        if "lots" in sec:
            s["lots"] = sec["lots"]
        secs.append(s)
    return {
        **summary_card(defn),
        "source": defn.get("source"),
        "hypotheses": [{"key": h["key"], "statement": h["statement"]} for h in defn.get("hypotheses", [])] or None,
        "min_answered": defn.get("min_answered"),
        "sections": secs,
        "scales": {k: SCALES[k] for k in used},
    }


def summary_card(defn: dict) -> dict:
    return {
        "id": defn["id"], "group": defn["group"], "name": defn["name"], "tagline": defn.get("tagline", ""),
        "description": defn.get("description", ""), "minutes": defn.get("minutes", 5), "xp": defn.get("xp", 20),
        "repeat_days": defn.get("repeat_days"), "icon": defn.get("icon", "sparkles"), "visual": defn.get("visual", "generic"),
        "custom": bool(defn.get("custom")), "n_items": n_fields(defn),
        "open": defn.get("visual") == "open",
    }
