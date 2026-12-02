"""Esquemas JSON para structured outputs de Claude.

Limitaciones de la API: sin minimum/maximum/minLength, additionalProperties siempre false,
sin esquemas recursivos. Los rangos se indican en la descripción y se validan en código.
"""
from __future__ import annotations

from ..domain import CATEGORIES, CONFIDENCE, DEPTHS, DIFFICULTIES, INSIGHT_TYPES, PERIODS, POLARITIES, PRIORITIES


def s(desc: str) -> dict:
    return {"type": "string", "description": desc}


def i(desc: str) -> dict:
    return {"type": "integer", "description": desc}


def b(desc: str) -> dict:
    return {"type": "boolean", "description": desc}


def e(values: list[str], desc: str = "") -> dict:
    d = {"type": "string", "enum": list(values)}
    if desc:
        d["description"] = desc
    return d


def arr(items: dict, desc: str = "") -> dict:
    d = {"type": "array", "items": items}
    if desc:
        d["description"] = desc
    return d


def obj(props: dict, desc: str = "") -> dict:
    d = {"type": "object", "properties": props, "required": list(props.keys()), "additionalProperties": False}
    if desc:
        d["description"] = desc
    return d


REFS = arr({"type": "integer"}, "Números de entrada (#id) que sirven de evidencia")
CAT = e(list(CATEGORIES.keys()))

ENTRY_ANALYSIS = obj({
    "summary": s("Resumen fiel de 1-3 frases de lo que cuenta la entrada, sin interpretar"),
    "themes": arr(s("tema"), "2-5 temas clave"),
    "emotional_tone": s("Tono emocional dominante en pocas palabras"),
    "period_guess": e(list(PERIODS.keys()), "Etapa vital a la que se refiere principalmente"),
    "insights": arr(obj({
        "type": e(INSIGHT_TYPES),
        "label": s("Etiqueta corta (2-5 palabras), reutilizable entre entradas"),
        "detail": s("Explicación concreta en 1-2 frases"),
        "polarity": e(POLARITIES, "Si es algo que juega a favor o en contra de la persona"),
        "confidence": e(CONFIDENCE),
        "evidence": s("Paráfrasis o cita breve del relato que lo sostiene"),
    }), "Observaciones atómicas; entre 2 y 8"),
    "self_narrative_check": s("Cómo se presenta el narrador (víctima, héroe, neutral, autocrítico...) y qué podría estar omitiendo"),
    "follow_up_questions": arr(obj({
        "text": s("Pregunta en segunda persona para profundizar"),
        "rationale": s("Qué se busca averiguar"),
        "depth": e(DEPTHS),
    }), "1-3 preguntas de seguimiento"),
    "risk_flag": b("true solo si hay señales de riesgo serio para la persona o para otros"),
    "risk_note": s("Si risk_flag es true, explica brevemente; si no, cadena vacía"),
})

BIG5 = ["apertura", "responsabilidad", "extraversion", "amabilidad", "neuroticismo"]

PROFILE = obj({
    "headline": s("Una frase directa y sin adornos que capture a la persona"),
    "summary": s("Retrato de 2-4 párrafos, honesto, con lo bueno y lo malo"),
    "archetype": obj({"name": s("Nombre evocador del arquetipo"), "description": s("2 frases")}),
    "confidence_overall": e(CONFIDENCE, "Confianza global según cantidad y calidad de datos"),
    "big_five": arr(obj({
        "trait": e(BIG5),
        "score": i("0-100"),
        "confidence": e(CONFIDENCE),
        "evidence": s("Por qué, citando hechos"),
        "entry_refs": REFS,
    }), "Exactamente los 5 rasgos"),
    "dimensions": arr(obj({
        "name": s("Dimensión (p. ej. autoestima, impulsividad, disciplina, necesidad de control, tolerancia a la frustración, autoengaño)"),
        "score": i("0-100"),
        "description": s("Qué significa su puntuación en su vida concreta"),
    }), "6-10 dimensiones relevantes para esta persona"),
    "strengths": arr(obj({
        "label": s("Fortaleza"), "detail": s("Cómo se manifiesta"), "impact": i("1-10"),
        "evidence": s("Hechos"), "entry_refs": REFS,
    })),
    "weaknesses": arr(obj({
        "label": s("Debilidad"), "detail": s("Cómo se manifiesta"), "impact": i("1-10"),
        "cost": s("Qué le está costando en la práctica"), "evidence": s("Hechos"), "entry_refs": REFS,
    })),
    "blind_spots": arr(obj({
        "label": s("Punto ciego"), "detail": s("Lo que no ve de sí misma"), "evidence": s("Señales en los relatos"),
    })),
    "patterns": arr(obj({
        "label": s("Nombre del patrón"), "trigger": s("Desencadenante"), "behavior": s("Lo que hace"),
        "consequence": s("Lo que suele pasar después"), "frequency": e(["rara", "ocasional", "frecuente", "cronica"]),
        "entry_refs": REFS,
    })),
    "contradictions": arr(obj({
        "said": s("Lo que dice o cree de sí"), "did": s("Lo que muestran sus actos"), "interpretation": s("Lectura honesta"),
    })),
    "values": arr(obj({
        "label": s("Valor"), "weight": i("0-100 importancia real"), "lived": e(["vivido", "declarado", "ambos"]),
    })),
    "fears": arr(obj({"label": s("Miedo"), "root": s("Origen probable"), "how_it_shows": s("Cómo se nota en su conducta")})),
    "cognitive_biases": arr(obj({"name": s("Sesgo"), "example": s("Ejemplo sacado de sus relatos")})),
    "attachment_style": obj({
        "tendency": e(["seguro", "ansioso", "evitativo", "desorganizado", "indeterminado"]),
        "detail": s("Explicación"), "confidence": e(CONFIDENCE),
    }),
    "decision_style": obj({
        "description": s("Cómo decide normalmente"), "under_pressure": s("Cómo decide bajo presión"),
        "typical_errors": arr(s("error típico")),
    }),
    "relationships_pattern": s("Patrón relacional general"),
    "skills": arr(obj({"label": s("Capacidad"), "level": i("0-100"), "category": e(["tecnica", "social", "creativa", "fisica", "cognitiva", "emocional"])})),
    "life_areas": arr(obj({
        "area": CAT, "score": i("0-100 cómo de sana/satisfactoria está esa área"),
        "trend": e(["sube", "baja", "estable", "desconocido"]), "note": s("Una frase"),
    }), "Una por cada área con datos"),
    "constellation_links": arr(obj({
        "from": s("label exacto de una fortaleza, debilidad, patrón, miedo o valor"),
        "to": s("label exacto de otro elemento"),
        "relation": e(["alimenta", "frena", "compensa", "nace_de", "choca_con"]),
    }), "8-20 conexiones causales entre elementos del perfil"),
    "recommendations": arr(obj({
        "title": s("Acción concreta en imperativo"), "detail": s("Qué hacer exactamente"), "area": CAT,
        "priority": e(PRIORITIES), "difficulty": e(DIFFICULTIES), "why": s("Qué problema del perfil ataca"),
        "first_step": s("Primer paso que puede hacer esta semana"),
    }), "5-10 recomendaciones"),
    "data_gaps": arr(obj({
        "topic": s("Qué falta saber"), "why_it_matters": s("Por qué importa"), "suggested_question": s("Pregunta para cubrirlo"),
    })),
    "risk_note": s("Si hay señales de riesgo serio, explícalo y recomienda ayuda profesional; si no, cadena vacía"),
})

QUESTIONS = obj({
    "questions": arr(obj({
        "text": s("Pregunta en segunda persona, concreta, que obligue a contar hechos y no opiniones"),
        "category": CAT,
        "depth": e(DEPTHS),
        "rationale": s("Qué hueco del perfil cubre o qué hipótesis pone a prueba"),
    })),
})

OUTCOME = obj({
    "wellbeing": i("-5 a 5"), "money": i("-5 a 5"), "relationships": i("-5 a 5"), "growth": i("-5 a 5"),
})

SCENARIO = obj({
    "title": s("Título corto de la situación"),
    "reading": s("Cómo es probable que la persona viva esta situación dado su perfil"),
    "assumptions": arr(s("supuesto"), "Supuestos que haces por falta de información"),
    "key_factors": arr(obj({
        "factor": s("Factor"), "weight": i("1-10"), "direction": e(["favorable", "desfavorable", "mixto"]),
        "controllable": b("¿Depende de la persona?"),
    })),
    "paths": arr(obj({
        "name": s("Nombre corto del camino"),
        "action": s("Qué decide hacer"),
        "from_user": b("true si es una opción que propuso la persona"),
        "likely_you": s("Lo que esta persona probablemente haría y sentiría de verdad en este camino, según sus patrones"),
        "score": i("0-100 valor esperado global para la persona"),
        "scenarios": arr(obj({
            "kind": e(["optimista", "probable", "pesimista", "imprevisto"]),
            "probability": i("0-100; las de un camino suman 100"),
            "title": s("Título"),
            "narrative": s("Qué pasa, 3-6 frases"),
            "timeline": arr(obj({"when": s("Momento (p. ej. 'semana 2', 'mes 3')"), "event": s("Suceso")})),
            "outcome": OUTCOME,
            "signals": arr(s("señal temprana"), "Señales que indicarían que vas hacia este escenario"),
        }), "3-4 escenarios"),
        "risks": arr(s("riesgo")),
        "your_traps": arr(s("trampa personal: patrón o sesgo propio que puede sabotear este camino")),
    }), "2-4 caminos; incluye las opciones de la persona y al menos una alternativa que no haya considerado"),
    "recommendation": obj({
        "path_name": s("Nombre exacto del camino recomendado"),
        "why": s("Razonamiento"),
        "conditions": s("Bajo qué condiciones cambiarías la recomendación"),
        "first_steps": arr(s("paso concreto")),
    }),
    "blind_spot_warning": s("Lo que la persona probablemente no está viendo en esta situación"),
    "questions_to_reflect": arr(s("pregunta")),
})

TEST_READING = obj({
    "summary": s("2-3 párrafos: qué significan estos resultados para ESTA persona, cruzándolos con sus relatos, su perfil y sus otras pruebas. "
                 "No repitas las cifras: interprétalas"),
    "confirms": arr(obj({
        "point": s("Lo que la prueba confirma de lo que ya se sabía"),
        "evidence": s("Relato, prueba o dato del perfil que lo respalda (cita #id de entrada si aplica)"),
    }), "0-5 coincidencias"),
    "contradicts": arr(obj({
        "point": s("Discrepancia entre la prueba y lo que la persona cuenta o hace"),
        "evidence": s("Hechos de los relatos o de otras pruebas (cita #id)"),
        "reading": s("Lectura honesta de la discrepancia: autoengaño, deseabilidad social, cambio reciente, contexto, error de medida…"),
    }), "0-5 discrepancias; son lo más valioso"),
    "implications": arr(s("Consecuencia concreta en su vida, sus relaciones o sus decisiones"), "3-6"),
    "hypotheses": arr(obj({
        "key": s("Clave de la hipótesis del experimento (h1, h2…)"),
        "verdict": e(["confirmada", "matizada", "refutada", "sin_datos"]),
        "evidence": s("Respuestas y hechos que llevan a ese veredicto"),
    }), "Solo si la prueba es un experimento con hipótesis; si no, lista vacía"),
    "follow_up_questions": arr(obj({
        "text": s("Pregunta en segunda persona que pida contar una escena concreta para aclarar lo más dudoso"),
        "rationale": s("Qué se busca averiguar"),
        "depth": e(DEPTHS),
        "category": CAT,
    }), "1-3 preguntas"),
    "risk_note": s("Si hay señales de riesgo serio, explícalo y recomienda ayuda profesional; si no, cadena vacía"),
})

CUSTOM_TEST = obj({
    "title": s("Nombre corto y sugerente del experimento (máx. 6 palabras)"),
    "intro": s("Qué vas a explorar, en 1-2 frases, sin revelar las hipótesis de forma que sesgue las respuestas"),
    "hypotheses": arr(obj({
        "key": s("h1, h2, h3…"),
        "statement": s("Hipótesis sobre la persona formulada como afirmación comprobable"),
        "why": s("Por qué la planteas: datos concretos del perfil, de las pruebas o de los relatos (cita #id)"),
    }), "2-4 hipótesis"),
    "items": arr(obj({
        "type": e(["likert", "choice", "text"]),
        "text": s("Enunciado en segunda persona. En choice, un escenario concreto y realista; en likert, una afirmación en primera persona"),
        "hypothesis": s("Clave de la hipótesis que pone a prueba"),
        "reverse": b("Solo likert: true si estar de acuerdo va EN CONTRA de la hipótesis; si no, false"),
        "options": arr(s("Opción de respuesta, en primera persona"), "Solo choice: 3-5 opciones que discriminen; para likert y text, lista vacía"),
    }), "10-16 ítems mezclados: escenarios con opciones, afirmaciones likert (algunas inversas) y 1-3 preguntas abiertas"),
})

PROFILE["properties"]["test_discrepancies"] = arr(obj({
    "test": s("Nombre de la prueba"),
    "measured": s("Lo que dice la prueba"),
    "observed": s("Lo que muestran los relatos o la conducta"),
    "reading": s("Interpretación honesta de la diferencia"),
}), "Diferencias entre resultados de pruebas y relatos. Lista vacía si no hay pruebas o no hay diferencias")
PROFILE["required"].append("test_discrepancies")
