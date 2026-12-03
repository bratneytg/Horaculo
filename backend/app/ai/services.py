"""Lógica de IA: análisis de entradas, perfil, preguntas y simulador."""
from __future__ import annotations

import json
import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..domain import (
    CATEGORIES, CONFIDENCE, DEPTHS, DIFFICULTIES, HORIZONS, INSIGHT_TYPES, MISSION_XP, PERIODS,
    POLARITIES, PRIORITIES, clamp,
)
from ..jobs import JobError, set_progress
from ..models import Entry, Insight, Mission, ProfileVersion, Question, Scenario, Setting, now
from . import prompts, schemas
from .client import is_mock, structured, text_block
from .models_cfg import model_for


# --- Utilidades de contexto ---------------------------------------------------
def about_me(db: Session) -> str:
    st = db.get(Setting, "about")
    a = st.value if st else {}
    parts = []
    if a.get("name"):
        parts.append(f"Nombre: {a['name']}")
    if a.get("birth_year"):
        parts.append(f"Año de nacimiento: {a['birth_year']}")
    if a.get("context"):
        parts.append(f"Contexto que la persona da de sí misma: {a['context']}")
    return "\n".join(parts) or "(sin datos básicos)"


def entry_text(e: Entry) -> str:
    head = (f"[Entrada #{e.id} · {CATEGORIES.get(e.category, e.category)} · {PERIODS.get(e.period, e.period)} · "
            f"tipo {e.kind} · intensidad {e.intensity}/5 · vivencia {e.valence:+d} · {e.created_at:%Y-%m-%d}]")
    lines = [head]
    if e.question:
        lines.append(f"Pregunta: {e.question}")
    if e.title:
        lines.append(f"Título: {e.title}")
    lines.append(e.body.strip())
    return "\n".join(lines)


def entry_digest(e: Entry) -> str:
    a = e.analysis or {}
    labels = ", ".join(i.get("label", "") for i in a.get("insights", [])[:6])
    summ = a.get("summary") or (e.body[:240] + ("…" if len(e.body) > 240 else ""))
    return f"#{e.id} [{e.category}/{e.period}] {summ}" + (f" | observaciones: {labels}" if labels else "")


def ai_entries(db: Session) -> list[Entry]:
    return list(db.scalars(select(Entry).where(Entry.private.is_(False)).order_by(Entry.created_at)))


def latest_profile(db: Session) -> ProfileVersion | None:
    return db.scalars(select(ProfileVersion).order_by(ProfileVersion.id.desc()).limit(1)).first()


def _enum(v, allowed, default):
    return v if v in allowed else default


def _int(v, lo, hi, default):
    return int(round(clamp(v, lo, hi, default)))


# --- 1. Análisis por entrada ---------------------------------------------------
def analyze_entry(db: Session, *, job_id: str | None = None, entry_id: int) -> dict:
    e = db.get(Entry, entry_id)
    if not e:
        raise JobError("La entrada ya no existe.")
    if e.private:
        return {"entry_id": entry_id, "skipped": "privada"}
    set_progress(job_id, "Leyendo tu relato…")
    content = f"Datos básicos:\n{about_me(db)}\n\nEntrada a analizar:\n{entry_text(e)}"
    data = structured(
        kind="entry", model=model_for("entry"), system=prompts.ENTRY_SYSTEM,
        blocks=[text_block(content)], schema=schemas.ENTRY_ANALYSIS, max_tokens=16000,
        mock_input={"text": e.body, "category": e.category, "period": e.period, "id": e.id},
    )
    data = normalize_entry_analysis(data)
    if is_mock():
        data["_mock"] = True
    e.analysis = data
    e.analyzed_at = now()
    for old in list(e.insights):
        db.delete(old)
    for ins in data["insights"]:
        db.add(Insight(entry_id=e.id, type=ins["type"], polarity=ins["polarity"], confidence=ins["confidence"],
                       label=ins["label"], detail=ins["detail"], evidence=ins.get("evidence")))
    # al reanalizar, las preguntas de seguimiento abiertas de esta entrada se sustituyen
    for old_q in db.scalars(select(Question).where(Question.from_entry_id == e.id, Question.status == "open")):
        db.delete(old_q)
    for q in data["follow_up_questions"][:2]:
        db.add(Question(source="followup", category=e.category, depth=q["depth"], text=q["text"],
                        rationale=q.get("rationale"), status="open", from_entry_id=e.id))
    db.commit()
    return {"entry_id": entry_id}


def normalize_entry_analysis(d: dict) -> dict:
    d = dict(d or {})
    d["summary"] = str(d.get("summary", ""))
    d["themes"] = [str(t) for t in d.get("themes", [])][:6]
    d["emotional_tone"] = str(d.get("emotional_tone", ""))
    d["period_guess"] = _enum(d.get("period_guess"), PERIODS, "presente")
    d["insights"] = [{
        "type": _enum(i.get("type"), INSIGHT_TYPES, "rasgo"),
        "label": str(i.get("label", ""))[:80] or "sin etiqueta",
        "detail": str(i.get("detail", "")),
        "polarity": _enum(i.get("polarity"), POLARITIES, "neutro"),
        "confidence": _enum(i.get("confidence"), CONFIDENCE, "media"),
        "evidence": str(i.get("evidence", "")),
    } for i in d.get("insights", []) if isinstance(i, dict)][:10]
    d["self_narrative_check"] = str(d.get("self_narrative_check", ""))
    d["follow_up_questions"] = [{
        "text": str(q.get("text", "")), "rationale": str(q.get("rationale", "")),
        "depth": _enum(q.get("depth"), DEPTHS, "profunda"),
    } for q in d.get("follow_up_questions", []) if isinstance(q, dict) and q.get("text")][:3]
    d["risk_flag"] = bool(d.get("risk_flag"))
    d["risk_note"] = str(d.get("risk_note", "")) if d["risk_flag"] else ""
    return d


# --- 2. Perfil -------------------------------------------------------------------
def build_corpus(entries: list[Entry], budget: int) -> tuple[str, int]:
    """Relatos completos de los más recientes hacia atrás; los que no caben, como resumen."""
    full: dict[int, str] = {}
    used = 0
    for e in reversed(entries):
        t = entry_text(e)
        if used + len(t) > budget:
            break
        full[e.id] = t
        used += len(t)
    parts = [full.get(e.id) or ("(resumen) " + entry_digest(e)) for e in entries]
    return "\n\n".join(parts), len(full)


def synthesize_profile(db: Session, *, job_id: str | None = None) -> dict:
    s = get_settings()
    entries = ai_entries(db)
    if len(entries) < 3:
        raise JobError("Necesito al menos 3 entradas (no privadas) para construir un perfil.")
    set_progress(job_id, f"Reuniendo {len(entries)} relatos…")
    corpus, n_full = build_corpus(entries, s.max_context_chars)
    counts = Counter(e.category for e in entries)
    coverage = ", ".join(f"{CATEGORIES[c]}: {counts.get(c, 0)}" for c in CATEGORIES)
    prev = latest_profile(db)
    prev_txt = "No hay perfil anterior."
    if prev:
        p = prev.data
        prev_txt = json.dumps({
            "headline": p.get("headline"),
            "big_five": [{k: b.get(k) for k in ("trait", "score")} for b in p.get("big_five", [])],
            "strengths": [x.get("label") for x in p.get("strengths", [])],
            "weaknesses": [x.get("label") for x in p.get("weaknesses", [])],
            "patterns": [x.get("label") for x in p.get("patterns", [])],
        }, ensure_ascii=False)

    context = (
        f"DATOS BÁSICOS\n{about_me(db)}\n\n"
        f"COBERTURA POR ÁREA (nº de entradas)\n{coverage}\n\n"
        f"PERFIL ANTERIOR (hipótesis a contrastar, no verdad)\n{prev_txt}\n\n"
        f"CORPUS ({len(entries)} entradas; {n_full} completas, el resto resumidas)\n\n{corpus}"
    )
    set_progress(job_id, "El oráculo está pensando… (puede tardar 1-3 minutos)")
    model = model_for("profile")
    data = structured(
        kind="profile", model=model, system=prompts.PROFILE_SYSTEM,
        blocks=[text_block(context), text_block("Construye ahora el perfil completo siguiendo el esquema.")],
        schema=schemas.PROFILE, max_tokens=64000,
        mock_input={"entries": [{"id": e.id, "category": e.category, "text": e.body} for e in entries],
                    "seed": prev.id if prev else 0},
    )
    set_progress(job_id, "Guardando y creando misiones…")
    data = normalize_profile(data)
    if is_mock():
        data["_mock"] = True
    pv = ProfileVersion(model="mock" if is_mock() else model, entry_count=len(entries), data=data)
    db.add(pv)
    db.flush()
    _missions_from_profile(db, pv)
    db.commit()
    return {"profile_id": pv.id}


def _missions_from_profile(db: Session, pv: ProfileVersion) -> None:
    existing = {m.title.strip().lower() for m in db.scalars(select(Mission).where(Mission.status.in_(["todo", "doing"])))}
    for rec in pv.data.get("recommendations", []):
        if rec["title"].strip().lower() in existing:
            continue
        db.add(Mission(source="profile", area=rec["area"], priority=rec["priority"], difficulty=rec["difficulty"],
                       xp=MISSION_XP[rec["difficulty"]], title=rec["title"], detail=rec["detail"], why=rec["why"],
                       first_step=rec["first_step"], profile_id=pv.id))


def normalize_profile(d: dict) -> dict:
    d = dict(d or {})
    L = lambda k: [x for x in d.get(k, []) if isinstance(x, dict)]  # noqa: E731
    refs = lambda x: [int(r) for r in x.get("entry_refs", []) if isinstance(r, (int, float))][:12]  # noqa: E731
    out: dict = {
        "headline": str(d.get("headline", "")),
        "summary": str(d.get("summary", "")),
        "archetype": {"name": str((d.get("archetype") or {}).get("name", "")),
                      "description": str((d.get("archetype") or {}).get("description", ""))},
        "confidence_overall": _enum(d.get("confidence_overall"), CONFIDENCE, "media"),
    }
    b5 = {}
    for x in L("big_five"):
        t = x.get("trait")
        if t in schemas.BIG5 and t not in b5:
            b5[t] = {"trait": t, "score": _int(x.get("score"), 0, 100, 50),
                     "confidence": _enum(x.get("confidence"), CONFIDENCE, "baja"),
                     "evidence": str(x.get("evidence", "")), "entry_refs": refs(x)}
    out["big_five"] = [b5.get(t) or {"trait": t, "score": 50, "confidence": "baja", "evidence": "Sin datos", "entry_refs": []}
                       for t in schemas.BIG5]
    out["dimensions"] = [{"name": str(x.get("name", "")), "score": _int(x.get("score"), 0, 100, 50),
                          "description": str(x.get("description", ""))} for x in L("dimensions")][:12]
    out["strengths"] = [{"label": str(x.get("label", "")), "detail": str(x.get("detail", "")),
                         "impact": _int(x.get("impact"), 1, 10, 5), "evidence": str(x.get("evidence", "")),
                         "entry_refs": refs(x)} for x in L("strengths")]
    out["weaknesses"] = [{"label": str(x.get("label", "")), "detail": str(x.get("detail", "")),
                          "impact": _int(x.get("impact"), 1, 10, 5), "cost": str(x.get("cost", "")),
                          "evidence": str(x.get("evidence", "")), "entry_refs": refs(x)} for x in L("weaknesses")]
    out["blind_spots"] = [{k: str(x.get(k, "")) for k in ("label", "detail", "evidence")} for x in L("blind_spots")]
    out["patterns"] = [{**{k: str(x.get(k, "")) for k in ("label", "trigger", "behavior", "consequence")},
                        "frequency": _enum(x.get("frequency"), ["rara", "ocasional", "frecuente", "cronica"], "ocasional"),
                        "entry_refs": refs(x)} for x in L("patterns")]
    out["contradictions"] = [{k: str(x.get(k, "")) for k in ("said", "did", "interpretation")} for x in L("contradictions")]
    out["values"] = [{"label": str(x.get("label", "")), "weight": _int(x.get("weight"), 0, 100, 50),
                      "lived": _enum(x.get("lived"), ["vivido", "declarado", "ambos"], "ambos")} for x in L("values")]
    out["fears"] = [{k: str(x.get(k, "")) for k in ("label", "root", "how_it_shows")} for x in L("fears")]
    out["cognitive_biases"] = [{k: str(x.get(k, "")) for k in ("name", "example")} for x in L("cognitive_biases")]
    att = d.get("attachment_style") or {}
    out["attachment_style"] = {
        "tendency": _enum(att.get("tendency"), ["seguro", "ansioso", "evitativo", "desorganizado", "indeterminado"], "indeterminado"),
        "detail": str(att.get("detail", "")), "confidence": _enum(att.get("confidence"), CONFIDENCE, "baja")}
    ds = d.get("decision_style") or {}
    out["decision_style"] = {"description": str(ds.get("description", "")), "under_pressure": str(ds.get("under_pressure", "")),
                             "typical_errors": [str(t) for t in ds.get("typical_errors", [])][:8]}
    out["relationships_pattern"] = str(d.get("relationships_pattern", ""))
    out["skills"] = [{"label": str(x.get("label", "")), "level": _int(x.get("level"), 0, 100, 50),
                      "category": _enum(x.get("category"), ["tecnica", "social", "creativa", "fisica", "cognitiva", "emocional"], "cognitiva")}
                     for x in L("skills")][:16]
    seen_areas = set()
    out["life_areas"] = []
    for x in L("life_areas"):
        a = _enum(x.get("area"), CATEGORIES, None)
        if a and a not in seen_areas:
            seen_areas.add(a)
            out["life_areas"].append({"area": a, "score": _int(x.get("score"), 0, 100, 50),
                                      "trend": _enum(x.get("trend"), ["sube", "baja", "estable", "desconocido"], "desconocido"),
                                      "note": str(x.get("note", ""))})
    rels = ["alimenta", "frena", "compensa", "nace_de", "choca_con"]
    out["constellation_links"] = [{"from": str(x.get("from", "")), "to": str(x.get("to", "")),
                                   "relation": _enum(x.get("relation"), rels, "alimenta")}
                                  for x in L("constellation_links") if x.get("from") and x.get("to") and x.get("from") != x.get("to")][:40]
    out["recommendations"] = [{"title": str(x.get("title", ""))[:200], "detail": str(x.get("detail", "")),
                               "area": _enum(x.get("area"), CATEGORIES, "otros"),
                               "priority": _enum(x.get("priority"), PRIORITIES, "media"),
                               "difficulty": _enum(x.get("difficulty"), DIFFICULTIES, "media"),
                               "why": str(x.get("why", "")), "first_step": str(x.get("first_step", ""))}
                              for x in L("recommendations") if x.get("title")][:12]
    out["data_gaps"] = [{k: str(x.get(k, "")) for k in ("topic", "why_it_matters", "suggested_question")} for x in L("data_gaps")][:10]
    out["risk_note"] = str(d.get("risk_note", ""))
    return out


# --- 3. Preguntas ---------------------------------------------------------------
def generate_questions(db: Session, *, job_id: str | None = None, count: int = 6, category: str | None = None) -> dict:
    entries = ai_entries(db)
    counts = Counter(e.category for e in entries)
    low = sorted(CATEGORIES, key=lambda c: counts.get(c, 0))[:6]
    if category in CATEGORIES:
        low = [category]
    asked = [q.text for q in db.scalars(select(Question).order_by(Question.id.desc()).limit(120))]
    prof = latest_profile(db)
    gaps = json.dumps(prof.data.get("data_gaps", []), ensure_ascii=False) if prof else "[]"
    hyps = ""
    if prof:
        p = prof.data
        hyps = "\n".join(f"- {x['label']}" for x in (p.get("weaknesses", []) + p.get("strengths", []) + p.get("patterns", []))[:20])
    recent = [entry_digest(e) for e in entries[-25:]]
    set_progress(job_id, "Fabricando preguntas…")
    content = (
        f"DATOS BÁSICOS\n{about_me(db)}\n\n"
        f"COBERTURA (nº entradas por área): " + ", ".join(f"{c}: {counts.get(c, 0)}" for c in CATEGORIES) + "\n"
        f"ÁREAS PRIORITARIAS AHORA: {', '.join(low)}\n\n"
        f"HUECOS QUE SEÑALÓ EL ÚLTIMO PERFIL: {gaps}\n\n"
        f"HIPÓTESIS DEL PERFIL A PONER A PRUEBA:\n{hyps or '(aún no hay perfil)'}\n\n"
        f"RESUMEN DE ENTRADAS RECIENTES:\n" + ("\n".join(recent) or "(ninguna)") + "\n\n"
        f"PREGUNTAS YA HECHAS (no repetir):\n" + "\n".join(f"- {t}" for t in asked) + "\n\n"
        f"Genera exactamente {count} preguntas nuevas."
    )
    data = structured(
        kind="questions", model=model_for("questions"), system=prompts.QUESTIONS_SYSTEM,
        blocks=[text_block(content)], schema=schemas.QUESTIONS, max_tokens=12000,
        mock_input={"count": count, "low_categories": low, "seed": len(asked)},
    )
    created = 0
    for q in data.get("questions", [])[:count]:
        if not q.get("text"):
            continue
        db.add(Question(source="ai", category=_enum(q.get("category"), CATEGORIES, "otros"),
                        depth=_enum(q.get("depth"), DEPTHS, "profunda"), text=str(q["text"]),
                        rationale=str(q.get("rationale", "")), status="open"))
        created += 1
    db.commit()
    return {"created": created}


# --- 4. Simulador ---------------------------------------------------------------
_STOP = set("""para porque cuando donde quien cual entre sobre hasta desde contra durante mientras tambien
aunque todavia siempre nunca algo nada mucho muchos mucha muchas poco pocos esta este estos estas estoy
tengo tener hacer haria seria quiero puedo podria debería deberia mejor peor como pero sino solo cosas
""".split())


def _keywords(text: str) -> set[str]:
    words = re.findall(r"[a-záéíóúñü]{4,}", text.lower())
    return {w[:7] for w in words if w not in _STOP}


def relevant_entries(entries: list[Entry], query: str, k: int = 14) -> list[Entry]:
    q = _keywords(query)
    scored = []
    for e in entries:
        kw = _keywords(" ".join([e.title or "", e.question or "", e.body, (e.analysis or {}).get("summary", "")]))
        score = len(q & kw) + (2 if e.category in query.lower() else 0) + e.intensity * 0.1
        scored.append((score, e.id, e))
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [e for sc, _, e in scored[:k] if sc > 0.5]


def simulate(db: Session, *, job_id: str | None = None, scenario_id: int) -> dict:
    s = get_settings()
    sc = db.get(Scenario, scenario_id)
    if not sc:
        raise JobError("El escenario ya no existe.")
    try:
        entries = ai_entries(db)
        prof = latest_profile(db)
        set_progress(job_id, "Buscando relatos relevantes…")
        query = sc.situation + " " + " ".join(sc.options) + " " + (sc.context or "")
        rel = relevant_entries(entries, query)
        rel_ids = {e.id for e in rel}
        digests = "\n".join(entry_digest(e) for e in entries if e.id not in rel_ids)
        if len(digests) > s.max_context_chars // 2:
            digests = digests[-(s.max_context_chars // 2):]
        profile_txt = json.dumps(prof.data, ensure_ascii=False) if prof else "(Aún no hay perfil: básate en los relatos.)"
        # Bloque estable y cacheable: perfil + resumen de relatos.
        stable = (f"DATOS BÁSICOS\n{about_me(db)}\n\nPERFIL PSICOLÓGICO ACTUAL\n{profile_txt}\n\n"
                  f"RESUMEN DEL RESTO DE RELATOS\n{digests or '(ninguno)'}")
        parent_txt = ""
        if sc.parent_id:
            parent = db.get(Scenario, sc.parent_id)
            if parent:
                parent_txt = f"\nESTO VIENE DE UNA SIMULACIÓN ANTERIOR: «{parent.situation}». Rama elegida para profundizar: {sc.context or ''}\n"
        ask = (
            "RELATOS MÁS RELEVANTES PARA ESTA SITUACIÓN\n" + ("\n\n".join(entry_text(e) for e in rel) or "(ninguno)") + "\n\n"
            f"SITUACIÓN PLANTEADA\n{sc.situation}\n{parent_txt}\n"
            f"OPCIONES QUE CONSIDERA LA PERSONA: " + ("; ".join(sc.options) if sc.options else "(no ha propuesto ninguna; propón tú)") + "\n"
            f"HORIZONTE TEMPORAL: {HORIZONS.get(sc.horizon, sc.horizon)}\n"
            + (f"CONTEXTO ADICIONAL: {sc.context}\n" if sc.context and not sc.parent_id else "")
        )
        set_progress(job_id, "Proyectando futuros posibles… (1-3 minutos)")
        model = model_for("scenario")
        data = structured(
            kind="scenario", model=model, system=prompts.SCENARIO_SYSTEM,
            blocks=[text_block(stable, cache=True), text_block(ask)], schema=schemas.SCENARIO, max_tokens=64000,
            mock_input={"situation": sc.situation, "options": sc.options, "horizon": sc.horizon},
        )
        data = normalize_scenario(data)
        if is_mock():
            data["_mock"] = True
        data["_used_entries"] = sorted(rel_ids)
        sc.result = data
        sc.status = "done"
        sc.model = "mock" if is_mock() else model
        sc.profile_id = prof.id if prof else None
        db.commit()
        return {"scenario_id": sc.id}
    except Exception:
        sc.status = "error"
        db.commit()
        raise


def normalize_scenario(d: dict) -> dict:
    d = dict(d or {})
    kinds = ["optimista", "probable", "pesimista", "imprevisto"]
    paths = []
    for p in d.get("paths", []):
        if not isinstance(p, dict):
            continue
        scs = []
        for x in p.get("scenarios", []):
            if not isinstance(x, dict):
                continue
            oc = x.get("outcome") or {}
            scs.append({
                "kind": _enum(x.get("kind"), kinds, "probable"),
                "probability": clamp(x.get("probability"), 0, 100, 25),
                "title": str(x.get("title", "")), "narrative": str(x.get("narrative", "")),
                "timeline": [{"when": str(t.get("when", "")), "event": str(t.get("event", ""))}
                             for t in x.get("timeline", []) if isinstance(t, dict)][:10],
                "outcome": {k: _int(oc.get(k), -5, 5, 0) for k in ("wellbeing", "money", "relationships", "growth")},
                "signals": [str(v) for v in x.get("signals", [])][:6],
            })
        total = sum(x["probability"] for x in scs) or 1
        for x in scs:
            x["probability"] = round(100 * x["probability"] / total)
        scs.sort(key=lambda x: kinds.index(x["kind"]))
        paths.append({
            "name": str(p.get("name", ""))[:80] or "Camino", "action": str(p.get("action", "")),
            "from_user": bool(p.get("from_user")), "likely_you": str(p.get("likely_you", "")),
            "score": _int(p.get("score"), 0, 100, 50), "scenarios": scs,
            "risks": [str(v) for v in p.get("risks", [])][:8],
            "your_traps": [str(v) for v in p.get("your_traps", [])][:8],
        })
    rec = d.get("recommendation") or {}
    return {
        "title": str(d.get("title", "")), "reading": str(d.get("reading", "")),
        "assumptions": [str(v) for v in d.get("assumptions", [])][:8],
        "key_factors": [{"factor": str(k.get("factor", "")), "weight": _int(k.get("weight"), 1, 10, 5),
                         "direction": _enum(k.get("direction"), ["favorable", "desfavorable", "mixto"], "mixto"),
                         "controllable": bool(k.get("controllable"))}
                        for k in d.get("key_factors", []) if isinstance(k, dict)][:10],
        "paths": paths[:5],
        "recommendation": {"path_name": str(rec.get("path_name", "")), "why": str(rec.get("why", "")),
                           "conditions": str(rec.get("conditions", "")),
                           "first_steps": [str(v) for v in rec.get("first_steps", [])][:6]},
        "blind_spot_warning": str(d.get("blind_spot_warning", "")),
        "questions_to_reflect": [str(v) for v in d.get("questions_to_reflect", [])][:6],
    }


# --- Transcripciones ----------------------------------------------------------
_CHUNK = 6000  # caracteres por trozo: respuestas cortas y rápidas con Haiku


def _chunks(text: str, size: int = _CHUNK) -> list[str]:
    out, rest = [], text.strip()
    while len(rest) > size:
        cut = max(rest.rfind(". ", 0, size), rest.rfind("? ", 0, size), rest.rfind("! ", 0, size))
        if cut < size // 2:
            cut = rest.rfind(" ", 0, size)
        if cut <= 0:
            cut = size
        out.append(rest[: cut + 1].strip())
        rest = rest[cut + 1:].strip()
    if rest:
        out.append(rest)
    return out


def polish_transcript(text: str, *, job_id: str | None = None) -> tuple[str, str | None]:
    """Pule una transcripción de Whisper con el modelo rápido (Haiku).

    Devuelve (texto, título). Si algo falla o la respuesta se aleja demasiado del original
    (señal de que ha resumido o inventado), se queda el trozo original: nunca se pierde nada.
    """
    pieces = _chunks(text)
    model = model_for("transcript")
    out: list[str] = []
    title: str | None = None
    for n, piece in enumerate(pieces, 1):
        if len(pieces) > 1:
            set_progress(job_id, f"Puliendo la transcripción… {n}/{len(pieces)}")
        try:
            data = structured(
                kind="transcript", model=model, system=prompts.TRANSCRIPT_SYSTEM,
                blocks=[text_block(piece)], schema=schemas.TRANSCRIPT, max_tokens=8000,
                mock_input={"text": piece},
            )
            fixed = str(data.get("text") or "").strip()
            ratio = len(fixed) / max(1, len(piece))
            out.append(fixed if fixed and 0.8 <= ratio <= 1.25 else piece)
            if title is None:
                title = (str(data.get("title") or "").strip() or None)
        except Exception:  # noqa: BLE001 — el pulido es opcional
            out.append(piece)
    if title:
        title = title.strip(" .\"«»")[:120] or None
    return "\n\n".join(out), title
