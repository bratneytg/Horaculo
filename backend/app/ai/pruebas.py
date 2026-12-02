"""IA de las pruebas: lectura del oráculo de un resultado y experimentos a medida."""
from __future__ import annotations

import json
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..domain import CATEGORIES, DEPTHS
from ..jobs import JobError, set_progress
from ..models import CustomTest, Question, TestSession, now
from ..psico import fields, n_fields
from ..psico.context import definition_for, tests_digest
from . import prompts, schemas
from .client import is_mock, structured, text_block
from .services import _enum, about_me, ai_entries, entry_digest, latest_profile

# Área de vida por defecto para las preguntas que nacen de cada prueba
TEST_CATEGORY = {
    "bigfive": "mente", "valores": "valores", "apego": "pareja", "lado_oscuro": "valores", "autoestima": "mente",
    "emociones": "mente", "voluntad": "capacidades", "cronotipo": "salud", "termometro": "mente", "rueda": "otros",
    "riesgo": "decisiones", "paciencia": "decisiones", "confianza": "amistades", "globo": "decisiones",
    "reflexion": "capacidades", "stroop": "capacidades", "memoria": "capacidades", "moral": "valores",
    "conflictos": "amistades", "duelo": "valores", "y_si": "valores", "capitulos": "otros", "frases": "mente",
    "subasta": "suenos",
}


def profile_brief(db: Session) -> str:
    prof = latest_profile(db)
    if not prof:
        return "(Aún no hay perfil.)"
    p = prof.data
    brief = {
        "headline": p.get("headline"), "archetype": (p.get("archetype") or {}).get("name"),
        "big_five": {b["trait"]: b["score"] for b in p.get("big_five", [])},
        "fortalezas": [x["label"] for x in p.get("strengths", [])],
        "debilidades": [x["label"] for x in p.get("weaknesses", [])],
        "patrones": [f"{x['label']}: {x['trigger']} → {x['behavior']}" for x in p.get("patterns", [])],
        "contradicciones": [f"dice «{x['said']}» / hace «{x['did']}»" for x in p.get("contradictions", [])],
        "valores": [f"{x['label']} ({x['lived']})" for x in p.get("values", [])],
        "miedos": [x["label"] for x in p.get("fears", [])],
        "apego": (p.get("attachment_style") or {}).get("tendency"),
        "decide": (p.get("decision_style") or {}).get("description"),
        "puntos_ciegos": [x["label"] for x in p.get("blind_spots", [])],
    }
    return json.dumps(brief, ensure_ascii=False)


def _entries_brief(db: Session, budget: int) -> str:
    lines = [entry_digest(e) for e in ai_entries(db)]
    text = "\n".join(lines)
    return text[-budget:] if len(text) > budget else text


def _answers_text(defn: dict, answers: dict) -> str:
    """Respuestas completas de las preguntas abiertas (la IA las lee enteras)."""
    out = []
    for fid, kind, it, _ in fields(defn):
        if kind == "text" and answers.get(fid):
            out.append(f"· {it['text']}\n{answers[fid]}")
    return "\n\n".join(out)


# ------------------------------------------------------------------ lectura de un resultado
def read_test(db: Session, *, job_id: str | None = None, session_id: int) -> dict:
    s = get_settings()
    ts = db.get(TestSession, session_id)
    if not ts or ts.status != "done":
        raise JobError("La prueba ya no existe o no está terminada.")
    if ts.private:
        raise JobError("Esta prueba es privada: no se envía a la IA.")
    defn = definition_for(db, ts.instrument)
    if not defn:
        raise JobError("No encuentro la definición de esta prueba.")
    set_progress(job_id, "Cruzando la prueba con tu historia…")
    res = ts.result or {}
    scales = "\n".join(f"- {x['label']}: {x['display']} ({x['band']})" + (f" — {x['desc']}" if x.get("desc") else "")
                       for x in res.get("scales", []))
    hyps = ""
    if defn.get("hypotheses"):
        hyps = "HIPÓTESIS DEL EXPERIMENTO\n" + "\n".join(f"- {h['key']}: {h['statement']} (por qué: {h.get('why', '')})"
                                                       for h in defn["hypotheses"]) + "\n\n"
    open_txt = _answers_text(defn, ts.answers or {})
    content = (
        f"DATOS BÁSICOS\n{about_me(db)}\n\n"
        f"PRUEBA: {defn['name']}\n{defn.get('description', '')}\nFuente: {defn.get('source', '')}\n"
        f"Indicaciones para interpretarla: {defn.get('ai_hint', 'Cruza las respuestas con el perfil y los relatos.')}\n\n"
        f"{hyps}"
        f"RESULTADO CALCULADO POR LA APP ({ts.completed_at:%Y-%m-%d})\nTitular: {res.get('headline', '')}\n{scales}\n"
        + ("Lectura automática: " + " ".join(res.get("summary", [])) + "\n" if res.get("summary") else "")
        + ("Avisos de calidad: " + " ".join(f["text"] for f in res.get("flags", [])) + "\n" if res.get("flags") else "")
        + ("\nRESPUESTAS CONCRETAS RELEVANTES\n" + "\n".join(f"- {n}" for n in res.get("notable", [])) + "\n" if res.get("notable") and not open_txt else "")
        + (f"\nRESPUESTAS ABIERTAS COMPLETAS\n{open_txt}\n" if open_txt else "")
        + f"\nPERFIL ACTUAL (hipótesis, no verdad)\n{profile_brief(db)}\n\n"
        f"OTRAS PRUEBAS\n{tests_digest(db, exclude_id=ts.id) or '(ninguna)'}\n\n"
        f"RESUMEN DE SUS RELATOS\n{_entries_brief(db, s.max_context_chars // 3) or '(ninguno)'}\n\n"
        "Escribe ahora la lectura siguiendo el esquema."
    )
    data = structured(
        kind="test_reading", model=s.model_fast, system=prompts.TEST_READING_SYSTEM,
        blocks=[text_block(content)], schema=schemas.TEST_READING, max_tokens=16000,
        mock_input={"name": defn["name"], "hypotheses": defn.get("hypotheses", []), "headline": res.get("headline", "")},
    )
    data = normalize_reading(data, defn)
    if is_mock():
        data["_mock"] = True
    ts.reading = data
    ts.reading_at = now()
    for old in db.scalars(select(Question).where(Question.source == "test", Question.status == "open")):
        if (old.rationale or "").startswith(f"[{defn['name']}]"):
            db.delete(old)
    for q in data["follow_up_questions"]:
        db.add(Question(source="test", category=q["category"], depth=q["depth"], text=q["text"],
                        rationale=f"[{defn['name']}] {q['rationale']}", status="open"))
    db.commit()
    return {"session_id": ts.id}


def normalize_reading(d: dict, defn: dict) -> dict:
    d = dict(d or {})
    L = lambda k: [x for x in d.get(k, []) if isinstance(x, dict)]  # noqa: E731
    hyp_text = {h["key"]: h["statement"] for h in defn.get("hypotheses", [])}
    default_cat = TEST_CATEGORY.get(defn["id"], "otros")
    return {
        "summary": str(d.get("summary", "")),
        "confirms": [{k: str(x.get(k, "")) for k in ("point", "evidence")} for x in L("confirms")][:6],
        "contradicts": [{k: str(x.get(k, "")) for k in ("point", "evidence", "reading")} for x in L("contradicts")][:6],
        "implications": [str(x) for x in d.get("implications", []) if x][:8],
        "hypotheses": [{"key": str(x.get("key", "")), "statement": hyp_text.get(str(x.get("key", "")), ""),
                        "verdict": _enum(x.get("verdict"), ["confirmada", "matizada", "refutada", "sin_datos"], "sin_datos"),
                        "evidence": str(x.get("evidence", ""))} for x in L("hypotheses") if hyp_text][:6],
        "follow_up_questions": [{"text": str(q.get("text", "")), "rationale": str(q.get("rationale", "")),
                                 "depth": _enum(q.get("depth"), DEPTHS, "profunda"),
                                 "category": _enum(q.get("category"), CATEGORIES, default_cat)}
                                for q in L("follow_up_questions") if q.get("text")][:3],
        "risk_note": str(d.get("risk_note", "")),
    }


# ------------------------------------------------------------------ experimentos a medida
def design_experiment(db: Session, *, job_id: str | None = None, focus: str | None = None) -> dict:
    s = get_settings()
    set_progress(job_id, "Repasando lo que el oráculo sabe y lo que no…")
    prev = db.scalars(select(CustomTest).order_by(CustomTest.id.desc()).limit(8)).all()
    prev_txt = "\n".join(f"- {c.definition.get('name')}: " + "; ".join(h["statement"] for h in c.definition.get("hypotheses", []))
                         for c in prev) or "(ninguno)"
    prof = latest_profile(db)
    gaps = json.dumps(prof.data.get("data_gaps", []), ensure_ascii=False) if prof else "[]"
    content = (
        f"DATOS BÁSICOS\n{about_me(db)}\n\n"
        f"PERFIL ACTUAL\n{profile_brief(db)}\n\nHUECOS DEL PERFIL\n{gaps}\n\n"
        f"PRUEBAS YA HECHAS\n{tests_digest(db) or '(ninguna)'}\n\n"
        f"EXPERIMENTOS ANTERIORES (no repitas hipótesis)\n{prev_txt}\n\n"
        f"RESUMEN DE SUS RELATOS\n{_entries_brief(db, s.max_context_chars // 3) or '(ninguno)'}\n\n"
        + (f"LA PERSONA PIDE CENTRAR EL EXPERIMENTO EN: {focus}\n\n" if focus else "")
        + "Diseña ahora el experimento siguiendo el esquema."
    )
    set_progress(job_id, "Diseñando el experimento… (1-2 minutos)")
    data = structured(
        kind="custom_test", model=s.model_deep, system=prompts.CUSTOM_TEST_SYSTEM,
        blocks=[text_block(content)], schema=schemas.CUSTOM_TEST, max_tokens=32000,
        mock_input={"focus": focus or "", "seed": len(prev)},
    )
    defn = normalize_custom(data)
    if len(defn["sections"][0]["items"]) < 4 or not defn["hypotheses"]:
        raise JobError("El experimento que diseñó la IA no era utilizable. Vuelve a intentarlo.")
    ct = CustomTest(model="mock" if is_mock() else s.model_deep, focus=focus or None, definition=defn)
    db.add(ct)
    db.commit()
    return {"custom_id": ct.id, "instrument": f"exp{ct.id}"}


def normalize_custom(d: dict) -> dict:
    d = dict(d or {})
    keymap, hyps = {}, []
    for h in [x for x in d.get("hypotheses", []) if isinstance(x, dict) and x.get("statement")][:4]:
        k = f"h{len(hyps) + 1}"
        keymap[str(h.get("key", k))] = k
        hyps.append({"key": k, "statement": str(h["statement"])[:300], "why": str(h.get("why", ""))[:600]})
    items = []
    for it in [x for x in d.get("items", []) if isinstance(x, dict) and x.get("text")][:20]:
        t = _enum(it.get("type"), ["likert", "choice", "text"], "likert")
        hyp = keymap.get(str(it.get("hypothesis", "")), hyps[0]["key"] if hyps else "")
        base = {"id": f"x{len(items) + 1:02d}", "type": t, "text": str(it["text"])[:600], "hypothesis": hyp}
        if t == "choice":
            opts = [str(o)[:300] for o in it.get("options", []) if str(o).strip()][:6]
            if len(opts) < 2:
                continue
            base["options"] = [{"value": f"o{i + 1}", "text": o} for i, o in enumerate(opts)]
        elif t == "likert":
            base["rev"] = bool(it.get("reverse"))
        items.append(base)
    n_l = sum(1 for i in items if i["type"] == "likert")
    n_c = sum(1 for i in items if i["type"] == "choice")
    n_t = sum(1 for i in items if i["type"] == "text")
    title = str(d.get("title", "")).strip()[:80] or "Experimento del oráculo"
    intro = str(d.get("intro", "")).strip()[:600]
    defn = {
        "id": "exp", "group": "experimentos", "custom": True, "icon": "flask", "visual": "custom",
        "name": title, "tagline": intro, "description": intro,
        "source": "Diseñado por el oráculo a partir de tu perfil, tus pruebas y tus relatos.",
        "minutes": max(3, math.ceil(n_l * 0.2 + n_c * 0.5 + n_t * 3)), "xp": 30, "repeat_days": None,
        "ai_hint": "Evalúa cada hipótesis con las respuestas y con lo que ya sabes de la persona.",
        "hypotheses": hyps,
        "sections": [{"key": "main", "type": "mixed", "scale": "agree7", "title": title,
                      "intro": (intro + " " if intro else "") + "Responde lo que harías o sientes de verdad, no lo que estaría bien.",
                      "items": items}],
    }
    defn["n_items"] = n_fields(defn)
    return defn
