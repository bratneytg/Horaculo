// Catálogos, formato y pequeñas utilidades compartidas.

export const CATEGORIES = {
  infancia: "Infancia",
  familia: "Familia",
  pareja: "Relaciones de pareja",
  amistades: "Amistades y vida social",
  trabajo: "Trabajo y carrera",
  dinero: "Dinero",
  salud: "Salud y cuerpo",
  mente: "Mente y emociones",
  hobbies: "Hobbies y ocio",
  capacidades: "Capacidades y talentos",
  valores: "Valores y creencias",
  miedos: "Miedos y heridas",
  suenos: "Sueños y metas",
  decisiones: "Decisiones pasadas",
  otros: "Otros",
};

// Nombres cortos para gráficos
export const CAT_SHORT = {
  infancia: "Infancia", familia: "Familia", pareja: "Pareja", amistades: "Amigos", trabajo: "Trabajo",
  dinero: "Dinero", salud: "Salud", mente: "Mente", hobbies: "Hobbies", capacidades: "Talentos",
  valores: "Valores", miedos: "Miedos", suenos: "Sueños", decisiones: "Decisiones", otros: "Otros",
};

export const PERIODS = {
  primera_infancia: "Primera infancia (0-6)",
  infancia: "Infancia (7-12)",
  adolescencia: "Adolescencia (13-17)",
  juventud: "Juventud (18-25)",
  adultez: "Adultez (26-40)",
  madurez: "Madurez (41+)",
  presente: "Presente",
  atemporal: "Atemporal",
};

export const PERIOD_SHORT = {
  primera_infancia: "0-6", infancia: "7-12", adolescencia: "13-17", juventud: "18-25",
  adultez: "26-40", madurez: "41+", presente: "Hoy", atemporal: "Sin edad",
};

export const HORIZONS = { "1m": "1 mes", "6m": "6 meses", "1a": "1 año", "5a": "5 años" };

export const DEPTH = { ligera: "Ligera", profunda: "Profunda", incomoda: "Incómoda" };

export const VALENCE = { "-2": "Muy mal", "-1": "Mal", "0": "Neutro", "1": "Bien", "2": "Muy bien" };

export const BIG5 = {
  apertura: "Apertura",
  responsabilidad: "Responsabilidad",
  extraversion: "Extraversión",
  amabilidad: "Amabilidad",
  neuroticismo: "Neuroticismo",
};

export const BIG5_HINT = {
  apertura: "Curiosidad, imaginación, gusto por lo nuevo",
  responsabilidad: "Orden, disciplina, cumplir lo que empiezas",
  extraversion: "Energía social, búsqueda de estímulos",
  amabilidad: "Cooperación, confianza, evitar el choque",
  neuroticismo: "Inestabilidad emocional, preocupación, reactividad",
};

// Colores de series (validados contra la superficie oscura #1E1A3A)
export const B5_COLORS = {
  apertura: "#338ced", responsabilidad: "#e76624", extraversion: "#00a888", amabilidad: "#d28e05", neuroticismo: "#e24d8b",
};
export const KIND_COLORS = { optimista: "#00a888", probable: "#338ced", pesimista: "#e76624", imprevisto: "#9887ef" };
export const KIND_LABEL = { optimista: "Optimista", probable: "Probable", pesimista: "Pesimista", imprevisto: "Imprevisto" };
export const POS = "#00a888";   // juega a tu favor
export const NEG = "#e76624";   // juega en tu contra
export const MID = "#338ced";   // neutro / patrón (validado all-pairs con POS y NEG)
export const NEUTRAL = "#6b6596"; // punto medio gris de escalas divergentes
export const BRASS = "#BF954D";
export const PREV = "#8E80DA";

export const KIND_ICON_LABEL = { question: "Pregunta", story: "Relato", audio: "Voz" };

const dtf = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short", year: "numeric" });
const dtfTime = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export function fmtDate(s) {
  if (!s) return "";
  return dtf.format(new Date(s.endsWith("Z") || s.includes("+") ? s : s + "Z"));
}
export function fmtDateTime(s) {
  if (!s) return "";
  return dtfTime.format(new Date(s.endsWith("Z") || s.includes("+") ? s : s + "Z"));
}
export function fmtNum(n) {
  return new Intl.NumberFormat("es-ES").format(n ?? 0);
}

export function greeting(name) {
  const h = new Date().getHours();
  const g = h < 6 ? "Buenas noches" : h < 13 ? "Buenos días" : h < 21 ? "Buenas tardes" : "Buenas noches";
  return name ? `${g}, ${name}` : g;
}

export function cx(...a) {
  return a.filter(Boolean).join(" ");
}

export function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

export const prefersReducedMotion = () =>
  typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
