"""Resultados de pruebas como contexto para la IA (perfil, simulador, preguntas, lecturas)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import CustomTest, TestSession
from .defs import BY_ID


def definition_for(db: Session, instrument: str) -> dict | None:
    """Definición de una prueba fija o de un experimento de la IA (id «expN»)."""
    if instrument in BY_ID:
        return BY_ID[instrument]
    if instrument.startswith("exp") and instrument[3:].isdigit():
        ct = db.get(CustomTest, int(instrument[3:]))
        if ct:
            return {**ct.definition, "id": instrument}
    return None


def done_sessions(db: Session, include_private: bool = False) -> list[TestSession]:
    stmt = select(TestSession).where(TestSession.status == "done").order_by(TestSession.completed_at.desc())
    rows = db.scalars(stmt).all()
    return [r for r in rows if include_private or not r.private]


def latest_by_instrument(db: Session, include_private: bool = False) -> dict[str, TestSession]:
    out: dict[str, TestSession] = {}
    for r in done_sessions(db, include_private):
        out.setdefault(r.instrument, r)
    return out


def tests_digest(db: Session, exclude_id: int | None = None, limit_chars: int = 9000) -> str:
    """Una línea por prueba (la última de cada una, no privada), con discrepancias ya detectadas."""
    lines = []
    history: dict[str, list[TestSession]] = {}
    for r in done_sessions(db):
        history.setdefault(r.instrument, []).append(r)
    for inst, rows in history.items():
        r = rows[0]
        if r.id == exclude_id:
            if len(rows) < 2:
                continue
            r = rows[1]
        res = r.result or {}
        line = f"- [{r.completed_at:%Y-%m-%d}] {res.get('compact') or res.get('headline', '')}"
        rd = r.reading or {}
        if rd.get("contradicts"):
            line += " | Discrepancias ya vistas: " + "; ".join(c.get("point", "") for c in rd["contradicts"][:3])
        if rd.get("hypotheses"):
            line += " | Hipótesis: " + "; ".join(f"«{h.get('statement') or h.get('key')}» → {h.get('verdict')}" for h in rd["hypotheses"][:4])
        defn = BY_ID.get(inst)
        if defn and (defn.get("repeat_days") or 999) <= 90 and len(rows) > 1:
            prev = [x for x in rows[1:3] if x.id != r.id]
            if prev:
                line += " | Antes: " + " / ".join(f"[{x.completed_at:%Y-%m-%d}] {(x.result or {}).get('headline', '')}" for x in prev)
        lines.append(line)
    text = "\n".join(lines)
    if len(text) > limit_chars:
        text = text[:limit_chars] + "…"
    return text


def has_tests(db: Session) -> bool:
    return db.scalar(select(TestSession.id).where(TestSession.status == "done", TestSession.private.is_(False)).limit(1)) is not None
