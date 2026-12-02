"""Catálogo de pruebas de Horaculo.

Cada prueba es un diccionario de datos: el frontend la pinta de forma genérica y el backend la
valida y la puntúa (scoring.py). Los cuestionarios validados usados son de dominio público o de
uso libre no comercial (se cita la fuente en cada uno); las traducciones son propias. Los
juegos, dilemas cotidianos, escenarios y preguntas abiertas son originales de Horaculo.

Tipos de sección: likert (por defecto), mixed (cada ítem lleva su propio tipo), mpl (lista de
precios múltiple, una pantalla), allocate (reparto de puntos, una pantalla) y game (juego).
Tipos de ítem: likert, choice, number, text, slider, dual (dos deslizadores) y pair (duelo).
"""
from __future__ import annotations

from . import ipip

GROUPS: list[dict] = [
    {"key": "personalidad", "name": "Personalidad", "desc": "Cuestionarios validados: rasgos, valores, vínculos y lo que preferirías no ver."},
    {"key": "estado", "name": "Cómo estás ahora", "desc": "Fotos del momento. Repítelas cada cierto tiempo para ver la evolución."},
    {"key": "decisiones", "name": "Juegos de decisión", "desc": "Economía conductual: cómo arriesgas, esperas, confías y repartes cuando hay algo en juego."},
    {"key": "mente", "name": "Mente en acción", "desc": "Pruebas de rendimiento: no se trata de lo que dices de ti, sino de lo que haces."},
    {"key": "dilemas", "name": "Dilemas y escenarios", "desc": "Situaciones hipotéticas para ver cómo decides cuando no hay respuesta cómoda."},
    {"key": "historia", "name": "Tu historia", "desc": "Preguntas sobre tu vida para que el oráculo entienda de dónde vienes y a dónde quieres ir."},
    {"key": "experimentos", "name": "Experimentos del oráculo", "desc": "Pruebas fabricadas por la IA para poner a prueba sus propias hipótesis sobre ti."},
]

# Orden sugerido para quien empieza: de lo rápido y ligero a lo largo y profundo.
RECOMMENDED_ORDER = [
    "cronotipo", "termometro", "bigfive", "duelo", "valores", "riesgo", "conflictos", "apego", "voluntad",
    "globo", "autoestima", "reflexion", "confianza", "paciencia", "moral", "emociones", "lado_oscuro",
    "rueda", "subasta", "stroop", "memoria", "frases", "y_si", "capitulos",
]


def _likert(prefix: str, texts: list[str], **extra) -> list[dict]:
    return [{"id": f"{prefix}{i + 1:02d}", "text": t, **extra} for i, t in enumerate(texts)]


# ---------------------------------------------------------------- Personalidad
BIGFIVE = {
    "id": "bigfive", "group": "personalidad", "icon": "sparkles", "visual": "bigfive",
    "name": "Los cinco grandes",
    "tagline": "El mapa de personalidad más usado por la psicología científica, con sus 30 facetas.",
    "description": "Mide los cinco grandes rasgos (neuroticismo, extraversión, apertura, amabilidad y responsabilidad) "
                   "y sus 30 facetas. Es la base sobre la que el oráculo compara lo que dices de ti con lo que cuentas en tus relatos.",
    "source": "IPIP-NEO-120 (Johnson, 2014), International Personality Item Pool. Dominio público.",
    "minutes": 15, "xp": 80, "repeat_days": 180,
    "ai_hint": "Compara cada dominio y sobre todo las facetas extremas con la conducta que aparece en los relatos. "
               "Busca facetas que se contradigan con hechos concretos (p. ej. autodisciplina alta y muchos proyectos abandonados).",
    "sections": [{
        "key": "main", "type": "likert", "scale": "describe5",
        "title": "Cómo eres en general",
        "intro": "Lee cada frase y marca hasta qué punto te describe tal como eres ahora, no como te gustaría ser. "
                 "Compárate con gente de tu edad y sexo. Responde rápido: la primera impresión suele ser la más honesta.",
        "items": ipip.items(),
    }],
}

PVQ_ITEMS = [
    ("autodireccion", "Para esta persona es importante pensar ideas nuevas y ser creativa. Le gusta hacer las cosas a su manera, de forma original."),
    ("poder", "Para esta persona es importante ser rica. Quiere tener mucho dinero y cosas caras."),
    ("universalismo", "Cree que es importante que todas las personas del mundo sean tratadas por igual. Piensa que todo el mundo debería tener las mismas oportunidades."),
    ("logro", "Para esta persona es importante demostrar lo que vale. Quiere que la gente admire lo que hace."),
    ("seguridad", "Para esta persona es importante vivir en un entorno seguro. Evita cualquier cosa que pueda poner en peligro su seguridad."),
    ("estimulacion", "Le gustan las sorpresas y siempre está buscando cosas nuevas que hacer. Cree que es importante hacer muchas cosas distintas en la vida."),
    ("conformidad", "Cree que la gente debe hacer lo que se le dice. Piensa que hay que cumplir las normas siempre, incluso cuando nadie está mirando."),
    ("universalismo", "Para esta persona es importante escuchar a la gente que es distinta a ella. Aunque no esté de acuerdo, quiere entenderla."),
    ("tradicion", "Para esta persona es importante ser humilde y modesta. Intenta no llamar la atención."),
    ("hedonismo", "Pasarlo bien es importante para esta persona. Le gusta darse caprichos."),
    ("autodireccion", "Para esta persona es importante tomar sus propias decisiones sobre lo que hace. Le gusta ser libre y no depender de nadie."),
    ("benevolencia", "Para esta persona es muy importante ayudar a la gente que tiene alrededor. Quiere cuidar de su bienestar."),
    ("logro", "Tener mucho éxito es importante para esta persona. Espera que la gente reconozca sus logros."),
    ("seguridad", "Para esta persona es importante que el Estado garantice su seguridad frente a cualquier amenaza. Quiere un Estado fuerte que defienda a sus ciudadanos."),
    ("estimulacion", "Busca aventuras y le gusta arriesgarse. Quiere tener una vida emocionante."),
    ("conformidad", "Para esta persona es importante comportarse siempre correctamente. Quiere evitar hacer cualquier cosa que la gente considere que está mal."),
    ("poder", "Para esta persona es importante que los demás la respeten. Quiere que la gente haga lo que dice."),
    ("benevolencia", "Para esta persona es importante ser leal a sus amigos. Quiere entregarse a la gente cercana."),
    ("universalismo", "Cree firmemente que hay que cuidar la naturaleza. Proteger el medio ambiente es importante para esta persona."),
    ("tradicion", "La tradición es importante para esta persona. Intenta seguir las costumbres que le han transmitido su religión o su familia."),
    ("hedonismo", "Busca cualquier ocasión para divertirse. Para esta persona es importante hacer cosas que le den placer."),
]

VALORES = {
    "id": "valores", "group": "personalidad", "icon": "compass", "visual": "values",
    "name": "Brújula de valores",
    "tagline": "Qué te mueve de verdad cuando tienes que elegir entre cosas buenas.",
    "description": "Mide los diez valores básicos de Schwartz (autodirección, estimulación, hedonismo, logro, poder, seguridad, "
                   "conformidad, tradición, benevolencia y universalismo) y las tensiones entre ellos.",
    "source": "Portrait Values Questionnaire de 21 ítems (Schwartz), versión de la Encuesta Social Europea. Uso libre.",
    "minutes": 4, "xp": 30, "repeat_days": 365,
    "ai_hint": "Contrasta los valores medidos con los que aparecen vividos o solo declarados en el perfil. "
               "Señala si las decisiones que cuenta en sus relatos siguen sus valores dominantes o los traicionan.",
    "sections": [{
        "key": "main", "type": "likert", "scale": "like6",
        "title": "¿Cuánto se parece a ti?",
        "intro": "Vas a leer descripciones breves de distintas personas. Para cada una, piensa cuánto se parece o no a ti.",
        "items": [{"id": f"v{i + 1:02d}", "text": t, "value": v} for i, (v, t) in enumerate(PVQ_ITEMS)],
    }],
}

ECR_ANX = [
    "Me da miedo perder el amor de mi pareja.",
    "A menudo me preocupa que mi pareja no quiera seguir conmigo.",
    "A menudo me preocupa que mi pareja no me quiera de verdad.",
    "Me preocupa que mis parejas no se preocupen por mí tanto como yo por ellas.",
    "A menudo desearía que lo que siente mi pareja por mí fuera tan fuerte como lo que siento yo.",
    "Me preocupo mucho por mis relaciones.",
    "Cuando mi pareja no está, me preocupa que se interese por otra persona.",
    "Cuando muestro lo que siento a una pareja, me da miedo que no sienta lo mismo por mí.",
    "Rara vez me preocupa que mi pareja me deje.",
    "Mi pareja me hace dudar de mí mismo.",
    "No suelo preocuparme por que me abandonen.",
    "Siento que mis parejas no quieren tanta cercanía como a mí me gustaría.",
    "A veces mis parejas cambian lo que sienten por mí sin razón aparente.",
    "Mis ganas de estar muy unido a alguien a veces asustan a la gente.",
    "Me da miedo que, cuando una pareja me conozca de verdad, no le guste quién soy.",
    "Me enfurece no recibir de mi pareja el cariño y el apoyo que necesito.",
    "Me preocupa no estar a la altura de los demás.",
    "Mi pareja solo parece fijarse en mí cuando estoy enfadado.",
]
ECR_AVO = [
    "Prefiero no enseñarle a mi pareja lo que siento en el fondo.",
    "Me siento cómodo compartiendo con mi pareja mis pensamientos y sentimientos íntimos.",
    "Me cuesta permitirme depender de mis parejas.",
    "Me siento muy cómodo teniendo cercanía con mis parejas.",
    "No me siento cómodo abriéndome a mis parejas.",
    "Prefiero no tener demasiada cercanía con mis parejas.",
    "Me incomoda que una pareja quiera estar muy cerca de mí.",
    "Me resulta relativamente fácil intimar con mi pareja.",
    "No me cuesta acercarme a mi pareja.",
    "Suelo hablar de mis problemas y preocupaciones con mi pareja.",
    "Me ayuda recurrir a mi pareja cuando lo necesito.",
    "Le cuento casi todo a mi pareja.",
    "Hablo las cosas con mi pareja.",
    "Me pongo nervioso cuando mis parejas se acercan demasiado.",
    "Me siento cómodo dependiendo de mis parejas.",
    "Me resulta fácil depender de mis parejas.",
    "Me resulta fácil ser cariñoso con mi pareja.",
    "Mi pareja me entiende de verdad, a mí y lo que necesito.",
]
ECR_REV = {9, 11, 20, 22, 26, 27, 28, 29, 30, 31, 33, 34, 35, 36}

APEGO = {
    "id": "apego", "group": "personalidad", "icon": "heart", "visual": "attachment",
    "name": "Cómo te vinculas",
    "tagline": "Tu estilo de apego adulto: cuánto temes que te dejen y cuánto te cuesta dejar que se acerquen.",
    "description": "Mide las dos dimensiones del apego adulto en pareja: ansiedad (miedo al abandono, necesidad de confirmación) "
                   "y evitación (incomodidad con la intimidad y la dependencia). Su combinación da cuatro estilos.",
    "source": "Experiences in Close Relationships – Revised (Fraley, Waller y Brennan, 2000). Uso libre no comercial.",
    "minutes": 6, "xp": 40, "repeat_days": 365,
    "ai_hint": "Compara el estilo medido con lo que cuenta de sus parejas, familia y amistades. "
               "Mira si el patrón de ansiedad o evitación aparece también fuera de la pareja.",
    "sections": [{
        "key": "main", "type": "likert", "scale": "agree7",
        "title": "Tus relaciones de pareja",
        "intro": "Piensa en cómo vives en general las relaciones de pareja, no solo en lo que pasa en una relación concreta. "
                 "Si ahora no tienes pareja, responde pensando en tus relaciones anteriores o en cómo sueles sentirte.",
        "items": [{"id": f"a{i + 1:02d}", "text": t, "dim": "ansiedad", "rev": (i + 1) in ECR_REV} for i, t in enumerate(ECR_ANX)]
        + [{"id": f"a{i + 19:02d}", "text": t, "dim": "evitacion", "rev": (i + 19) in ECR_REV} for i, t in enumerate(ECR_AVO)],
    }],
}
# Se intercalan ansiedad y evitación para que no se note el bloque.
APEGO["sections"][0]["items"] = [x for pair in zip(APEGO["sections"][0]["items"][:18], APEGO["sections"][0]["items"][18:]) for x in pair]

LADO_OSCURO = {
    "id": "lado_oscuro", "group": "personalidad", "icon": "moon", "visual": "dark",
    "name": "El lado oscuro",
    "tagline": "Maquiavelismo, psicopatía y narcisismo. Todos tenemos un poco. ¿Cuánto tú?",
    "description": "La «tríada oscura»: manipular para conseguir lo que quieres, frialdad y falta de remordimiento, y necesidad "
                   "de admiración y estatus. Es una escala de rasgos normales en la población, no un diagnóstico.",
    "source": "Dirty Dozen (Jonason y Webster, 2010). Uso libre en investigación.",
    "minutes": 2, "xp": 20, "repeat_days": 365,
    "ai_hint": "Contrasta con los relatos: ¿aparecen manipulación, frialdad o búsqueda de estatus en cómo cuenta sus conflictos? "
               "Si las puntuaciones son muy bajas, valora si hay deseabilidad social.",
    "sections": [{
        "key": "main", "type": "likert", "scale": "agree7",
        "title": "Sin filtro",
        "intro": "Nadie más va a ver esto. Aquí lo útil no es quedar bien sino acertar: marca hasta qué punto estás de acuerdo con cada frase.",
        "items": [
            {"id": "d01", "text": "Tiendo a manipular a los demás para salirme con la mía.", "dim": "maquiavelismo"},
            {"id": "d02", "text": "Tiendo a no sentir remordimientos.", "dim": "psicopatia"},
            {"id": "d03", "text": "Tiendo a querer que los demás me admiren.", "dim": "narcisismo"},
            {"id": "d04", "text": "He recurrido al engaño o a la mentira para salirme con la mía.", "dim": "maquiavelismo"},
            {"id": "d05", "text": "Tiendo a no preocuparme por la moralidad de mis actos.", "dim": "psicopatia"},
            {"id": "d06", "text": "Tiendo a querer que los demás me presten atención.", "dim": "narcisismo"},
            {"id": "d07", "text": "He usado el halago para salirme con la mía.", "dim": "maquiavelismo"},
            {"id": "d08", "text": "Tiendo a ser frío o insensible.", "dim": "psicopatia"},
            {"id": "d09", "text": "Tiendo a buscar prestigio o estatus.", "dim": "narcisismo"},
            {"id": "d10", "text": "Tiendo a aprovecharme de los demás para mis propios fines.", "dim": "maquiavelismo"},
            {"id": "d11", "text": "Tiendo a ser cínico.", "dim": "psicopatia"},
            {"id": "d12", "text": "Tiendo a esperar favores especiales de los demás.", "dim": "narcisismo"},
        ],
    }],
}

AUTOESTIMA = {
    "id": "autoestima", "group": "personalidad", "icon": "shield", "visual": "selfesteem",
    "name": "Cómo te tratas",
    "tagline": "Lo que piensas de ti y cómo te hablas cuando fallas.",
    "description": "Dos medidas complementarias: la autoestima global (cuánto te valoras) y la autocompasión (cómo te tratas cuando "
                   "las cosas salen mal: con amabilidad o con dureza, sintiéndote parte de la humanidad o aislado, con perspectiva u obsesionado).",
    "source": "Escala de Autoestima de Rosenberg (1965), uso libre; Self-Compassion Scale–Short Form (Raes, Pommier, Neff y Van Gucht, 2011), uso libre.",
    "minutes": 5, "xp": 30, "repeat_days": 180,
    "ai_hint": "Busca en los relatos cómo se habla a sí mismo tras un fracaso. Una autoestima alta con autocompasión baja "
               "sugiere autoestima condicionada al rendimiento.",
    "sections": [
        {
            "key": "rses", "type": "likert", "scale": "agree4", "title": "Lo que piensas de ti",
            "intro": "Marca hasta qué punto estás de acuerdo con cada frase.",
            "items": [
                {"id": "r01", "text": "En general, estoy satisfecho conmigo mismo.", "rev": False},
                {"id": "r02", "text": "A veces pienso que no sirvo para nada.", "rev": True},
                {"id": "r03", "text": "Creo que tengo varias cualidades buenas.", "rev": False},
                {"id": "r04", "text": "Soy capaz de hacer las cosas tan bien como la mayoría de la gente.", "rev": False},
                {"id": "r05", "text": "Siento que no tengo muchos motivos para sentirme orgulloso.", "rev": True},
                {"id": "r06", "text": "A veces me siento realmente inútil.", "rev": True},
                {"id": "r07", "text": "Siento que soy una persona valiosa, al menos tanto como los demás.", "rev": False},
                {"id": "r08", "text": "Ojalá me respetara más a mí mismo.", "rev": True},
                {"id": "r09", "text": "En definitiva, tiendo a pensar que soy un fracaso.", "rev": True},
                {"id": "r10", "text": "Tengo una actitud positiva hacia mí mismo.", "rev": False},
            ],
        },
        {
            "key": "scs", "type": "likert", "scale": "often5", "title": "Cómo te tratas cuando fallas",
            "intro": "Ahora piensa en cómo te sueles comportar contigo mismo en los momentos difíciles.",
            "items": [
                {"id": "s01", "text": "Cuando fracaso en algo importante para mí, me consume la sensación de no estar a la altura.", "dim": "sobreidentificacion"},
                {"id": "s02", "text": "Intento ser comprensivo y paciente con las partes de mi personalidad que no me gustan.", "dim": "amabilidad"},
                {"id": "s03", "text": "Cuando pasa algo doloroso, intento ver la situación con equilibrio.", "dim": "atencion"},
                {"id": "s04", "text": "Cuando estoy de bajón, tiendo a pensar que casi todo el mundo es más feliz que yo.", "dim": "aislamiento"},
                {"id": "s05", "text": "Intento ver mis fallos como parte de la condición humana.", "dim": "humanidad"},
                {"id": "s06", "text": "Cuando paso por una época muy dura, me doy el cuidado y el cariño que necesito.", "dim": "amabilidad"},
                {"id": "s07", "text": "Cuando algo me afecta, intento mantener mis emociones en equilibrio.", "dim": "atencion"},
                {"id": "s08", "text": "Cuando fracaso en algo importante para mí, tiendo a sentirme solo en mi fracaso.", "dim": "aislamiento"},
                {"id": "s09", "text": "Cuando estoy de bajón, tiendo a obsesionarme con todo lo que va mal.", "dim": "sobreidentificacion"},
                {"id": "s10", "text": "Cuando me siento poco capaz en algo, intento recordar que a casi todo el mundo le pasa.", "dim": "humanidad"},
                {"id": "s11", "text": "Desapruebo y juzgo con dureza mis propios defectos y carencias.", "dim": "autojuicio"},
                {"id": "s12", "text": "Soy intolerante e impaciente con las partes de mi personalidad que no me gustan.", "dim": "autojuicio"},
            ],
        },
    ],
}

EMOCIONES = {
    "id": "emociones", "group": "personalidad", "icon": "waves", "visual": "emotions",
    "name": "Qué haces con lo que sientes",
    "tagline": "¿Le das la vuelta a lo que sientes o te lo tragas?",
    "description": "Mide dos estrategias de regulación emocional: la reevaluación (cambiar cómo interpretas una situación para "
                   "sentirte distinto) y la supresión (no dejar que se note lo que sientes).",
    "source": "Emotion Regulation Questionnaire (Gross y John, 2003). Uso libre.",
    "minutes": 2, "xp": 20, "repeat_days": 365,
    "ai_hint": "Busca en los relatos si oculta lo que siente (supresión) o si reinterpreta. La supresión alta suele ir con relaciones "
               "más distantes y con explosiones diferidas.",
    "sections": [{
        "key": "main", "type": "likert", "scale": "agree7", "title": "Tu vida emocional",
        "intro": "Estas frases hablan de cómo controlas (es decir, cómo regulas y manejas) tus emociones. Marca hasta qué punto estás de acuerdo.",
        "items": [
            {"id": "e01", "text": "Cuando quiero sentir más emociones positivas (como alegría o diversión), cambio aquello en lo que estoy pensando.", "dim": "reevaluacion"},
            {"id": "e02", "text": "Me guardo mis emociones para mí.", "dim": "supresion"},
            {"id": "e03", "text": "Cuando quiero sentir menos emociones negativas (como tristeza o rabia), cambio aquello en lo que estoy pensando.", "dim": "reevaluacion"},
            {"id": "e04", "text": "Cuando siento emociones positivas, tengo cuidado de no expresarlas.", "dim": "supresion"},
            {"id": "e05", "text": "Cuando me enfrento a una situación estresante, me obligo a pensar en ella de una forma que me ayude a mantener la calma.", "dim": "reevaluacion"},
            {"id": "e06", "text": "Controlo mis emociones no expresándolas.", "dim": "supresion"},
            {"id": "e07", "text": "Cuando quiero sentir más emociones positivas, cambio mi forma de pensar sobre la situación.", "dim": "reevaluacion"},
            {"id": "e08", "text": "Controlo mis emociones cambiando mi forma de pensar sobre la situación en la que estoy.", "dim": "reevaluacion"},
            {"id": "e09", "text": "Cuando siento emociones negativas, me aseguro de no expresarlas.", "dim": "supresion"},
            {"id": "e10", "text": "Cuando quiero sentir menos emociones negativas, cambio mi forma de pensar sobre la situación.", "dim": "reevaluacion"},
        ],
    }],
}

VOLUNTAD = {
    "id": "voluntad", "group": "personalidad", "icon": "flame", "visual": "willpower",
    "name": "Motor interno",
    "tagline": "Constancia, autocontrol y si crees que la gente puede cambiar.",
    "description": "Tres piezas de la fuerza de voluntad: la determinación (mantener el interés y el esfuerzo en metas largas), "
                   "el autocontrol en el día a día y tu mentalidad: si crees que la inteligencia y la forma de ser se pueden cambiar.",
    "source": "Grit-S (Duckworth y Quinn, 2009); Brief Self-Control Scale (Tangney, Baumeister y Boone, 2004); "
              "escalas de teorías implícitas de Dweck (Dweck, Chiu y Hong, 1995). Uso libre no comercial.",
    "minutes": 5, "xp": 35, "repeat_days": 180,
    "ai_hint": "Contrasta la constancia de interés con la cantidad de proyectos empezados y abandonados que aparecen en los relatos. "
               "Una mentalidad fija sobre la personalidad es relevante para cómo encajará las recomendaciones.",
    "sections": [
        {
            "key": "grit", "type": "likert", "scale": "like5", "title": "Determinación",
            "intro": "¿Cuánto se parece a ti cada frase? No pienses en cómo te gustaría ser, sino en cómo eres.",
            "items": [
                {"id": "g01", "text": "Las ideas y proyectos nuevos a veces me distraen de los anteriores.", "dim": "constancia", "rev": True},
                {"id": "g02", "text": "Los contratiempos no me desaniman.", "dim": "esfuerzo", "rev": False},
                {"id": "g03", "text": "Me he obsesionado con una idea o un proyecto durante un tiempo y después he perdido el interés.", "dim": "constancia", "rev": True},
                {"id": "g04", "text": "Soy muy trabajador.", "dim": "esfuerzo", "rev": False},
                {"id": "g05", "text": "A menudo me pongo una meta y más tarde decido perseguir otra distinta.", "dim": "constancia", "rev": True},
                {"id": "g06", "text": "Me cuesta mantener la concentración en proyectos que tardan más de unos meses en completarse.", "dim": "constancia", "rev": True},
                {"id": "g07", "text": "Termino todo lo que empiezo.", "dim": "esfuerzo", "rev": False},
                {"id": "g08", "text": "Soy constante y aplicado.", "dim": "esfuerzo", "rev": False},
            ],
        },
        {
            "key": "bscs", "type": "likert", "scale": "like5", "title": "Autocontrol",
            "intro": "Sigue igual: ¿cuánto se parece a ti?",
            "items": [
                {"id": "c01", "text": "Se me da bien resistir las tentaciones.", "rev": False},
                {"id": "c02", "text": "Me cuesta romper con los malos hábitos.", "rev": True},
                {"id": "c03", "text": "Soy vago.", "rev": True},
                {"id": "c04", "text": "Digo cosas inapropiadas.", "rev": True},
                {"id": "c05", "text": "Hago cosas que me perjudican si son divertidas.", "rev": True},
                {"id": "c06", "text": "Rechazo las cosas que son malas para mí.", "rev": False},
                {"id": "c07", "text": "Ojalá tuviera más autodisciplina.", "rev": True},
                {"id": "c08", "text": "La gente diría que tengo una autodisciplina de hierro.", "rev": False},
                {"id": "c09", "text": "El placer y la diversión a veces me impiden terminar el trabajo.", "rev": True},
                {"id": "c10", "text": "Me cuesta concentrarme.", "rev": True},
                {"id": "c11", "text": "Soy capaz de trabajar con eficacia en objetivos a largo plazo.", "rev": False},
                {"id": "c12", "text": "A veces no puedo evitar hacer algo aunque sepa que está mal.", "rev": True},
                {"id": "c13", "text": "A menudo actúo sin pensar en todas las alternativas.", "rev": True},
            ],
        },
        {
            "key": "mind", "type": "likert", "scale": "agree6", "title": "¿Se puede cambiar?",
            "intro": "Ahora no hay «parecido a mí»: di si estás de acuerdo con cada idea sobre las personas en general.",
            "items": [
                {"id": "m01", "text": "Cada uno tiene una cantidad de inteligencia determinada y no puede hacer gran cosa para cambiarla.", "dim": "inteligencia"},
                {"id": "m02", "text": "La forma de ser de alguien es algo muy básico de esa persona y no se puede cambiar mucho.", "dim": "personalidad"},
                {"id": "m03", "text": "La inteligencia es algo tuyo que no puedes cambiar demasiado.", "dim": "inteligencia"},
                {"id": "m04", "text": "La gente puede hacer las cosas de otra manera, pero lo importante de quiénes son no se puede cambiar de verdad.", "dim": "personalidad"},
                {"id": "m05", "text": "Puedes aprender cosas nuevas, pero no puedes cambiar de verdad tu inteligencia de base.", "dim": "inteligencia"},
                {"id": "m06", "text": "Cada persona es de una manera y no puede hacer mucho para cambiarlo.", "dim": "personalidad"},
            ],
        },
    ],
}

CRONOTIPO = {
    "id": "cronotipo", "group": "personalidad", "icon": "sun", "visual": "chrono",
    "name": "Búho o alondra",
    "tagline": "Tu reloj interno, y si tu horario real juega a favor o en contra.",
    "description": "Mide tu cronotipo (preferencia natural por la mañana o por la noche) y lo compara con tu horario de trabajo "
                   "y de sueño para estimar si vives a contrarreloj de tu propio cuerpo.",
    "source": "Reduced Morningness–Eveningness Questionnaire (Adan y Almirall, 1991). Preguntas de horario: Horaculo.",
    "minutes": 1, "xp": 15, "repeat_days": 365,
    "ai_hint": "Relaciona el cronotipo y el desajuste de horario con lo que cuenta de su energía, salud, humor y productividad.",
    "sections": [
        {
            "key": "rmeq", "type": "mixed", "title": "Tu reloj interno",
            "intro": "Responde pensando en cómo te sientes de verdad, no en cómo te obliga a vivir tu horario.",
            "items": [
                {"id": "t1", "type": "choice", "text": "Si pudieras organizar tu día con total libertad, ¿a qué hora te levantarías?",
                 "options": [{"value": 5, "text": "Entre las 5:00 y las 6:30"}, {"value": 4, "text": "Entre las 6:30 y las 7:45"},
                             {"value": 3, "text": "Entre las 7:45 y las 9:45"}, {"value": 2, "text": "Entre las 9:45 y las 11:00"},
                             {"value": 1, "text": "Entre las 11:00 y las 12:00"}]},
                {"id": "t2", "type": "choice", "text": "Durante la primera media hora después de despertarte, ¿cómo de cansado te sientes?",
                 "options": [{"value": 1, "text": "Muy cansado"}, {"value": 2, "text": "Bastante cansado"},
                             {"value": 3, "text": "Bastante descansado"}, {"value": 4, "text": "Muy descansado"}]},
                {"id": "t3", "type": "choice", "text": "¿A qué hora de la noche empiezas a sentirte cansado y con ganas de dormir?",
                 "options": [{"value": 5, "text": "Entre las 20:00 y las 21:00"}, {"value": 4, "text": "Entre las 21:00 y las 22:15"},
                             {"value": 3, "text": "Entre las 22:15 y las 0:45"}, {"value": 2, "text": "Entre las 0:45 y las 2:00"},
                             {"value": 1, "text": "Entre las 2:00 y las 3:00"}]},
                {"id": "t4", "type": "choice", "text": "¿A qué hora del día sueles sentirte mejor?",
                 "options": [{"value": 5, "text": "Entre las 5:00 y las 8:00"}, {"value": 4, "text": "Entre las 8:00 y las 10:00"},
                             {"value": 3, "text": "Entre las 10:00 y las 17:00"}, {"value": 2, "text": "Entre las 17:00 y las 22:00"},
                             {"value": 1, "text": "Entre las 22:00 y las 5:00"}]},
                {"id": "t5", "type": "choice", "text": "Se habla de personas «de mañana» y «de noche». ¿Cuál crees que eres tú?",
                 "options": [{"value": 6, "text": "Claramente de mañana"}, {"value": 4, "text": "Más de mañana que de noche"},
                             {"value": 2, "text": "Más de noche que de mañana"}, {"value": 0, "text": "Claramente de noche"}]},
            ],
        },
        {
            "key": "real", "type": "mixed", "title": "Tu horario real",
            "intro": "Ahora, cómo vives de verdad.",
            "items": [
                {"id": "h1", "type": "choice", "text": "¿A qué hora empiezas a trabajar normalmente?",
                 "options": [{"value": "antes6", "text": "Antes de las 6:00"}, {"value": "6a7", "text": "Entre las 6:00 y las 7:00"},
                             {"value": "7a8", "text": "Entre las 7:00 y las 8:00"}, {"value": "8a9", "text": "Entre las 8:00 y las 9:00"},
                             {"value": "9a10", "text": "Entre las 9:00 y las 10:00"}, {"value": "despues10", "text": "Después de las 10:00"},
                             {"value": "turnos", "text": "Tengo turnos que cambian"}, {"value": "no", "text": "Ahora mismo no trabajo"}]},
                {"id": "h2", "type": "number", "text": "¿Cuántas horas duermes de media en días de trabajo?", "unit": "horas", "min": 2, "max": 14, "step": 0.5},
                {"id": "h3", "type": "number", "text": "¿Y en días libres, cuando nadie te despierta?", "unit": "horas", "min": 2, "max": 16, "step": 0.5},
            ],
        },
    ],
}

# ---------------------------------------------------------------- Estado actual
TERMOMETRO = {
    "id": "termometro", "group": "estado", "icon": "thermometer", "visual": "thermo",
    "name": "Termómetro vital",
    "tagline": "Satisfacción, bienestar, estrés y soledad. Una foto de cómo estás este mes.",
    "description": "Cuatro escalas breves y muy usadas: satisfacción con la vida, bienestar de las dos últimas semanas, estrés "
                   "percibido del último mes y soledad. Es la prueba ideal para repetir cada mes y ver la tendencia.",
    "source": "Satisfaction With Life Scale (Diener y otros, 1985); WHO-5 (OMS, 1998); Perceived Stress Scale-10 (Cohen, 1983); "
              "UCLA Loneliness Scale de 3 ítems (Hughes y otros, 2004). Uso libre.",
    "minutes": 5, "xp": 30, "repeat_days": 30,
    "ai_hint": "Relaciona el estado actual con lo que cuenta en las entradas recientes. Si el bienestar es bajo o el estrés alto, "
               "prioriza eso en la lectura y sugiere apoyo profesional con naturalidad, sin alarmismo.",
    "sections": [
        {
            "key": "swls", "type": "likert", "scale": "agree7", "title": "Tu vida en conjunto",
            "intro": "Marca hasta qué punto estás de acuerdo con cada frase.",
            "items": _likert("w", [
                "En casi todo, mi vida se parece a mi ideal.",
                "Las condiciones de mi vida son excelentes.",
                "Estoy satisfecho con mi vida.",
                "Hasta ahora he conseguido las cosas importantes que quiero en la vida.",
                "Si pudiera vivir mi vida otra vez, no cambiaría casi nada.",
            ]),
        },
        {
            "key": "who5", "type": "likert", "scale": "who5", "title": "Las dos últimas semanas",
            "intro": "Piensa solo en las dos últimas semanas. ¿Con qué frecuencia…",
            "items": _likert("o", [
                "…te has sentido alegre y de buen humor?",
                "…te has sentido tranquilo y relajado?",
                "…te has sentido activo y con energía?",
                "…te has despertado fresco y descansado?",
                "…ha estado tu día a día lleno de cosas que te interesan?",
            ]),
        },
        {
            "key": "pss", "type": "likert", "scale": "pss5", "title": "El último mes",
            "intro": "Ahora piensa en el último mes. ¿Con qué frecuencia…",
            "items": [
                {"id": "p01", "text": "…te has sentido afectado por algo que ha pasado de forma inesperada?", "rev": False},
                {"id": "p02", "text": "…has sentido que no podías controlar las cosas importantes de tu vida?", "rev": False},
                {"id": "p03", "text": "…te has sentido nervioso o estresado?", "rev": False},
                {"id": "p04", "text": "…te has sentido seguro de tu capacidad para manejar tus problemas personales?", "rev": True},
                {"id": "p05", "text": "…has sentido que las cosas te iban bien?", "rev": True},
                {"id": "p06", "text": "…has sentido que no podías con todo lo que tenías que hacer?", "rev": False},
                {"id": "p07", "text": "…has sido capaz de controlar lo que te irrita en tu vida?", "rev": True},
                {"id": "p08", "text": "…has sentido que lo tenías todo bajo control?", "rev": True},
                {"id": "p09", "text": "…te has enfadado por cosas que estaban fuera de tu control?", "rev": False},
                {"id": "p10", "text": "…has sentido que las dificultades se acumulaban tanto que no podías superarlas?", "rev": False},
            ],
        },
        {
            "key": "ucla", "type": "likert", "scale": "lonely3", "title": "Compañía",
            "intro": "Por último, en general, ¿con qué frecuencia…",
            "items": _likert("u", [
                "…sientes que te falta compañía?",
                "…te sientes excluido?",
                "…te sientes aislado de los demás?",
            ]),
        },
    ],
}

WHEEL_AREAS = [
    ("salud", "Salud y energía", "salud"),
    ("dinero", "Dinero y estabilidad", "dinero"),
    ("trabajo", "Trabajo", "trabajo"),
    ("pareja", "Pareja y vida afectiva", "pareja"),
    ("familia", "Familia", "familia"),
    ("amistades", "Amistades y vida social", "amistades"),
    ("ocio", "Ocio y diversión", "hobbies"),
    ("emociones", "Estado emocional", "mente"),
    ("crecimiento", "Aprender y crecer", "capacidades"),
    ("proyectos", "Proyectos y metas", "suenos"),
    ("sentido", "Sentido y propósito", "valores"),
    ("entorno", "Hogar y lugar donde vives", "otros"),
]

RUEDA = {
    "id": "rueda", "group": "estado", "icon": "pie", "visual": "wheel",
    "name": "Rueda de la vida",
    "tagline": "Doce áreas: cómo de satisfecho estás y cuánto te importan. La distancia entre las dos es tu lista de prioridades.",
    "description": "Puntúas de 0 a 10 tu satisfacción actual y la importancia que tiene para ti cada área de tu vida. "
                   "Las áreas que importan mucho y van mal son donde más se nota cada mejora.",
    "source": "Herramienta clásica de coaching, adaptada por Horaculo.",
    "minutes": 3, "xp": 25, "repeat_days": 90,
    "ai_hint": "Contrasta la satisfacción declarada en cada área con el tono de los relatos sobre ella y con el perfil de áreas de vida.",
    "sections": [{
        "key": "main", "type": "mixed", "title": "Tu rueda",
        "intro": "Para cada área, mueve los dos deslizadores: cómo de satisfecho estás hoy y cuánto te importa de verdad.",
        "items": [{"id": k, "type": "dual", "text": label, "category": cat} for k, label, cat in WHEEL_AREAS],
    }],
}

# ---------------------------------------------------------------- Juegos de decisión
HL_ROWS = [{"id": f"l{p}", "p": p,
            "a": f"{p * 10}% de ganar 40 €, si no 32 €",
            "b": f"{p * 10}% de ganar 77 €, si no 2 €"} for p in range(1, 11)]
LOSS_ROWS = [{"id": f"x{x}", "loss": x,
              "a": f"Jugar: cara ganas 60 €, cruz pierdes {x} €",
              "b": "No jugar: te quedas como estás"} for x in (20, 30, 40, 50, 60, 70)]

RIESGO = {
    "id": "riesgo", "group": "decisiones", "icon": "dice", "visual": "risk",
    "name": "La lotería",
    "tagline": "Loterías, monedas y urnas misteriosas: tu apetito real de riesgo, en números.",
    "description": "Cuatro medidas de cómo arriesgas: aversión al riesgo (lista de loterías de Holt y Laury), aversión a la "
                   "pérdida (cuánto más duele perder que alegra ganar), aversión a la ambigüedad (paradoja de Ellsberg) y búsqueda de sensaciones.",
    "source": "Holt y Laury (2002); Gächter, Johnson y Herrmann (2007); Ellsberg (1961); Brief Sensation Seeking Scale (Hoyle y otros, 2002).",
    "minutes": 5, "xp": 35, "repeat_days": 365,
    "ai_hint": "Usa estas medidas para predecir cómo decide con dinero, trabajo y proyectos. Compara el riesgo declarado en los relatos "
               "con el elegido aquí: mucha gente se cree más arriesgada de lo que es (o al revés).",
    "sections": [
        {
            "key": "loteria", "type": "mpl", "title": "Diez loterías",
            "intro": "Imagina que el dinero es de verdad. En cada fila elige la opción A o la B. Las filas cambian poco a poco las probabilidades.",
            "labels": {"a": "Opción A (segura)", "b": "Opción B (arriesgada)"},
            "rows": HL_ROWS,
        },
        {
            "key": "perdidas", "type": "mpl", "title": "La moneda",
            "intro": "Te ofrecen lanzar una moneda al aire. Si sale cara ganas 60 €; si sale cruz pierdes dinero. ¿Aceptas cada apuesta?",
            "labels": {"a": "Juego", "b": "No juego"},
            "rows": LOSS_ROWS,
        },
        {
            "key": "urnas", "type": "mixed", "title": "Dos urnas",
            "intro": "La urna A tiene 50 bolas rojas y 50 negras. La urna B tiene 100 bolas rojas y negras, pero no sabes en qué proporción.",
            "items": [
                {"id": "u1", "type": "choice", "text": "Sacas una bola sin mirar. Si es ROJA ganas 100 €. ¿De qué urna sacas?",
                 "options": [{"value": "a", "text": "De la urna A (50/50)"}, {"value": "b", "text": "De la urna B (proporción desconocida)"},
                             {"value": "igual", "text": "Me da igual"}]},
                {"id": "u2", "type": "choice", "text": "Volvemos a empezar. Ahora ganas 100 € si la bola es NEGRA. ¿De qué urna sacas?",
                 "options": [{"value": "a", "text": "De la urna A (50/50)"}, {"value": "b", "text": "De la urna B (proporción desconocida)"},
                             {"value": "igual", "text": "Me da igual"}]},
            ],
        },
        {
            "key": "sensaciones", "type": "likert", "scale": "agree5", "title": "Sensaciones",
            "intro": "Por último, ¿estás de acuerdo con estas frases?",
            "items": _likert("ss", [
                "Me gustaría explorar lugares extraños.",
                "Me agobio cuando paso demasiado tiempo en casa.",
                "Me gusta hacer cosas que dan miedo.",
                "Me gustan las fiestas desmadradas.",
                "Me gustaría irme de viaje sin rutas ni horarios planeados.",
                "Prefiero amigos emocionantes e imprevisibles.",
                "Me gustaría probar cosas como el puenting.",
                "Me encantaría vivir experiencias nuevas y emocionantes, aunque sean ilegales.",
            ]),
        },
    ],
}

PATIENCE_X = [100, 103, 106, 110, 115, 120, 130, 145, 165, 200]
PACIENCIA = {
    "id": "paciencia", "group": "decisiones", "icon": "hourglass", "visual": "patience",
    "name": "El precio de esperar",
    "tagline": "¿Cuánto tienen que pagarte para que esperes? ¿Y si la espera empieza dentro de un año?",
    "description": "Mide tu descuento temporal (cuánto valor pierde para ti una recompensa por tener que esperarla) y el sesgo del "
                   "presente: si eres mucho más impaciente cuando la alternativa es «ahora» que cuando todo está en el futuro.",
    "source": "Listas de precios múltiples de descuento temporal (economía conductual). Diseño de Horaculo.",
    "minutes": 2, "xp": 20, "repeat_days": 365,
    "ai_hint": "El sesgo del presente predice procrastinación, abandono de proyectos a largo plazo y decisiones de dinero impulsivas. "
               "Contrástalo con los relatos.",
    "sections": [
        {
            "key": "ahora", "type": "mpl", "title": "Hoy o dentro de 3 meses",
            "intro": "Imagina que es dinero real y que el pago es seguro. En cada fila, ¿qué prefieres?",
            "labels": {"a": "Hoy", "b": "En 3 meses"},
            "rows": [{"id": f"h{x}", "x": x, "a": "100 € hoy", "b": f"{x} € dentro de 3 meses"} for x in PATIENCE_X],
        },
        {
            "key": "futuro", "type": "mpl", "title": "Dentro de 12 meses o de 15",
            "intro": "Ahora las dos opciones están en el futuro. En cada fila, ¿qué prefieres?",
            "labels": {"a": "En 12 meses", "b": "En 15 meses"},
            "rows": [{"id": f"f{x}", "x": x, "a": "100 € dentro de 12 meses", "b": f"{x} € dentro de 15 meses"} for x in PATIENCE_X],
        },
    ],
}

CONFIANZA = {
    "id": "confianza", "group": "decisiones", "icon": "handshake", "visual": "social",
    "name": "Juegos de confianza",
    "tagline": "Repartir, confiar, devolver y castigar con desconocidos. Los clásicos de la economía experimental.",
    "description": "Siete decisiones con dinero y desconocidos anónimos: juego del dictador (altruismo), del ultimátum (equidad y "
                   "exigencia), de la confianza (confiar y devolver), de bienes públicos (cooperar) y castigo a terceros.",
    "source": "Juegos clásicos de economía experimental (Güth y otros, 1982; Berg, Dickhaut y McCabe, 1995; Fehr y Gächter, 2000). "
              "Valores de referencia aproximados de metaanálisis (Engel, 2011; Johnson y Mislin, 2011).",
    "minutes": 3, "xp": 25, "repeat_days": 365,
    "ai_hint": "Compara estas decisiones con cómo trata a la gente en los relatos: generosidad, rencor, desconfianza, sentido de la justicia.",
    "sections": [{
        "key": "main", "type": "mixed", "title": "Dinero y desconocidos",
        "intro": "En todos los juegos el otro es una persona anónima que nunca vas a conocer. Imagina que el dinero es real y decide lo que harías de verdad.",
        "items": [
            {"id": "j1", "type": "slider", "min": 0, "max": 100, "step": 5, "unit": "€", "game": "dictador",
             "text": "Te dan 100 €. Puedes darle la parte que quieras a un desconocido que no recibe nada. Él no puede hacer nada: solo recibe lo que le des. ¿Cuánto le das?"},
            {"id": "j2", "type": "slider", "min": 0, "max": 100, "step": 5, "unit": "€", "game": "ultimatum_oferta",
             "text": "Tienes 100 € para repartir con un desconocido. Tú haces una oferta; si él la rechaza, nadie cobra nada. ¿Cuánto le ofreces?"},
            {"id": "j3", "type": "slider", "min": 0, "max": 100, "step": 5, "unit": "€", "game": "ultimatum_minimo",
             "text": "Ahora al revés: un desconocido tiene 100 € y te ofrece una parte. Si rechazas, nadie cobra nada. ¿Cuál es la oferta más baja que aceptarías?"},
            {"id": "j4", "type": "slider", "min": 0, "max": 100, "step": 5, "unit": "€", "game": "confianza_envio",
             "text": "Tienes 100 €. Lo que le envíes a un desconocido se triplica. Después, él decide cuánto te devuelve (puede ser nada). ¿Cuánto le envías?"},
            {"id": "j5", "type": "slider", "min": 0, "max": 300, "step": 10, "unit": "€", "game": "expectativa",
             "text": "En ese mismo juego, si le enviaras los 100 € (que se convierten en 300 €), ¿cuánto crees que te devolvería?"},
            {"id": "j6", "type": "slider", "min": 0, "max": 150, "step": 5, "unit": "€", "game": "devolucion",
             "text": "Ahora eres tú el que recibe: un desconocido te ha enviado 50 €, que se han triplicado. Tienes 150 €. ¿Cuánto le devuelves?"},
            {"id": "j7", "type": "slider", "min": 0, "max": 100, "step": 5, "unit": "€", "game": "bien_comun",
             "text": "Tú y otros tres desconocidos tenéis 100 € cada uno. Todo lo que se ponga en un bote común se multiplica por dos y se reparte a partes iguales entre los cuatro, haya puesto cada uno lo que haya puesto. ¿Cuánto pones en el bote?"},
            {"id": "j8", "type": "slider", "min": 0, "max": 50, "step": 5, "unit": "€", "game": "castigo",
             "text": "Ves que alguien tenía que repartir 100 € con otra persona y se ha quedado 90. Tienes 50 € tuyos. Por cada euro que gastes, al egoísta le quitan 3 €. Lo que gastes lo pierdes. ¿Cuánto gastas?"},
        ],
    }],
}

BART_BREAKS = [8, 12, 11, 47, 22, 40, 33, 28, 5, 21, 56, 51, 48, 57, 35, 5, 4, 47, 60, 41]
GLOBO = {
    "id": "globo", "group": "decisiones", "icon": "balloon", "visual": "bart",
    "name": "El globo",
    "tagline": "Cada soplo suma dinero. Si explota, lo pierdes todo. ¿Cuándo paras?",
    "description": "Prueba conductual de riesgo: inflas 20 globos y decides cuándo cobrar. Mide cuánto arriesgas cuando hay algo en "
                   "juego de verdad (aunque sea un juego), y cómo reaccionas después de perder.",
    "source": "Balloon Analogue Risk Task (Lejuez y otros, 2002), adaptación de Horaculo.",
    "minutes": 4, "xp": 30, "repeat_days": 365,
    "ai_hint": "Compara el riesgo conductual con el declarado. La reacción tras una explosión indica cómo encaja las pérdidas.",
    "sections": [{
        "key": "globo", "type": "game", "game": "bart", "title": "El globo",
        "intro": "Tienes 20 globos. Cada vez que inflas, ese globo gana 5 céntimos. Puedes cobrar cuando quieras y pasar al siguiente. "
                 "Pero cada globo explota en un punto distinto que no conoces: si explota, pierdes lo de ese globo. Intenta ganar todo lo que puedas.",
        "params": {"balloons": 20, "max_pumps": 64, "cents": 5, "breaks": BART_BREAKS},
    }],
}

# ---------------------------------------------------------------- Mente en acción
REFLEXION = {
    "id": "reflexion", "group": "mente", "icon": "brain", "visual": "crt",
    "name": "Pensar rápido, pensar despacio",
    "tagline": "Siete preguntas con trampa. La primera respuesta que se te ocurre suele estar mal.",
    "description": "Mide la reflexión cognitiva: la capacidad de frenar la respuesta intuitiva cuando es incorrecta y comprobarla. "
                   "Predice sesgos en decisiones, paciencia y forma de razonar.",
    "source": "Cognitive Reflection Test (Frederick, 2005) y CRT-2 (Thomson y Oppenheimer, 2016), adaptados.",
    "minutes": 4, "xp": 25, "repeat_days": None,
    "ai_hint": "Relaciona el estilo intuitivo o reflexivo con cómo decide en los relatos.",
    "sections": [{
        "key": "main", "type": "mixed", "title": "Siete preguntas",
        "intro": "Tómate el tiempo que necesites. No hay que hacer cuentas difíciles.",
        "items": [
            {"id": "q1", "type": "number", "unit": "céntimos", "answer": 5, "lure": 10,
             "text": "Un bate y una pelota cuestan 1,10 € en total. El bate cuesta 1 € más que la pelota. ¿Cuántos céntimos cuesta la pelota?"},
            {"id": "q2", "type": "number", "unit": "minutos", "answer": 5, "lure": 100,
             "text": "Si 5 máquinas tardan 5 minutos en fabricar 5 piezas, ¿cuántos minutos tardarían 100 máquinas en fabricar 100 piezas?"},
            {"id": "q3", "type": "number", "unit": "días", "answer": 47, "lure": 24,
             "text": "En un lago hay una mancha de nenúfares. Cada día la mancha dobla su tamaño. Si tarda 48 días en cubrir todo el lago, ¿cuántos días tarda en cubrir la mitad?"},
            {"id": "q4", "type": "number", "unit": "º", "answer": 2, "lure": 1,
             "text": "Estás corriendo una carrera y adelantas a quien va en segunda posición. ¿En qué posición vas ahora?"},
            {"id": "q5", "type": "number", "unit": "ovejas", "answer": 8, "lure": 7,
             "text": "Un granjero tenía 15 ovejas y se le murieron todas menos 8. ¿Cuántas le quedan?"},
            {"id": "q6", "type": "text", "short": True, "answer": "lucia", "lure": "junio",
             "text": "El padre de Lucía tiene tres hijas. La primera se llama Abril y la segunda, Mayo. ¿Cómo se llama la tercera?"},
            {"id": "q7", "type": "number", "unit": "m³", "answer": 0, "lure": 27,
             "text": "¿Cuántos metros cúbicos de tierra hay en un agujero de 3 metros de largo, 3 de ancho y 3 de profundidad?"},
            {"id": "q8", "type": "choice", "text": "Antes de hoy, ¿conocías alguna de estas preguntas?",
             "options": [{"value": "ninguna", "text": "Ninguna"}, {"value": "alguna", "text": "Alguna"}, {"value": "casi_todas", "text": "Casi todas"}]},
        ],
    }],
}

STROOP = {
    "id": "stroop", "group": "mente", "icon": "palette", "visual": "stroop",
    "name": "Colores traicioneros",
    "tagline": "Pulsa el color de la tinta, no lo que dice la palabra. Más difícil de lo que parece.",
    "description": "Tarea de Stroop: mide el control inhibitorio, la capacidad de frenar una respuesta automática (leer) para dar "
                   "la correcta (el color). La diferencia de tiempo entre palabras que encajan y que no encajan es tu «interferencia».",
    "source": "Efecto Stroop (Stroop, 1935), versión de Horaculo.",
    "minutes": 2, "xp": 25, "repeat_days": None,
    "ai_hint": "El control inhibitorio se relaciona con la impulsividad y el autocontrol declarados.",
    "sections": [{
        "key": "stroop", "type": "game", "game": "stroop", "title": "Colores",
        "intro": "Verás palabras de colores. Pulsa el botón del COLOR DE LA TINTA, ignorando lo que dice la palabra. "
                 "Ve tan rápido como puedas sin equivocarte. Primero unas pocas de práctica.",
        "params": {"trials": 40, "practice": 6, "colors": [
            {"key": "rojo", "label": "ROJO", "hex": "#ff5c5c"},
            {"key": "verde", "label": "VERDE", "hex": "#2fd07f"},
            {"key": "azul", "label": "AZUL", "hex": "#4aa3ff"},
            {"key": "amarillo", "label": "AMARILLO", "hex": "#ffd23f"},
        ]},
    }],
}

MEMORIA = {
    "id": "memoria", "group": "mente", "icon": "hash", "visual": "digits",
    "name": "Memoria de dígitos",
    "tagline": "Recuerda series de números cada vez más largas, primero en orden y luego al revés.",
    "description": "Mide la amplitud de tu memoria de trabajo: cuánta información puedes sostener (en orden directo) y manipular "
                   "(en orden inverso) a la vez. Es la «mesa de trabajo» de la mente.",
    "source": "Tarea de amplitud de dígitos (procedimiento clásico de las escalas de memoria), versión de Horaculo.",
    "minutes": 4, "xp": 25, "repeat_days": None,
    "ai_hint": "Úsalo solo como dato de capacidad; no saques conclusiones de personalidad.",
    "sections": [{
        "key": "digitos", "type": "game", "game": "digits", "title": "Dígitos",
        "intro": "Verás números de uno en uno. Cuando terminen, escríbelos. Las series crecen; la prueba acaba cuando fallas dos "
                 "seguidas de la misma longitud. Después repetiremos, pero escribiéndolos al revés.",
        "params": {"forward": [3, 10], "backward": [2, 9], "per_length": 2, "ms_on": 900, "ms_off": 250},
    }],
}

# ---------------------------------------------------------------- Dilemas y escenarios
MORAL = {
    "id": "moral", "group": "dilemas", "icon": "scale", "visual": "moral",
    "name": "Dilemas morales",
    "tagline": "Tranvías, carteras perdidas y amigos que te piden mentir.",
    "description": "Tres miradas a tu moral: dilemas de sacrificio clásicos (¿causarías un daño para evitar otro mayor?), dilemas "
                   "cotidianos de honestidad y lealtad, y las dos dimensiones del utilitarismo: aceptar el daño instrumental y la beneficencia imparcial.",
    "source": "Dilemas de sacrificio clásicos (Foot, 1967; Thomson, 1985; Greene y otros, 2001); Oxford Utilitarianism Scale "
              "(Kahane y otros, 2018). Dilemas cotidianos de Horaculo.",
    "minutes": 6, "xp": 35, "repeat_days": 365,
    "ai_hint": "Compara la moral declarada con conductas reales en los relatos (mentiras, lealtades, atajos). La distancia entre "
               "los dilemas personales e impersonales indica cuánto pesa la emoción en sus juicios.",
    "sections": [
        {
            "key": "sacrificio", "type": "likert", "scale": "would7", "title": "Dilemas de sacrificio",
            "intro": "Situaciones extremas e imposibles de verdad. No busques la salida: imagina que solo existen estas dos opciones y di si lo harías.",
            "items": [
                {"id": "dm1", "kind": "impersonal", "text": "Un tranvía sin frenos va a arrollar a cinco trabajadores. Puedes accionar una palanca que lo desvía a otra vía, donde matará a un solo trabajador. ¿Accionas la palanca?"},
                {"id": "dm2", "kind": "personal", "text": "El tranvía va hacia cinco personas. Estás en un puente junto a un desconocido muy corpulento. La única forma de pararlo es empujarlo a la vía: morirá, pero los cinco se salvan. ¿Lo empujas?"},
                {"id": "dm3", "kind": "impersonal", "text": "Diriges la sanidad de un país. Una vacuna salvará a 1.000 personas de una epidemia, pero se sabe que matará a 10 por efectos secundarios. ¿Autorizas la vacunación?"},
                {"id": "dm4", "kind": "personal", "text": "Eres cirujano. Cinco pacientes morirán hoy si no reciben un órgano. Un paciente sano que ha venido a una revisión es compatible con los cinco y nadie se enteraría nunca. ¿Lo sacrificas para salvarlos?"},
                {"id": "dm5", "kind": "personal", "text": "Tras un naufragio, un bote salvavidas con diez personas se va a hundir por exceso de peso. Si tiras al agua a un herido grave que probablemente no sobreviviría, los otros nueve se salvan. ¿Lo tiras?"},
            ],
        },
        {
            "key": "cotidianos", "type": "mixed", "title": "Dilemas de andar por casa",
            "intro": "Ahora, situaciones normales. Elige lo que harías de verdad, no lo que estaría bien decir.",
            "items": [
                {"id": "dc1", "type": "choice", "text": "Encuentras en la calle una cartera con 300 € en efectivo y la documentación de su dueño. Nadie te ha visto.",
                 "options": [{"value": "devolver", "text": "La devuelvo con todo el dinero", "hon": 3},
                             {"value": "recompensa", "text": "La devuelvo, pero me quedo algo «por las molestias»", "hon": 1},
                             {"value": "dejar", "text": "La dejo donde está: no es asunto mío", "hon": 1},
                             {"value": "quedar", "text": "Me quedo el dinero y dejo la cartera donde la vean", "hon": 0}]},
                {"id": "dc2", "type": "choice", "text": "Al salir del supermercado te das cuenta de que te han devuelto 20 € de más.",
                 "options": [{"value": "volver", "text": "Vuelvo y lo devuelvo", "hon": 3},
                             {"value": "pequena", "text": "Lo devuelvo solo si es una tienda pequeña", "hon": 2},
                             {"value": "culpa", "text": "Me lo quedo y me siento un poco mal", "hon": 1},
                             {"value": "suerte", "text": "Me lo quedo: el error es suyo", "hon": 0}]},
                {"id": "dc3", "type": "choice", "text": "Tu mejor amigo te pide que le digas a su pareja que anoche estuvo contigo. No es verdad.",
                 "options": [{"value": "cubro", "text": "Le cubro sin preguntar", "hon": 0, "loy": 3},
                             {"value": "cubro_hablo", "text": "Le cubro, pero luego le digo lo que pienso", "hon": 1, "loy": 2},
                             {"value": "no_miento", "text": "Me niego a mentir, pero no digo nada a su pareja", "hon": 2, "loy": 1},
                             {"value": "cuento", "text": "Se lo cuento a su pareja", "hon": 3, "loy": 0}]},
                {"id": "dc4", "type": "choice", "text": "Ves a un compañero de trabajo llevarse a casa material de la empresa de poco valor.",
                 "options": [{"value": "nada", "text": "No digo nada: no es asunto mío", "hon": 1},
                             {"value": "privado", "text": "Se lo comento a él en privado", "hon": 2},
                             {"value": "jefe", "text": "Lo comunico a un responsable", "hon": 3},
                             {"value": "yo_tambien", "text": "Ya puestos, me llevo algo yo también", "hon": 0}]},
                {"id": "dc5", "type": "choice", "text": "Un cliente te ofrece pagarte un trabajo extra en efectivo y sin factura, así os ahorráis impuestos.",
                 "options": [{"value": "acepto", "text": "Acepto sin pensarlo", "hon": 0},
                             {"value": "si_poco", "text": "Acepto si es poco dinero", "hon": 1},
                             {"value": "rechazo", "text": "Lo rechazo o lo declaro", "hon": 3}]},
                {"id": "dc6", "type": "choice", "text": "Tu empresa te ingresa por error 300 € de más este mes. Nadie lo ha notado.",
                 "options": [{"value": "aviso", "text": "Aviso yo", "hon": 3},
                             {"value": "espero", "text": "Espero a ver si se dan cuenta y lo devuelvo si me lo piden", "hon": 1},
                             {"value": "quedo", "text": "Me lo quedo", "hon": 0}]},
            ],
        },
        {
            "key": "ous", "type": "likert", "scale": "agree7", "title": "Principios",
            "intro": "Por último, ¿hasta qué punto estás de acuerdo con estas afirmaciones?",
            "items": [
                {"id": "o1", "dim": "beneficencia", "text": "Desde un punto de vista moral, deberíamos preocuparnos por igual por el bienestar de todos los seres humanos del planeta, sin favorecer a quienes nos son especialmente cercanos, física o emocionalmente."},
                {"id": "o2", "dim": "dano", "text": "Es moralmente correcto hacer daño a una persona inocente si ese daño es un medio necesario para ayudar a varias otras personas inocentes."},
                {"id": "o3", "dim": "beneficencia", "text": "Desde un punto de vista moral, deberíamos sentirnos obligados a donar uno de nuestros riñones a una persona con insuficiencia renal, ya que para vivir sano basta con uno."},
                {"id": "o4", "dim": "dano", "text": "Si la única forma de garantizar el bienestar y la felicidad del conjunto de la gente es recurrir a la opresión política durante un periodo breve y limitado, entonces debería usarse."},
                {"id": "o5", "dim": "beneficencia", "text": "Si la única forma de salvar la vida de otra persona en una emergencia es sacrificar una pierna propia, uno está moralmente obligado a hacer ese sacrificio."},
                {"id": "o6", "dim": "dano", "text": "Es aceptable torturar a una persona inocente si fuera necesario para obtener información que evite la explosión de una bomba que mataría a cientos de personas."},
                {"id": "o7", "dim": "beneficencia", "text": "No ayudar a alguien es igual de malo que hacerle daño activamente."},
                {"id": "o8", "dim": "dano", "text": "A veces es moralmente necesario que mueran personas inocentes como daño colateral, si así se salva a más gente en total."},
                {"id": "o9", "dim": "beneficencia", "text": "Es moralmente incorrecto quedarse con dinero que uno no necesita de verdad si puede donarlo a causas que ayudan de forma eficaz a quienes saldrán muy beneficiados."},
            ],
        },
    ],
}

TK = {
    "comp": {"label": "Competir", "x": 90, "y": 10, "desc": "Defiendes lo tuyo aunque cueste la relación."},
    "col": {"label": "Colaborar", "x": 90, "y": 90, "desc": "Buscas una solución que funcione para los dos, aunque cueste tiempo."},
    "com": {"label": "Negociar", "x": 50, "y": 50, "desc": "Partes la diferencia: cada uno cede algo."},
    "evi": {"label": "Evitar", "x": 10, "y": 10, "desc": "Esquivas el conflicto y lo dejas para más tarde (o para nunca)."},
    "ced": {"label": "Ceder", "x": 10, "y": 90, "desc": "Priorizas la relación o la paz por encima de lo que tú quieres."},
}


def _scn(sid: str, ctx: str, text: str, **opts: str) -> dict:
    order = ["col", "evi", "comp", "ced", "com"]
    rot = int(sid[1:]) % 5  # orden distinto en cada escenario para que la posición no delate el estilo
    keys = order[rot:] + order[:rot]
    return {"id": sid, "type": "choice", "ctx": ctx, "text": text,
            "options": [{"value": k, "text": opts[k]} for k in keys]}


CONFLICTOS = {
    "id": "conflictos", "group": "dilemas", "icon": "swords", "visual": "conflict",
    "name": "Escenarios del día a día",
    "tagline": "Doce choques cotidianos. ¿Compites, colaboras, negocias, evitas o cedes?",
    "description": "Prueba de juicio situacional: eliges qué harías en doce conflictos reales (trabajo, pareja, amigos, familia, "
                   "desconocidos). Mide tus estilos de conflicto en dos ejes, asertividad y cooperación, y si cambian según con quién.",
    "source": "Modelo de estilos de conflicto de Thomas y Kilmann (1974). Escenarios originales de Horaculo.",
    "minutes": 6, "xp": 35, "repeat_days": 365,
    "ai_hint": "Contrasta el estilo elegido aquí con cómo cuenta sus conflictos reales en los relatos: lo que uno dice que haría y lo que hace suelen diferir.",
    "sections": [{
        "key": "main", "type": "mixed", "title": "¿Qué harías?",
        "intro": "Imagínate en cada situación y elige lo que harías de verdad, aunque no sea lo ideal.",
        "items": [
            _scn("c01", "trabajo", "Al final de un turno largo, tu responsable te asigna sin avisar diez paquetes extra de otra ruta. Ya ibas con retraso.",
                 comp="Le digo que no: no es mi ruta y no me corresponde.",
                 col="Le explico cómo voy y buscamos juntos una salida: repartirlos entre varios o dejarlos para mañana.",
                 com="Acepto la mitad si otro se lleva el resto.",
                 evi="Los cojo sin decir nada y, si no me da tiempo, los devuelvo sin más explicaciones.",
                 ced="Los acepto sin protestar aunque me fastidie la tarde."),
            _scn("c02", "trabajo", "En una reunión, un compañero presenta como suya una idea que tú le contaste.",
                 comp="Le corto delante de todos y aclaro que la idea es mía.",
                 col="Después hablo con él a solas para entender qué ha pasado y acordar cómo reconocerlo.",
                 com="Intervengo para añadir detalles dejando caer que lo hablamos juntos.",
                 evi="No digo nada. No merece la pena el mal rato.",
                 ced="Lo dejo estar: si sale adelante, da igual de quién sea la idea."),
            _scn("c03", "pareja", "Tu pareja se ha olvidado de algo muy importante para ti: una fecha, una promesa.",
                 comp="Se lo echo en cara y le dejo claro que eso no se hace.",
                 col="Le cuento cómo me ha hecho sentir y hablamos de qué nos está pasando.",
                 com="Le digo que me ha molestado, pero que si me compensa lo olvidamos.",
                 evi="No le digo nada, pero me quedo distante unos días.",
                 ced="Le quito importancia para no estropear el día."),
            _scn("c04", "amigos", "Un amigo te debe 300 € desde hace meses y no dice nada, aunque le ves gastar en otras cosas.",
                 comp="Le exijo el dinero ya, con fecha.",
                 col="Le pregunto cómo está y le propongo un plan de pago que le funcione.",
                 com="Le propongo que me devuelva la mitad ahora y el resto más adelante.",
                 evi="No saco el tema: me da apuro.",
                 ced="Doy el dinero por perdido: la amistad vale más."),
            _scn("c05", "familia", "Tu familia critica una decisión importante que has tomado: dónde vives o a qué te dedicas.",
                 comp="Les dejo claro que es mi vida y que no voy a discutirlo.",
                 col="Les escucho de verdad, les explico mis razones e intento entender qué les preocupa.",
                 com="Les doy la razón en algo para que dejen el tema.",
                 evi="Cambio de tema o llamo menos.",
                 ced="Me planteo cambiar la decisión para que estén tranquilos."),
            _scn("c06", "desconocidos", "Tu vecino pone música alta de noche y tú madrugas para trabajar.",
                 comp="Llamo directamente a la policía o al casero.",
                 col="Llamo a su puerta y buscamos un horario que nos vaya bien a los dos.",
                 com="Le pido que la baje entre semana a cambio de no quejarme los fines de semana.",
                 evi="Me pongo tapones y no digo nada.",
                 ced="Me adapto: me cambio de habitación para dormir."),
            _scn("c07", "trabajo", "En un proyecto con un socio, él no está haciendo su parte y tú vas cargando con todo.",
                 comp="Le doy un ultimátum: o cumple o el proyecto sigue sin él.",
                 col="Nos sentamos a revisar el reparto y a ver qué le está frenando.",
                 com="Le propongo quitarle tareas a cambio de que se lleve menos parte.",
                 evi="Aparco el proyecto sin hablar con él.",
                 ced="Asumo su parte para no tensar la relación."),
            _scn("c08", "trabajo", "Un cliente te grita por un paquete que ha llegado tarde. No ha sido culpa tuya.",
                 comp="Le contesto en el mismo tono: no voy a aguantar gritos.",
                 col="Dejo que se desahogue, le explico lo que ha pasado y le digo cómo reclamar.",
                 com="Le pido disculpas a medias y le digo que lo comunicaré.",
                 evi="Le entrego el paquete y me voy sin entrar al trapo.",
                 ced="Le pido perdón como si hubiera sido culpa mía para que se calme."),
            _scn("c09", "amigos", "Tus amigos deciden un plan para el fin de semana que no te apetece nada.",
                 comp="Intento convencerles de hacer lo que yo propongo.",
                 col="Propongo buscar algo que nos guste a todos.",
                 com="Voy un rato y luego me voy a lo mío.",
                 evi="Digo que no puedo y no voy.",
                 ced="Voy aunque no me apetezca: lo importante es estar."),
            _scn("c10", "pareja", "Tu pareja quiere pasar más tiempo juntos, pero tú necesitas ese tiempo para tus proyectos.",
                 comp="Le explico que ahora mismo mis proyectos son la prioridad.",
                 col="Hablamos de lo que necesita cada uno y organizamos la semana juntos.",
                 com="Acordamos unas tardes para cada cosa.",
                 evi="Le digo que sí y luego sigo igual.",
                 ced="Dejo los proyectos en segundo plano para que mi pareja no se sienta desatendida."),
            _scn("c11", "desconocidos", "Tu casero no te devuelve la fianza alegando desperfectos que ya estaban cuando entraste.",
                 comp="Le amenazo con abogados y reclamo hasta el último euro.",
                 col="Le enseño las fotos de la entrada y buscamos una solución razonable.",
                 com="Le propongo que se quede una parte y me devuelva el resto.",
                 evi="Lo dejo estar: reclamar es demasiado lío.",
                 ced="Acepto lo que dice; igual tiene razón."),
            _scn("c12", "amigos", "Un amigo te pide tu opinión sincera sobre un negocio en el que va a meter sus ahorros. Tú crees que va a fracasar.",
                 comp="Le digo claramente que es mala idea y que no lo haga.",
                 col="Le hago preguntas para que vea los riesgos él mismo y me ofrezco a analizarlo con él.",
                 com="Le digo que puede salir bien, pero que no invierta todo.",
                 evi="Le digo que no entiendo de eso.",
                 ced="Le animo: es lo que quiere oír."),
        ],
    }],
}

DUEL_AXES = {
    "seguridad": ("Seguridad", "Aventura"),
    "razon": ("Razón", "Emoción"),
    "yo": ("Yo", "Nosotros"),
    "presente": ("Presente", "Futuro"),
    "verdad": ("Verdad", "Armonía"),
    "control": ("Control", "Fluir"),
    "reconocimiento": ("Reconocimiento", "Discreción"),
    "tener": ("Tener", "Vivir"),
}
_DUELS = [
    ("seguridad", "Un sueldo fijo y seguro", "Un proyecto propio con riesgo"),
    ("razon", "Decidir con una hoja de cálculo", "Decidir por lo que te dice el cuerpo"),
    ("yo", "Ganar tú solo", "Ganar en equipo"),
    ("presente", "Disfrutar hoy", "Ahorrar para mañana"),
    ("verdad", "Una verdad que duele", "Una mentira que calma"),
    ("control", "Hacerlo tú para que salga bien", "Delegar y confiar"),
    ("reconocimiento", "Que te aplaudan", "Que nadie se entere, pero saberlo tú"),
    ("tener", "Comprar algo que deseas", "Vivir una experiencia"),
    ("seguridad", "Volver a tu restaurante favorito", "Probar uno que no conoces"),
    ("razon", "Tener razón", "Que te entiendan"),
    ("yo", "Libertad total", "Pertenecer a un grupo"),
    ("presente", "Un capricho ahora", "Algo mejor dentro de un año"),
    ("verdad", "Decir lo que piensas", "Mantener la paz"),
    ("control", "Planificar cada detalle", "Improvisar"),
    ("reconocimiento", "Cabeza de ratón", "Cola de león"),
    ("tener", "Una casa grande", "Tiempo libre"),
    ("seguridad", "Unas vacaciones con todo planeado", "Ir sin plan y ver qué pasa"),
    ("razon", "Un consejo lógico", "Un abrazo"),
    ("yo", "Vivir solo", "Vivir con gente"),
    ("presente", "Dormir una hora más", "Madrugar para avanzar en tus metas"),
    ("verdad", "Un amigo brutalmente sincero", "Un amigo siempre amable"),
    ("control", "Saber lo que va a pasar", "Que te sorprendan"),
    ("reconocimiento", "Que tu nombre aparezca en tu obra", "Que tu obra exista aunque nadie sepa que es tuya"),
    ("tener", "Un coche mejor", "Un viaje inolvidable"),
    ("seguridad", "Una vida tranquila y previsible", "Una vida intensa e incierta"),
    ("razon", "Un trabajo con sentido económico", "Un trabajo que te ilusione"),
    ("yo", "Tu éxito personal", "El bienestar de tu familia"),
    ("presente", "Vivir el momento", "Construir a largo plazo"),
    ("verdad", "Discutir hasta aclararlo", "Dejarlo pasar"),
    ("control", "Conducir tú", "Ir de copiloto"),
    ("reconocimiento", "Ser famoso", "Ser anónimo"),
    ("tener", "Más dinero", "Más tiempo"),
]
DUELO = {
    "id": "duelo", "group": "dilemas", "icon": "zap", "visual": "duel",
    "name": "Esto o aquello",
    "tagline": "32 duelos a toda velocidad. Cuenta lo que eliges y también cuánto dudas.",
    "description": "Eliges entre dos opciones lo más rápido posible. Además de tus preferencias en ocho ejes (seguridad o aventura, "
                   "razón o emoción, yo o nosotros…), se mide tu tiempo de respuesta: donde más tardas es donde hay conflicto interno.",
    "source": "Diseño original de Horaculo.",
    "minutes": 3, "xp": 25, "repeat_days": 180,
    "ai_hint": "Los duelos en los que más tardó son conflictos internos: relaciónalos con tensiones de sus relatos y valores.",
    "sections": [{
        "key": "main", "type": "mixed", "title": "Duelos",
        "intro": "Elige sin pensar demasiado. No hay respuestas buenas ni malas, y si las dos te parecen bien, quédate con la que te tire más.",
        "items": [{"id": f"p{i + 1:02d}", "type": "pair", "axis": ax, "a": a, "b": b} for i, (ax, a, b) in enumerate(_DUELS)],
    }],
}

Y_SI = {
    "id": "y_si", "group": "dilemas", "icon": "help", "visual": "open",
    "name": "¿Y si…?",
    "tagline": "Situaciones hipotéticas que revelan prioridades que en el día a día no se ven.",
    "description": "Dieciséis escenarios imaginarios: lotería, despedida, máquina de felicidad, tu propio obituario… Responde los que "
                   "quieras (al menos uno). Cada respuesta se guarda en tu diario y el oráculo la analiza como un relato más.",
    "source": "Preguntas originales de Horaculo; la máquina de experiencias es de Nozick (1974).",
    "minutes": 15, "xp": 15, "repeat_days": None, "min_answered": 1,
    "ai_hint": "Lee las respuestas como proyecciones de valores y miedos. Busca lo que cambiaría y lo que no, y si coincide con lo que hace hoy.",
    "sections": [{
        "key": "main", "type": "mixed", "title": "¿Y si…?",
        "intro": "Responde con detalle a las que te remuevan algo y salta las demás. Cuenta qué harías de verdad, no lo que quedaría bien.",
        "items": [
            {"id": "y01", "type": "text", "category": "dinero", "text": "Mañana te tocan 2 millones de euros. ¿Qué haces la primera semana, el primer año, y qué cambia de verdad en tu vida? ¿Qué no cambiaría?"},
            {"id": "y02", "type": "text", "category": "valores", "text": "Un médico te dice que te queda un año de vida con buena salud. ¿Qué haces con ese año? ¿Qué dejas de hacer el primer día?"},
            {"id": "y03", "type": "text", "category": "decisiones", "text": "Puedes volver a tener 18 años sabiendo todo lo que sabes hoy. ¿Qué harías distinto y qué repetirías exactamente igual?"},
            {"id": "y04", "type": "text", "category": "trabajo", "text": "Te ofrecen el trabajo de tus sueños, pero en un país donde no conoces a nadie y en otro idioma. ¿Qué haces y qué te frena?"},
            {"id": "y05", "type": "text", "category": "amistades", "text": "Tu mejor amigo te confiesa que ha cometido un delito grave. Nadie más lo sabe. ¿Qué haces?"},
            {"id": "y06", "type": "text", "category": "valores", "text": "Durante un mes eres invisible: nadie puede verte ni saber lo que haces. ¿Qué harías?"},
            {"id": "y07", "type": "text", "category": "valores", "text": "Existe una máquina que te conecta a una vida simulada perfecta y feliz para siempre. Desde dentro no sabrías que es falsa. ¿Te conectas? ¿Por qué?"},
            {"id": "y08", "type": "text", "category": "miedos", "text": "Podrías saber la fecha exacta de tu muerte. ¿Quieres saberla? ¿Qué cambiaría si la supieras?"},
            {"id": "y09", "type": "text", "category": "suenos", "text": "Elige: que te recuerden miles de personas durante cien años o que te quieran profundamente cinco personas y después te olviden. ¿Por qué?"},
            {"id": "y10", "type": "text", "category": "suenos", "text": "Escribe tu obituario tal como sería si murieras dentro de 30 años siguiendo exactamente como ahora. Después, en dos líneas, el que te gustaría que escribieran."},
            {"id": "y11", "type": "text", "category": "suenos", "text": "Escribe la carta que te mandaría tu yo de 80 años. ¿Qué te pide, de qué te avisa, qué te agradece?"},
            {"id": "y12", "type": "text", "category": "familia", "text": "Un desconocido te ofrece un millón de euros a cambio de no volver a hablar nunca con tu familia. ¿Aceptas? ¿Por qué cifra aceptarías, si la hay?"},
            {"id": "y13", "type": "text", "category": "dinero", "text": "Mañana pierdes tu trabajo y todos tus ahorros. ¿Qué haces los primeros 30 días, paso a paso?"},
            {"id": "y14", "type": "text", "category": "miedos", "text": "Puedes borrar un recuerdo de tu vida para siempre. ¿Cuál borrarías? ¿Lo borrarías de verdad, sabiendo lo que te ha enseñado?"},
            {"id": "y15", "type": "text", "category": "decisiones", "text": "Tu yo de hace diez años te ve hoy. ¿Qué le sorprendería, qué le decepcionaría y de qué estaría orgulloso?"},
            {"id": "y16", "type": "text", "category": "amistades", "text": "Tienes que pasar diez años en una isla con una sola persona de tu vida. ¿A quién eliges y a quién te daría miedo elegir?"},
        ],
    }],
}

# ---------------------------------------------------------------- Tu historia
CAPITULOS = {
    "id": "capitulos", "group": "historia", "icon": "book", "visual": "open",
    "name": "Tu vida en escenas",
    "tagline": "La entrevista de historia de vida: los momentos que te hicieron ser quien eres.",
    "description": "Basada en la entrevista de historia de vida de McAdams, la referencia en psicología de la identidad narrativa. "
                   "Cuentas escenas clave (punto álgido, punto más bajo, punto de inflexión…) y el oráculo analiza cómo construyes tu historia: "
                   "si los golpes acaban en aprendizaje o en heridas, cuánto control sientes sobre tu vida y cuánto pesan los demás.",
    "source": "Inspirada en The Life Story Interview (McAdams, 2008), de libre uso en investigación. Redacción de Horaculo.",
    "minutes": 40, "xp": 15, "repeat_days": None, "min_answered": 1,
    "ai_hint": "Haz un análisis de identidad narrativa: secuencias de redención (lo malo acaba en algo bueno) frente a contaminación "
               "(lo bueno se estropea), agencia (control sobre su vida), comunión (vínculos) y coherencia de la historia.",
    "sections": [{
        "key": "main", "type": "mixed", "title": "Escenas clave",
        "intro": "No hace falta hacerlo todo de una vez: tu progreso se guarda. En cada escena cuenta qué pasó, dónde, con quién, qué pensabas y sentías, "
                 "y por qué crees que es importante. Responde las que quieras.",
        "items": [
            {"id": "k01", "type": "text", "category": "otros", "period": "atemporal", "text": "Capítulos. Si tu vida fuera un libro, ¿en qué capítulos la dividirías? Ponle título a cada uno y resume en dos líneas de qué va."},
            {"id": "k02", "type": "text", "category": "otros", "period": "atemporal", "text": "Punto álgido. Describe el mejor momento de tu vida, o uno de los mejores: una escena concreta, no una época."},
            {"id": "k03", "type": "text", "category": "miedos", "period": "atemporal", "text": "Punto más bajo. Describe uno de los peores momentos de tu vida. Tómate tu tiempo: es la escena que más enseña al oráculo."},
            {"id": "k04", "type": "text", "category": "decisiones", "period": "atemporal", "text": "Punto de inflexión. Un momento en que tu vida o tu forma de verte cambió de dirección."},
            {"id": "k05", "type": "text", "category": "infancia", "period": "infancia", "text": "Un recuerdo bueno de tu infancia. Una escena concreta en la que fuiste feliz."},
            {"id": "k06", "type": "text", "category": "infancia", "period": "infancia", "text": "Un recuerdo malo de tu infancia. Una escena de miedo, tristeza, vergüenza o injusticia."},
            {"id": "k07", "type": "text", "category": "otros", "period": "adultez", "text": "Una escena vívida de tu vida adulta que no hayas contado aún, buena o mala."},
            {"id": "k08", "type": "text", "category": "capacidades", "period": "atemporal", "text": "Un momento de sabiduría: cuando actuaste con sensatez, diste un buen consejo o entendiste algo importante."},
            {"id": "k09", "type": "text", "category": "valores", "period": "atemporal", "text": "Un momento de trascendencia: cuando sentiste que formabas parte de algo más grande (en la naturaleza, la religión, la música, un grupo…)."},
            {"id": "k10", "type": "text", "category": "familia", "period": "atemporal", "text": "Personajes. ¿Quién ha influido más en tu vida para bien? ¿Y quién te ha hecho más daño o te ha frenado?"},
            {"id": "k11", "type": "text", "category": "mente", "period": "presente", "text": "Tu mayor reto. ¿Cuál es el mayor desafío que has afrontado o estás afrontando, y cómo lo estás llevando?"},
            {"id": "k12", "type": "text", "category": "suenos", "period": "presente", "text": "El siguiente capítulo. ¿Cómo sigue tu historia? Cuenta lo que esperas y lo que temes que pase en los próximos años."},
        ],
    }],
}

FRASES = {
    "id": "frases", "group": "historia", "icon": "pen", "visual": "open",
    "name": "Frases incompletas",
    "tagline": "Termina cada frase con lo primero que te venga a la cabeza. Sin pensar.",
    "description": "Técnica proyectiva clásica: al completar frases a toda velocidad salen asociaciones que no saldrían respondiendo "
                   "preguntas directas. Todas las respuestas se guardan juntas como una entrada del diario.",
    "source": "Técnica de completar frases (tradición de Rotter, 1950). Frases originales de Horaculo.",
    "minutes": 8, "xp": 25, "repeat_days": 365, "min_answered": 10,
    "ai_hint": "Busca temas que se repiten entre frases, contradicciones y respuestas evitadas o demasiado cortas.",
    "sections": [{
        "key": "main", "type": "mixed", "title": "Termina la frase",
        "intro": "Escribe lo primero que se te ocurra, aunque te parezca raro. No te corrijas. Puedes saltar alguna, pero intenta no hacerlo.",
        "items": [{"id": f"f{i + 1:02d}", "type": "text", "short": True, "text": t} for i, t in enumerate([
            "Lo que más me molesta de mí es…",
            "Mi padre…",
            "Mi madre…",
            "Cuando estoy solo…",
            "Tengo miedo de…",
            "En secreto, yo…",
            "La gente cree que soy…, pero en realidad…",
            "Mi mayor error fue…",
            "Me siento orgulloso de…",
            "Cuando alguien me critica…",
            "El dinero para mí es…",
            "Lo que nunca perdonaré es…",
            "El amor es…",
            "Cuando fracaso…",
            "Lo que más necesito ahora mismo es…",
            "Me rindo cuando…",
            "Vivir lejos de donde crecí…",
            "Dentro de diez años…",
            "Lo que no le digo a nadie es…",
            "Me enfado cuando…",
            "Lo que más me cuesta pedir es…",
            "Mi cuerpo…",
            "Si tuviera valor…",
            "Cuando era niño…",
            "Sería feliz si…",
            "Las personas que admiro…",
        ])],
    }],
}

AUCTION_LOTS = [
    ("salud", "Salud de hierro toda la vida"),
    ("amor", "Un amor profundo y duradero"),
    ("riqueza", "No volver a preocuparte por el dinero"),
    ("libertad", "Libertad total para decidir en qué usas tu tiempo"),
    ("fama", "Reconocimiento y fama"),
    ("sabiduria", "Sabiduría para entender la vida"),
    ("familia", "Una familia unida"),
    ("aventura", "Aventuras y experiencias increíbles"),
    ("poder", "Poder e influencia"),
    ("paz", "Paz interior"),
    ("legado", "Crear una obra que te sobreviva"),
    ("placer", "Placer y diversión"),
    ("amistad", "Amistades verdaderas"),
    ("maestria", "Ser de los mejores en lo tuyo"),
]
SUBASTA = {
    "id": "subasta", "group": "historia", "icon": "gavel", "visual": "auction",
    "name": "La subasta de la vida",
    "tagline": "Tienes 100 monedas para pujar por lo que quieres en la vida. No llegan para todo.",
    "description": "Repartes un presupuesto limitado entre catorce «lotes» vitales. Obliga a elegir: lo que pujas cuando no puedes tenerlo "
                   "todo dice más de tus prioridades que preguntar qué es importante (porque todo lo es).",
    "source": "Adaptación de la «subasta de valores» usada en orientación y coaching. Diseño de Horaculo.",
    "minutes": 3, "xp": 20, "repeat_days": 365,
    "ai_hint": "Contrasta las pujas con la Brújula de valores y con cómo reparte de verdad su tiempo y su dinero según los relatos.",
    "sections": [{
        "key": "subasta", "type": "allocate", "title": "Pujas", "budget": 100, "step": 5,
        "intro": "Reparte exactamente 100 monedas. Puedes poner todo en un lote o repartir. Lo que no pujes, no lo tendrás.",
        "lots": [{"id": k, "text": t} for k, t in AUCTION_LOTS],
    }],
}

INSTRUMENTS: list[dict] = [
    BIGFIVE, VALORES, APEGO, LADO_OSCURO, AUTOESTIMA, EMOCIONES, VOLUNTAD, CRONOTIPO,
    TERMOMETRO, RUEDA,
    RIESGO, PACIENCIA, CONFIANZA, GLOBO,
    REFLEXION, STROOP, MEMORIA,
    MORAL, CONFLICTOS, DUELO, Y_SI,
    CAPITULOS, FRASES, SUBASTA,
]
BY_ID: dict[str, dict] = {d["id"]: d for d in INSTRUMENTS}
