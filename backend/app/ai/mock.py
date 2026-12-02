"""Respuestas simuladas con la misma forma que las de Claude.

Sirven para probar la app sin API key (modo demo) y para los tests. No analizan nada de
verdad: la interfaz muestra un aviso de MODO DEMO cuando se usan.
"""
from __future__ import annotations

import hashlib
import random
import re

from ..domain import CATEGORIES

BIG5 = ["apertura", "responsabilidad", "extraversion", "amabilidad", "neuroticismo"]


def _rng(*parts: object) -> random.Random:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(h[:12], 16))


def respond(kind: str, inp: dict) -> dict:
    return {"entry": _entry, "profile": _profile, "questions": _questions, "scenario": _scenario,
            "test_reading": _test_reading, "custom_test": _custom_test}[kind](inp)


def _entry(inp: dict) -> dict:
    text = inp.get("text", "")
    r = _rng("entry", text)
    words = [w for w in re.findall(r"[a-záéíóúñü]{6,}", text.lower())][:40]
    themes = list(dict.fromkeys(words))[:4] or ["vida cotidiana"]
    pool = [
        ("rasgo", "busca aprobación", "negativo"), ("fortaleza", "resiliencia práctica", "positivo"),
        ("patron", "evita el conflicto", "negativo"), ("valor", "lealtad", "positivo"),
        ("miedo", "miedo al rechazo", "negativo"), ("habilidad", "resolución técnica", "positivo"),
        ("debilidad", "procrastina lo importante", "negativo"), ("creencia", "hay que ganarse el cariño", "ambivalente"),
        ("deseo", "independencia", "positivo"), ("contradiccion", "dice priorizar la salud pero no duerme", "negativo"),
    ]
    picks = r.sample(pool, k=min(len(pool), 3 + r.randint(0, 2)))
    return {
        "summary": (text[:180] + "…") if len(text) > 180 else text or "Entrada vacía.",
        "themes": themes,
        "emotional_tone": r.choice(["nostálgico", "tenso", "orgulloso", "ambivalente", "melancólico"]),
        "period_guess": inp.get("period", "presente"),
        "insights": [{
            "type": t, "label": l, "detail": f"(demo) Observación simulada sobre «{l}».",
            "polarity": p, "confidence": r.choice(["baja", "media", "alta"]),
            "evidence": (text[:90] or "—"),
        } for t, l, p in picks],
        "self_narrative_check": "(demo) El narrador se presenta de forma bastante neutral; podría omitir su propio papel en el conflicto.",
        "follow_up_questions": [{
            "text": "¿Qué hiciste tú justo antes de que pasara eso?",
            "rationale": "Ver el papel propio en la situación", "depth": "profunda",
        }],
        "risk_flag": False,
        "risk_note": "",
    }


def _profile(inp: dict) -> dict:
    entries = inp.get("entries", [])
    r = _rng("profile", len(entries), inp.get("seed", 0))
    refs = [e["id"] for e in entries][:6] or []
    cats = sorted({e["category"] for e in entries}) or ["otros"]
    strengths = ["Capacidad de adaptación", "Constancia técnica", "Lealtad con los suyos", "Curiosidad práctica"]
    weaknesses = ["Dispersión entre proyectos", "Evita conversaciones difíciles", "Autoexigencia que paraliza", "Impaciencia con los resultados"]
    fears = ["Miedo al fracaso visible", "Miedo a quedarse estancado"]
    values = ["Libertad", "Independencia económica", "Lealtad", "Crecimiento"]
    patterns = ["Arranque explosivo y abandono", "Huida hacia delante"]
    links_pool = strengths + weaknesses + fears + values + patterns

    def ri(a: int, b: int) -> int:
        return r.randint(a, b)

    return {
        "headline": "(demo) Construyes mucho y rápido, pero te cuesta sostener lo que empiezas cuando deja de ser novedad.",
        "summary": ("(MODO DEMO — este perfil es simulado y no analiza tus relatos.)\n\n"
                    "Eres una persona con mucha iniciativa y facilidad para lanzarte a cosas nuevas. "
                    "Esa misma energía se dispersa: abres más frentes de los que puedes cerrar. "
                    "Cuando algo se complica en lo emocional tiendes a refugiarte en lo técnico."),
        "archetype": {"name": "El Inventor Inquieto", "description": "Mil ideas en marcha y la sensación constante de que la siguiente será la buena."},
        "confidence_overall": "baja" if len(entries) < 10 else "media",
        "big_five": [{"trait": t, "score": ri(25, 85), "confidence": "baja", "evidence": "(demo)", "entry_refs": refs[:2]} for t in BIG5],
        "dimensions": [{"name": n, "score": ri(20, 90), "description": "(demo) Valor simulado."} for n in
                       ["Autoestima", "Impulsividad", "Disciplina", "Necesidad de control", "Tolerancia a la frustración", "Autoengaño", "Ambición"]],
        "strengths": [{"label": l, "detail": "(demo)", "impact": ri(4, 9), "evidence": "(demo)", "entry_refs": refs[:2]} for l in strengths],
        "weaknesses": [{"label": l, "detail": "(demo)", "impact": ri(4, 9), "cost": "(demo) Te cuesta tiempo y energía.", "evidence": "(demo)", "entry_refs": refs[:2]} for l in weaknesses],
        "blind_spots": [{"label": "Confundir actividad con avance", "detail": "(demo) Estar ocupado no es lo mismo que progresar.", "evidence": "(demo)"}],
        "patterns": [{"label": patterns[0], "trigger": "Idea nueva", "behavior": "Te vuelcas al 100%", "consequence": "Abandonas al aparecer lo aburrido", "frequency": "frecuente", "entry_refs": refs[:2]},
                     {"label": patterns[1], "trigger": "Malestar emocional", "behavior": "Empiezas otro proyecto", "consequence": "El problema sigue ahí", "frequency": "ocasional", "entry_refs": refs[:1]}],
        "contradictions": [{"said": "Quiero estabilidad", "did": "Cambio de rumbo cada pocas semanas", "interpretation": "(demo) Valoras la estabilidad como idea, pero la novedad te engancha más."}],
        "values": [{"label": v, "weight": ri(40, 95), "lived": r.choice(["vivido", "declarado", "ambos"])} for v in values],
        "fears": [{"label": f, "root": "(demo)", "how_it_shows": "(demo)"} for f in fears],
        "cognitive_biases": [{"name": "Optimismo de planificación", "example": "(demo) Calculas plazos demasiado cortos."}],
        "attachment_style": {"tendency": "indeterminado", "detail": "(demo) Faltan datos.", "confidence": "baja"},
        "decision_style": {"description": "(demo) Intuitivo y rápido.", "under_pressure": "(demo) Decides antes de tener la información.", "typical_errors": ["Subestimar el tiempo", "No pedir opinión"]},
        "relationships_pattern": "(demo) Cercano con pocos, distante con la mayoría.",
        "skills": [{"label": l, "level": ri(40, 90), "category": c} for l, c in
                   [("Programación", "tecnica"), ("Orientación", "cognitiva"), ("Resistencia física", "fisica"), ("Negociación", "social"), ("Creatividad", "creativa")]],
        "life_areas": [{"area": c, "score": ri(25, 85), "trend": r.choice(["sube", "baja", "estable"]), "note": "(demo)"} for c in cats],
        "constellation_links": [{"from": r.choice(links_pool), "to": r.choice(links_pool), "relation": r.choice(["alimenta", "frena", "compensa", "nace_de", "choca_con"])} for _ in range(12)],
        "recommendations": [
            {"title": "Cierra un proyecto antes de abrir otro", "detail": "(demo) Elige el que tenga más impacto y llévalo a una versión usable.", "area": "trabajo", "priority": "alta", "difficulty": "media", "why": "Dispersión entre proyectos", "first_step": "Haz una lista de proyectos abiertos y archiva todos menos uno."},
            {"title": "Ten la conversación que llevas evitando", "detail": "(demo)", "area": "familia", "priority": "media", "difficulty": "dificil", "why": "Evitas el conflicto", "first_step": "Escribe en una frase lo que necesitas decir."},
            {"title": "Duerme 7 horas cinco noches seguidas", "detail": "(demo)", "area": "salud", "priority": "media", "difficulty": "facil", "why": "Base de todo lo demás", "first_step": "Pon una alarma para irte a dormir."},
        ],
        "data_gaps": [{"topic": "Infancia", "why_it_matters": "(demo) Explica patrones actuales.", "suggested_question": "¿Qué recuerdas de tu casa a los 8 años?"}],
        "test_discrepancies": [{"test": "Motor interno", "measured": "(demo) Dices terminar lo que empiezas",
                                "observed": "(demo) Tus relatos hablan de varios proyectos abandonados",
                                "reading": "(demo) Te ves más constante de lo que muestran tus actos."}] if inp.get("tests") else [],
        "risk_note": "",
    }


def _questions(inp: dict) -> dict:
    r = _rng("questions", inp.get("seed", 0), inp.get("count", 5))
    low = inp.get("low_categories") or list(CATEGORIES.keys())
    templates = [
        "Cuenta la última vez que {x}. ¿Qué hiciste exactamente?",
        "¿Qué es lo que nunca le contarías a nadie sobre {x}?",
        "Describe una escena concreta en la que {x}.",
    ]
    topics = {
        "infancia": "te sentiste injustamente tratado de niño", "familia": "discutiste con alguien de tu familia",
        "pareja": "una relación se enfrió por algo que hiciste tú", "amistades": "fallaste a un amigo",
        "trabajo": "abandonaste un proyecto", "dinero": "gastaste dinero para sentirte mejor",
        "salud": "ignoraste una señal de tu cuerpo", "mente": "no pudiste controlar una emoción",
        "hobbies": "un hobby se convirtió en obligación", "capacidades": "alguien te demostró que no eras tan bueno en algo",
        "valores": "traicionaste un principio propio", "miedos": "el miedo decidió por ti",
        "suenos": "renunciaste a un sueño", "decisiones": "tomaste una decisión en caliente", "otros": "te sorprendiste a ti mismo",
    }
    out = []
    for n in range(int(inp.get("count", 5))):
        cat = low[n % len(low)]
        out.append({
            "text": r.choice(templates).format(x=topics.get(cat, "algo te marcó")),
            "category": cat,
            "depth": r.choice(["ligera", "profunda", "incomoda"]),
            "rationale": "(demo) Área con pocos datos.",
        })
    return {"questions": out}


def _scenario(inp: dict) -> dict:
    situation = inp.get("situation", "")
    options = inp.get("options") or ["Hacerlo", "No hacerlo"]
    r = _rng("scenario", situation, *options)

    def outcome() -> dict:
        return {k: r.randint(-4, 5) for k in ("wellbeing", "money", "relationships", "growth")}

    def scen(kind: str, p: int, name: str) -> dict:
        return {
            "kind": kind, "probability": p, "title": f"{kind.capitalize()}: {name}",
            "narrative": f"(demo) Escenario {kind} simulado para «{name}». En el modo real Claude describe aquí qué pasaría paso a paso según tu perfil.",
            "timeline": [{"when": "Semana 1", "event": "Das el primer paso"}, {"when": "Mes 1", "event": "Primeros resultados"}, {"when": "Mes 3", "event": "Punto de inflexión"}],
            "outcome": outcome(),
            "signals": ["Duermes peor", "Te descubres posponiendo"] if kind == "pesimista" else ["Mantienes la rutina dos semanas"],
        }

    paths = []
    names = list(options[:3]) + ["Alternativa: una prueba pequeña y reversible"]
    for idx, name in enumerate(names):
        a = r.randint(15, 30)
        b = r.randint(35, 50)
        c = r.randint(10, 25)
        d = max(5, 100 - a - b - c)
        paths.append({
            "name": name[:60], "action": name, "from_user": idx < len(options[:3]),
            "likely_you": "(demo) Empiezas con mucha energía y a las tres semanas te asaltan las dudas.",
            "score": r.randint(30, 85),
            "scenarios": [scen("optimista", a, name), scen("probable", b, name), scen("pesimista", c, name), scen("imprevisto", d, name)],
            "risks": ["(demo) Riesgo económico", "(demo) Desgaste"],
            "your_traps": ["(demo) Abandonar cuando deja de ser nuevo"],
        })
    best = max(paths, key=lambda p: p["score"])
    return {
        "title": (situation[:60] or "Situación hipotética"),
        "reading": "(MODO DEMO — simulación ficticia.) Así es como probablemente vivirías esta situación según tu perfil.",
        "assumptions": ["(demo) Tu situación económica actual se mantiene"],
        "key_factors": [{"factor": "Ahorros disponibles", "weight": 8, "direction": "mixto", "controllable": True},
                        {"factor": "Mercado laboral", "weight": 6, "direction": "desfavorable", "controllable": False},
                        {"factor": "Tu constancia", "weight": 9, "direction": "mixto", "controllable": True}],
        "paths": paths,
        "recommendation": {"path_name": best["name"], "why": "(demo) Mayor valor esperado con riesgo controlado.",
                           "conditions": "(demo) Si tus ahorros bajan de 3 meses de gastos, recomendaría otro camino.",
                           "first_steps": ["Define qué significa éxito en 90 días", "Habla con alguien que ya lo haya hecho"]},
        "blind_spot_warning": "(demo) Estás valorando sobre todo el resultado, no el coste diario del camino.",
        "questions_to_reflect": ["¿Qué harías si supieras que no puede salir mal?", "¿Qué te diría tu yo de dentro de 5 años?"],
    }


def _test_reading(inp: dict) -> dict:
    name = inp.get("name", "la prueba")
    return {
        "summary": (f"(MODO DEMO — lectura simulada de «{name}».)\n\n"
                    "En el modo real, el oráculo cruza aquí tus puntuaciones con tus relatos y tus otras pruebas: qué confirma, "
                    "qué contradice y qué significa para tus decisiones."),
        "confirms": [{"point": "(demo) Lo que la prueba confirma", "evidence": "(demo) Un relato que lo respalda"}],
        "contradicts": [{"point": "(demo) Dices una cosa y tus relatos muestran otra", "evidence": "(demo) Entrada de ejemplo",
                         "reading": "(demo) Puede ser deseabilidad social o un cambio reciente."}],
        "implications": ["(demo) Consecuencia concreta en tus decisiones", "(demo) Algo a vigilar en tus relaciones"],
        "hypotheses": [{"key": h["key"], "verdict": ["confirmada", "matizada", "refutada"][i % 3], "evidence": "(demo)"}
                       for i, h in enumerate(inp.get("hypotheses") or [])],
        "follow_up_questions": [{"text": "(demo) Cuenta la última vez que actuaste justo al revés de lo que dice esta prueba.",
                                 "rationale": "Contrastar autoinforme y conducta", "depth": "profunda", "category": "mente"}],
        "risk_note": "",
    }


def _custom_test(inp: dict) -> dict:
    focus = inp.get("focus") or ""
    return {
        "title": "(demo) La chispa y el combustible",
        "intro": "(demo) Exploramos qué te hace arrancar proyectos y qué te hace dejarlos." + (f" Foco pedido: {focus}." if focus else ""),
        "hypotheses": [
            {"key": "h1", "statement": "Abandonas los proyectos cuando dejan de ser nuevos, no cuando se complican.", "why": "(demo)"},
            {"key": "h2", "statement": "Buscas la aprobación de los demás antes de comprometerte con una meta.", "why": "(demo)"},
        ],
        "items": [
            {"type": "likert", "text": "Me aburro de un proyecto en cuanto entiendo cómo funciona.", "hypothesis": "h1", "reverse": False, "options": []},
            {"type": "likert", "text": "Lo que más me hace dejar algo es encontrarme un problema difícil.", "hypothesis": "h1", "reverse": True, "options": []},
            {"type": "choice", "text": "Llevas tres semanas con un proyecto. Funciona, pero ahora toca la parte repetitiva. ¿Qué haces?",
             "hypothesis": "h1", "reverse": False,
             "options": ["Sigo, aunque me aburra", "Lo dejo aparcado y empiezo otra cosa", "Busco a alguien que haga esa parte", "Lo rediseño para que vuelva a ser interesante"]},
            {"type": "likert", "text": "Antes de lanzarme a algo, necesito que alguien me diga que es buena idea.", "hypothesis": "h2", "reverse": False, "options": []},
            {"type": "likert", "text": "Me da igual lo que opinen otros de mis proyectos.", "hypothesis": "h2", "reverse": True, "options": []},
            {"type": "choice", "text": "Le cuentas una idea a un amigo y no le entusiasma. ¿Qué pasa con la idea?",
             "hypothesis": "h2", "reverse": False,
             "options": ["Nada, sigo igual", "Me hace dudar un par de días", "La abandono", "Me motiva más para demostrarle que se equivoca"]},
            {"type": "text", "text": "Cuenta el último proyecto que dejaste: el momento exacto en que decidiste no seguir.", "hypothesis": "h1", "reverse": False, "options": []},
        ],
    }
