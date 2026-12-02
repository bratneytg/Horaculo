"""Banco de preguntas de partida (funciona sin IA). Las claves son estables."""
from __future__ import annotations

# (clave, categoría, profundidad, texto)
BANK: list[tuple[str, str, str, str]] = [
    # Infancia
    ("inf01", "infancia", "ligera", "¿Cuál es tu primer recuerdo? Descríbelo con todo el detalle que puedas: dónde estabas, quién había, qué sentías."),
    ("inf02", "infancia", "profunda", "¿Qué tenías que hacer de niño para que te quisieran o te prestaran atención?"),
    ("inf03", "infancia", "profunda", "¿Qué pasaba en tu casa cuando alguien se enfadaba? ¿Cómo reaccionabas tú?"),
    ("inf04", "infancia", "ligera", "¿A qué jugabas más de pequeño y qué papel tomabas en esos juegos?"),
    ("inf05", "infancia", "incomoda", "¿Qué recuerdo de tu infancia preferirías no tener? ¿Cómo crees que te sigue afectando hoy?"),
    ("inf06", "infancia", "profunda", "¿Qué te decían los adultos que eras (listo, vago, difícil, bueno...)? ¿Te lo creíste?"),
    # Familia
    ("fam01", "familia", "profunda", "Describe a tu madre y a tu padre (o quienes te criaron) en tres palabras cada uno. ¿En qué te pareces a cada uno, aunque no te guste?"),
    ("fam02", "familia", "incomoda", "¿Qué es algo que nunca le has dicho a alguien de tu familia y que sigues cargando?"),
    ("fam03", "familia", "ligera", "¿Qué papel tienes en tu familia: el responsable, el rebelde, el invisible, el mediador...? ¿Desde cuándo?"),
    ("fam04", "familia", "profunda", "¿Qué te enseñó tu familia sobre el dinero, el trabajo y el éxito, aunque nunca lo dijeran en voz alta?"),
    ("fam05", "familia", "profunda", "¿Cómo ha cambiado tu relación con tu familia desde que vives lejos o eres independiente?"),
    # Pareja
    ("par01", "pareja", "profunda", "Cuenta la relación de pareja que más te marcó: cómo empezó, cómo fue y cómo terminó. ¿Qué parte de la responsabilidad del final fue tuya?"),
    ("par02", "pareja", "incomoda", "¿Qué patrón se repite en tus relaciones aunque cambie la persona?"),
    ("par03", "pareja", "profunda", "¿Qué te atrae de alguien al principio y qué acaba alejándote?"),
    ("par04", "pareja", "incomoda", "¿Qué te han reprochado tus parejas más de una vez? ¿Tenían razón?"),
    ("par05", "pareja", "ligera", "¿Cómo sería para ti una relación sana en el día a día, en concreto?"),
    ("par06", "pareja", "profunda", "Cuando hay conflicto con alguien que quieres, ¿atacas, huyes, te congelas o cedes? Pon un ejemplo reciente."),
    # Amistades
    ("ami01", "amistades", "ligera", "¿Quiénes son las 3 personas con las que más hablas ahora mismo? ¿Qué te aporta cada una?"),
    ("ami02", "amistades", "profunda", "¿Qué amistad importante perdiste? ¿Por qué se rompió de verdad?"),
    ("ami03", "amistades", "profunda", "En un grupo, ¿qué papel sueles tomar? ¿Es el que quieres?"),
    ("ami04", "amistades", "incomoda", "¿De quién sientes envidia? ¿Qué te dice esa envidia sobre lo que quieres?"),
    ("ami05", "amistades", "ligera", "¿Te cuesta pedir ayuda? Cuenta la última vez que la pediste o que no lo hiciste y deberías."),
    # Trabajo
    ("tra01", "trabajo", "ligera", "Describe un día normal de trabajo. ¿Qué parte te da energía y qué parte te la quita?"),
    ("tra02", "trabajo", "profunda", "¿Qué trabajo harías si el dinero no importara? ¿Qué te impide acercarte a eso hoy?"),
    ("tra03", "trabajo", "profunda", "¿Cuál ha sido tu mayor logro profesional y cuál tu mayor fracaso? ¿Qué hiciste tú, concretamente, en cada uno?"),
    ("tra04", "trabajo", "incomoda", "¿Cuántos proyectos has empezado y no has terminado? ¿Qué pasa normalmente justo antes de abandonarlos?"),
    ("tra05", "trabajo", "profunda", "¿Cómo te llevas con la autoridad (jefes, normas)? Pon un ejemplo."),
    ("tra06", "trabajo", "ligera", "¿Dónde te ves profesionalmente en 3 años si sigues exactamente como ahora?"),
    # Dinero
    ("din01", "dinero", "ligera", "¿Qué haces con el dinero cuando te sobra? ¿Y cuando te falta?"),
    ("din02", "dinero", "profunda", "¿Qué compra o gasto reciente te arrepientes de haber hecho? ¿Qué estabas sintiendo en ese momento?"),
    ("din03", "dinero", "incomoda", "¿Qué relación hay entre tu autoestima y lo que ganas?"),
    ("din04", "dinero", "profunda", "¿Eres más de arriesgar o de asegurar? Cuenta una decisión económica que lo demuestre."),
    # Salud
    ("sal01", "salud", "ligera", "¿Cómo duermes, comes y te mueves en una semana normal? Sé honesto."),
    ("sal02", "salud", "profunda", "¿Qué haces cuando estás estresado para sentirte mejor? ¿Te ayuda o solo te anestesia?"),
    ("sal03", "salud", "incomoda", "¿Qué hábito sabes que te perjudica y sigues manteniendo? ¿Qué te da a cambio?"),
    ("sal04", "salud", "ligera", "¿Cómo te sientes con tu cuerpo? ¿Ha cambiado eso con los años?"),
    # Mente
    ("men01", "mente", "profunda", "¿Qué emoción te cuesta más expresar: rabia, tristeza, miedo, alegría, vergüenza? ¿Qué haces con ella?"),
    ("men02", "mente", "profunda", "¿Qué pensamiento se repite en tu cabeza cuando las cosas salen mal?"),
    ("men03", "mente", "incomoda", "¿En qué situaciones mientes, aunque sea un poco? ¿Para qué?"),
    ("men04", "mente", "ligera", "¿Qué te pone de buen humor de forma casi garantizada?"),
    ("men05", "mente", "profunda", "Cuenta la última vez que te sentiste realmente solo. ¿Qué hiciste?"),
    ("men06", "mente", "incomoda", "¿Qué crítica te duele más recibir? ¿Por qué esa y no otra?"),
    # Hobbies
    ("hob01", "hobbies", "ligera", "¿En qué actividad pierdes la noción del tiempo?"),
    ("hob02", "hobbies", "ligera", "¿Qué hobby dejaste y echas de menos? ¿Por qué lo dejaste?"),
    ("hob03", "hobbies", "profunda", "¿Tus hobbies te recargan o te sirven para evitar otras cosas?"),
    ("hob04", "hobbies", "ligera", "¿Qué aprendiste por tu cuenta, sin que nadie te obligara?"),
    # Capacidades
    ("cap01", "capacidades", "ligera", "¿Qué se te da mejor que a la mayoría de la gente que conoces? Da pruebas, no opiniones."),
    ("cap02", "capacidades", "profunda", "¿Qué habilidad crees que tienes pero nunca has puesto a prueba de verdad?"),
    ("cap03", "capacidades", "incomoda", "¿En qué eres claramente peor que la media y te cuesta admitirlo?"),
    ("cap04", "capacidades", "ligera", "¿Qué te piden los demás que hagas porque saben que lo haces bien?"),
    ("cap05", "capacidades", "profunda", "¿Cómo aprendes mejor: haciendo, leyendo, viendo, enseñando? Cuenta un ejemplo."),
    # Valores
    ("val01", "valores", "profunda", "¿Qué tres cosas defenderías aunque te costaran caro? ¿Lo has hecho alguna vez?"),
    ("val02", "valores", "incomoda", "¿Cuándo actuaste en contra de tus propios valores? ¿Cómo lo justificaste?"),
    ("val03", "valores", "ligera", "¿Qué tipo de persona admiras y por qué?"),
    ("val04", "valores", "profunda", "¿Crees en algo más grande que tú (religión, ideas, causas)? ¿Cómo influye en tus decisiones?"),
    ("val05", "valores", "profunda", "Si mañana la gente que te conoce hablara de ti sin que estuvieras, ¿qué dirían? ¿Y qué te gustaría que dijeran?"),
    # Miedos
    ("mie01", "miedos", "profunda", "¿Qué es lo que más miedo te da que pase en tu vida?"),
    ("mie02", "miedos", "incomoda", "¿Qué no has hecho por miedo y te arrepientes?"),
    ("mie03", "miedos", "incomoda", "¿Qué herida emocional sigue abierta? ¿Quién la causó y qué papel tuviste tú?"),
    ("mie04", "miedos", "profunda", "¿Te da más miedo fracasar o que te vean fracasar?"),
    ("mie05", "miedos", "profunda", "¿Qué situaciones evitas sistemáticamente?"),
    # Sueños
    ("sue01", "suenos", "ligera", "¿Qué quieres haber conseguido dentro de 5 años? Sé concreto."),
    ("sue02", "suenos", "profunda", "¿Ese objetivo es tuyo o es lo que se espera de ti? ¿Cómo lo sabes?"),
    ("sue03", "suenos", "incomoda", "¿Qué meta llevas años diciendo que vas a cumplir? ¿Qué has hecho realmente por ella este mes?"),
    ("sue04", "suenos", "ligera", "Describe tu día perfecto dentro de 10 años, de la mañana a la noche."),
    # Decisiones
    ("dec01", "decisiones", "profunda", "¿Cuál es la decisión más importante que has tomado? ¿Cómo la tomaste: impulso, análisis, presión, miedo?"),
    ("dec02", "decisiones", "profunda", "Cuenta la decisión de mudarte a otro país: qué te empujó, qué dejaste atrás y qué esperabas encontrar."),
    ("dec03", "decisiones", "incomoda", "¿Qué decisión tomaste por las razones equivocadas?"),
    ("dec04", "decisiones", "ligera", "Cuando tienes que elegir, ¿preguntas a otros, lo piensas solo o lo dejas para más tarde?"),
    ("dec05", "decisiones", "profunda", "¿Qué harías distinto si pudieras repetir los últimos 5 años?"),
]


def bank_by_key() -> dict[str, tuple[str, str, str, str]]:
    return {q[0]: q for q in BANK}
