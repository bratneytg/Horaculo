"""Validación y puntuación local de las pruebas (sin IA).

Cada puntuador devuelve un diccionario con la misma forma:
  headline  frase directa con lo más importante
  summary   lista de frases de interpretación
  scales    lista de escalas (clave, etiqueta, valor, rango, % del rango, banda, polos, referencia…)
  data      datos extra para la visualización propia de la prueba
  flags     avisos (nivel info o care)
  notable   respuestas concretas útiles para la lectura de la IA
  compact   una línea de texto con el resultado, para dar contexto a la IA
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from statistics import mean, median
from typing import Any, Callable

from . import defs, ipip
from .scales import SCALES, scale_label, scale_range


class AnswerError(ValueError):
    """Respuestas incompletas o no válidas (mensaje apto para el usuario)."""


# ------------------------------------------------------------------ utilidades
def fmt(v: float, d: int = 1) -> str:
    if d == 0:
        return str(int(round(v)))
    return f"{v:.{d}f}".replace(".", ",")


def pct_of(v: float, lo: float, hi: float) -> int:
    if hi == lo:
        return 50
    return int(round(max(0.0, min(100.0, 100 * (v - lo) / (hi - lo)))))


BAND5 = ["muy bajo", "bajo", "medio", "alto", "muy alto"]


def band5(p: float) -> str:
    return BAND5[min(4, max(0, int(p // 20)))]


BAND5F = ["muy baja", "baja", "media", "alta", "muy alta"]


def bandg(p: float, fem: bool) -> str:
    """Banda con concordancia de género para usar dentro de frases."""
    return (BAND5F if fem else BAND5)[min(4, max(0, int(p // 20)))]


def S(key: str, label: str, value: float, lo: float, hi: float, *, display: str | None = None, band: str | None = None,
      low: str | None = None, high: str | None = None, ref: float | None = None, desc: str | None = None,
      group: str | None = None, pct: float | None = None, good: str | None = None, d: int = 1) -> dict:
    p = pct_of(value, lo, hi) if pct is None else int(round(max(0, min(100, pct))))
    return {
        "key": key, "label": label, "value": round(float(value), 2), "min": lo, "max": hi, "pct": p,
        "display": display or fmt(value, d), "band": band or band5(p), "low": low, "high": high,
        "ref": None if ref is None else int(round(ref)), "desc": desc, "group": group, "good": good,
    }


def result(headline: str, summary: list[str], scales: list[dict], *, data: dict | None = None,
           flags: list[dict] | None = None, notable: list[str] | None = None, compact: str = "") -> dict:
    return {"headline": headline, "summary": [s for s in summary if s], "scales": scales, "data": data or {},
            "flags": flags or [], "notable": (notable or [])[:40], "compact": compact}


def cap(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "", s)


# ------------------------------------------------------------------ recorrido de una definición
def fields(defn: dict):
    """(id, tipo, ítem o sección, sección) de cada respuesta que espera la prueba."""
    for sec in defn["sections"]:
        t = sec.get("type", "likert")
        if t in ("allocate", "game"):
            yield sec["key"], t, sec, sec
        elif t == "mpl":
            for row in sec["rows"]:
                yield row["id"], "mpl", row, sec
        else:
            for it in sec["items"]:
                yield it["id"], it.get("type", "likert" if t == "likert" else t), it, sec


def items_of(defn: dict, key: str) -> list[dict]:
    for sec in defn["sections"]:
        if sec["key"] == key:
            return sec.get("items") or sec.get("rows") or []
    return []


def _num(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)) and math.isfinite(v):
        return float(v)
    if isinstance(v, str):
        try:
            x = float(v.replace(",", ".").strip())
            return x if math.isfinite(x) else None
        except ValueError:
            return None
    return None


def validate(defn: dict, answers: dict) -> dict:
    """Comprueba tipos y rangos. Devuelve las respuestas limpias. Lanza AnswerError si falta algo."""
    if not isinstance(answers, dict):
        raise AnswerError("Formato de respuestas no válido.")
    clean: dict[str, Any] = {}
    missing: list[str] = []
    n_text = 0
    for fid, kind, it, sec in fields(defn):
        v = answers.get(fid)
        ok = None
        if kind == "likert":
            vals = {x for x, _ in SCALES[sec.get("scale") or it.get("scale")]}
            ok = int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and int(v) in vals else None
        elif kind == "choice":
            vals = {o["value"] for o in it["options"]}
            ok = v if v in vals else None
        elif kind == "number":
            x = _num(v)
            if x is not None and ("min" not in it or x >= it["min"]) and ("max" not in it or x <= it["max"]):
                ok = x
        elif kind == "slider":
            x = _num(v)
            if x is not None and it.get("min", 0) <= x <= it.get("max", 100):
                ok = x
        elif kind == "dual":
            if isinstance(v, dict):
                s_, i_ = _num(v.get("sat")), _num(v.get("imp"))
                if s_ is not None and i_ is not None and 0 <= s_ <= 10 and 0 <= i_ <= 10:
                    ok = {"sat": int(round(s_)), "imp": int(round(i_))}
        elif kind == "pair":
            if isinstance(v, dict) and v.get("c") in ("a", "b"):
                rt = _num(v.get("rt"))
                ok = {"c": v["c"], "rt": int(max(0, min(120_000, rt))) if rt is not None else None}
        elif kind == "mpl":
            ok = v if v in ("a", "b") else None
        elif kind == "text":
            if isinstance(v, str) and v.strip():
                ok = v.strip()[:20_000]
                n_text += 1
            else:
                continue  # los textos son opcionales; se controla con min_answered
        elif kind == "allocate":
            ok = _validate_allocate(it, v)
        elif kind == "game":
            ok = _validate_game(it, v)
        if ok is None:
            missing.append(fid)
        else:
            clean[fid] = ok
    if missing:
        raise AnswerError(f"Faltan {len(missing)} respuestas por completar.")
    need = defn.get("min_answered")
    if need and n_text < need:
        raise AnswerError(f"Responde al menos {need} para terminar." if need > 1 else "Responde al menos una para terminar.")
    ms = _num(answers.get("_ms"))
    if ms is not None:
        clean["_ms"] = int(max(0, ms))
    return clean


def _validate_allocate(sec: dict, v: Any) -> dict | None:
    if not isinstance(v, dict):
        return None
    out = {}
    for lot in sec["lots"]:
        x = _num(v.get(lot["id"], 0))
        if x is None or x < 0:
            return None
        out[lot["id"]] = int(round(x))
    return out if sum(out.values()) == sec.get("budget", 100) else None


def _validate_game(sec: dict, v: Any) -> list | None:
    if not isinstance(v, list):
        return None
    p = sec.get("params", {})
    g = sec["game"]
    if g == "bart":
        if len(v) != p["balloons"]:
            return None
        out = []
        for i, t in enumerate(v):
            pumps = _num(t.get("pumps")) if isinstance(t, dict) else None
            if pumps is None:
                return None
            pumps = int(max(0, min(p["max_pumps"], pumps)))
            exploded = pumps >= p["breaks"][i]
            out.append({"pumps": min(pumps, p["breaks"][i]) if exploded else pumps, "exploded": exploded})
        return out
    if g == "stroop":
        keys = {c["key"] for c in p["colors"]}
        out = []
        for t in v[:400]:
            if not isinstance(t, dict) or t.get("word") not in keys or t.get("ink") not in keys:
                return None
            rt = _num(t.get("rt"))
            out.append({"word": t["word"], "ink": t["ink"], "resp": t.get("resp") if t.get("resp") in keys else None,
                        "rt": int(max(0, min(10_000, rt))) if rt is not None else None, "practice": bool(t.get("practice"))})
        if sum(1 for t in out if not t["practice"]) < p["trials"]:
            return None
        return out
    if g == "digits":
        out = []
        for t in v[:60]:
            if not isinstance(t, dict) or t.get("mode") not in ("f", "b"):
                return None
            seq, resp = str(t.get("seq", "")), re.sub(r"\D", "", str(t.get("resp", "")))[:14]
            if not seq.isdigit() or not 2 <= len(seq) <= 12:
                return None
            out.append({"mode": t["mode"], "seq": seq, "resp": resp})
        if not any(t["mode"] == "f" for t in out) or not any(t["mode"] == "b" for t in out):
            return None
        return out
    return None


# ------------------------------------------------------------------ calidad de respuesta
def _likert_v(A: dict, it: dict, lo: int, hi: int) -> int:
    x = A[it["id"]]
    return lo + hi - x if it.get("rev") else x


def quality_flags(defn: dict, A: dict) -> list[dict]:
    flags = []
    lik = [(fid, A[fid]) for fid, kind, _, _ in fields(defn) if kind == "likert" and fid in A]
    if len(lik) >= 10:
        most = Counter(v for _, v in lik).most_common(1)[0][1]
        if most / len(lik) >= 0.6:
            flags.append({"level": "info", "text": "Has dado la misma respuesta en más del 60 % de las frases. Si fue por prisa, "
                                                   "el resultado será menos fiable: puedes repetir la prueba con calma."})
    ms = A.get("_ms")
    n = len(lik)
    if ms and n >= 10 and ms / n < 1300:
        flags.append({"level": "info", "text": "Has respondido muy rápido (menos de 1,3 segundos por frase). Si leíste por encima, "
                                               "repite la prueba con más calma."})
    return flags


def extremes(defn: dict, A: dict, n: int = 12) -> list[str]:
    out = []
    for fid, kind, it, sec in fields(defn):
        if kind != "likert" or fid not in A:
            continue
        sk = sec.get("scale")
        lo, hi = scale_range(sk)
        if A[fid] in (lo, hi):
            out.append(f"«{it['text']}» → {scale_label(sk, A[fid])}")
    return out[:n]


# ------------------------------------------------------------------ Personalidad
def score_bigfive(defn: dict, A: dict) -> dict:
    items = items_of(defn, "main")
    dom_v: dict[str, list[int]] = defaultdict(list)
    fac_v: dict[str, list[int]] = defaultdict(list)
    for it in items:
        v = _likert_v(A, it, 1, 5)
        dom_v[it["domain"]].append(v)
        fac_v[it["facet"]].append(v)
    domains, scales, facets = [], [], {}
    for d in ipip.DOMAIN_ORDER:
        meta = ipip.DOMAINS[d]
        p = pct_of(mean(dom_v[d]), 1, 5)
        domains.append({"key": d, "label": meta["label"], "pct": p})
        scales.append(S(d, meta["label"], p, 0, 100, display=str(p), low=meta["low"], high=meta["high"], desc=meta["desc"], group="dominio"))
        facets[d] = []
        for (dom, n), (k, lab, desc) in ipip.FACETS.items():
            if dom == d:
                facets[d].append({"key": k, "label": lab, "desc": desc, "pct": pct_of(mean(fac_v[k]), 1, 5)})
    # titular: el dominio más alejado del centro
    top = max(domains, key=lambda x: abs(x["pct"] - 50))
    m = ipip.DOMAINS[top["key"]]
    if abs(top["pct"] - 50) < 12:
        headline = "Perfil equilibrado: ninguno de los cinco grandes rasgos se sale mucho de la zona media. Lo interesante está en las facetas."
    else:
        headline = f"{top['label']} {bandg(top['pct'], m['fem'])} ({top['pct']}): {m['hi_txt'] if top['pct'] >= 50 else m['lo_txt']}."
    summary = []
    for dm in domains:
        mm = ipip.DOMAINS[dm["key"]]
        txt = mm["hi_txt"] if dm["pct"] >= 60 else mm["lo_txt"] if dm["pct"] < 40 else "ni lo uno ni lo otro; depende de la situación"
        summary.append(f"{dm['label']} {dm['pct']} ({bandg(dm['pct'], mm['fem'])}): {txt}.")
    allf = [f for d in facets.values() for f in d]
    hi3 = sorted(allf, key=lambda f: -f["pct"])[:3]
    lo3 = sorted(allf, key=lambda f: f["pct"])[:3]
    summary.append("Tus facetas más altas: " + ", ".join(f"{f['label'].lower()} ({f['pct']})" for f in hi3)
                   + ". Las más bajas: " + ", ".join(f"{f['label'].lower()} ({f['pct']})" for f in lo3) + ".")
    for d, fl in facets.items():
        fmax, fmin = max(fl, key=lambda f: f["pct"]), min(fl, key=lambda f: f["pct"])
        if fmax["pct"] - fmin["pct"] >= 45:
            summary.append(f"Dentro de {ipip.DOMAINS[d]['label'].lower()}, {fmax['label'].lower()} ({fmax['pct']}) y "
                           f"{fmin['label'].lower()} ({fmin['pct']}) van por caminos opuestos: la media del dominio esconde "
                           f"dos tendencias distintas.")
    compact = ("Cinco grandes (IPIP-NEO-120; 0-100 = posición en la escala, no percentil): "
               + ", ".join(f"{x['label']} {x['pct']}" for x in domains) + ". Facetas: "
               + "; ".join(f"{f['label']} {f['pct']}" for f in allf) + ".")
    return result(headline, summary, scales, data={"domains": domains, "facets": facets},
                  flags=quality_flags(defn, A), notable=extremes(defn, A), compact=compact)


VALUE_ORDER = ["autodireccion", "estimulacion", "hedonismo", "logro", "poder",
               "seguridad", "conformidad", "tradicion", "benevolencia", "universalismo"]
VALUE_META = {
    "autodireccion": ("Autodirección", "Pensar y decidir por ti mismo, crear, explorar."),
    "estimulacion": ("Estimulación", "Novedad, emoción y retos."),
    "hedonismo": ("Hedonismo", "Placer y disfrute de la vida."),
    "logro": ("Logro", "Éxito personal demostrando lo que vales."),
    "poder": ("Poder", "Estatus, dinero y control sobre personas y recursos."),
    "seguridad": ("Seguridad", "Estabilidad y protección, para ti y los tuyos."),
    "conformidad": ("Conformidad", "Cumplir las normas y no molestar a los demás."),
    "tradicion": ("Tradición", "Respeto a las costumbres, humildad."),
    "benevolencia": ("Benevolencia", "Cuidar de la gente cercana."),
    "universalismo": ("Universalismo", "Justicia, tolerancia y cuidado de todos y de la naturaleza."),
}
VALUE_HIGHER = {
    "Apertura al cambio": ["autodireccion", "estimulacion"],
    "Autopromoción": ["logro", "poder"],
    "Conservación": ["seguridad", "conformidad", "tradicion"],
    "Autotrascendencia": ["benevolencia", "universalismo"],
}
VALUE_OPPOSITES = [("autodireccion", "conformidad"), ("estimulacion", "seguridad"), ("estimulacion", "tradicion"),
                   ("hedonismo", "conformidad"), ("logro", "benevolencia"), ("poder", "universalismo"),
                   ("poder", "benevolencia"), ("autodireccion", "tradicion")]


def score_valores(defn: dict, A: dict) -> dict:
    items = items_of(defn, "main")
    by: dict[str, list[int]] = defaultdict(list)
    for it in items:
        by[it["value"]].append(A[it["id"]])
    mrat = mean(A[it["id"]] for it in items)
    raw = {k: mean(by[k]) for k in VALUE_ORDER}
    cen = {k: raw[k] - mrat for k in VALUE_ORDER}

    def vband(c: float) -> str:
        return ("prioridad muy alta" if c >= 1 else "prioridad alta" if c >= 0.4 else "prioridad media" if c > -0.4
                else "prioridad baja" if c > -1 else "prioridad muy baja")

    order = sorted(VALUE_ORDER, key=lambda k: -cen[k])
    scales = [S(k, VALUE_META[k][0], cen[k], -2.5, 2.5, display=f"{fmt(raw[k])} ({'+' if cen[k] >= 0 else '−'}{fmt(abs(cen[k]))})",
                band=vband(cen[k]), desc=VALUE_META[k][1], group="valor") for k in order]
    higher = {name: round(mean(cen[k] for k in ks), 2) for name, ks in VALUE_HIGHER.items()}
    lab = lambda k: VALUE_META[k][0].lower()  # noqa: E731
    headline = f"Lo que más te mueve: {lab(order[0])} y {lab(order[1])}. Lo que menos: {lab(order[-1])}."
    summary = [f"{VALUE_META[k][0]} ({vband(cen[k])}): {VALUE_META[k][1][0].lower()}{VALUE_META[k][1][1:]}" for k in order[:3]]
    oc = higher["Apertura al cambio"] - higher["Conservación"]
    st = higher["Autotrascendencia"] - higher["Autopromoción"]
    summary.append(("Tiras más hacia la apertura al cambio (libertad, novedad) que hacia la conservación (seguridad, normas)."
                    if oc > 0.3 else "Tiras más hacia la conservación (seguridad, normas, tradición) que hacia el cambio."
                    if oc < -0.3 else "Estás equilibrado entre cambio y conservación.")
                   + " " + ("Y más hacia los demás (autotrascendencia) que hacia ti (autopromoción)." if st > 0.3
                            else "Y más hacia tu propio éxito y estatus (autopromoción) que hacia los demás." if st < -0.3
                            else "Y equilibrado entre tu éxito y el bienestar de los demás."))
    tensions = [(a, b) for a, b in VALUE_OPPOSITES if cen[a] >= 0.2 and cen[b] >= 0.2]
    for a, b in tensions[:2]:
        summary.append(f"Tensión interna: valoras a la vez {lab(a)} y {lab(b)}, que tiran en direcciones opuestas. "
                       f"En las decisiones importantes uno de los dos va a perder; conviene saber cuál.")
    flags = []
    if mrat >= 5.2:
        flags.append({"level": "info", "text": "Has marcado casi todo como muy parecido a ti. Por eso el resultado se lee en relativo: "
                                               "lo importante es el orden, no los números."})
    compact = ("Valores de Schwartz (PVQ-21, centrados; + = por encima de su media): "
               + ", ".join(f"{VALUE_META[k][0]} {'+' if cen[k] >= 0 else ''}{fmt(cen[k])}" for k in order) + ".")
    return result(headline, summary, scales, data={"values": [{"key": k, "label": VALUE_META[k][0], "raw": round(raw[k], 2),
                                                               "centered": round(cen[k], 2)} for k in VALUE_ORDER],
                                                   "higher": higher, "tensions": tensions},
                  flags=flags + quality_flags(defn, A), notable=extremes(defn, A), compact=compact)


ATTACH_STYLES = {
    "seguro": ("Seguro", "te sientes cómodo con la intimidad y no vives con miedo a que te dejen. Puedes depender de alguien sin perderte."),
    "preocupado": ("Ansioso", "buscas mucha cercanía y confirmación, y te angustia que la otra persona se aleje o te quiera menos que tú a ella."),
    "evitativo": ("Evitativo", "valoras mucho tu independencia y te incomoda depender o que dependan de ti; cuando la cosa se acerca demasiado, tomas distancia."),
    "temeroso": ("Temeroso", "quieres cercanía pero te da miedo; oscilas entre buscar al otro y protegerte de él."),
}
ATTACH_TO_PROFILE = {"seguro": "seguro", "preocupado": "ansioso", "evitativo": "evitativo", "temeroso": "desorganizado"}


def score_apego(defn: dict, A: dict) -> dict:
    items = items_of(defn, "main")
    vals: dict[str, list[int]] = defaultdict(list)
    for it in items:
        vals[it["dim"]].append(_likert_v(A, it, 1, 7))
    anx, avo = mean(vals["ansiedad"]), mean(vals["evitacion"])
    style = ("seguro" if anx < 4 and avo < 4 else "preocupado" if anx >= 4 > avo else "evitativo" if avo >= 4 > anx else "temeroso")
    name, txt = ATTACH_STYLES[style]
    scales = [
        S("ansiedad", "Ansiedad de apego", anx, 1, 7, low="Tranquilo", high="Ansioso", good="low",
          desc="Miedo al abandono y necesidad de confirmación."),
        S("evitacion", "Evitación de la intimidad", avo, 1, 7, low="Cercano", high="Distante", good="low",
          desc="Incomodidad con la cercanía y con depender de alguien."),
    ]
    summary = [f"Estilo {name.lower()}: {txt}"]
    if 3.5 <= anx <= 4.5 or 3.5 <= avo <= 4.5:
        summary.append("Estás cerca de la frontera entre estilos: tómalo como una tendencia, no como una etiqueta.")
    top_anx = sorted((it for it in items if it["dim"] == "ansiedad"), key=lambda it: -_likert_v(A, it, 1, 7))[:2]
    top_avo = sorted((it for it in items if it["dim"] == "evitacion"), key=lambda it: -_likert_v(A, it, 1, 7))[:2]
    summary.append("Lo que más pesa en tu ansiedad: " + " / ".join(f"«{it['text']}»" for it in top_anx if not it.get("rev"))
                   if any(not it.get("rev") for it in top_anx) else "")
    summary.append("El apego no es un destino: cambia con relaciones seguras y con trabajo personal. Saber tu tendencia te deja "
                   "reconocerla cuando aparece.")
    compact = (f"Apego adulto (ECR-R, 1-7): ansiedad {fmt(anx)}, evitación {fmt(avo)} → estilo {name.lower()}.")
    return result(f"Estilo de apego {name.lower()}: {txt}", summary, scales,
                  data={"anxiety": round(anx, 2), "avoidance": round(avo, 2), "style": style, "profile_style": ATTACH_TO_PROFILE[style]},
                  flags=quality_flags(defn, A), notable=extremes(defn, A), compact=compact)


DARK_META = {
    "maquiavelismo": ("Maquiavelismo", False, "usas la estrategia y la manipulación para conseguir lo que quieres", "juegas limpio incluso cuando te convendría no hacerlo"),
    "psicopatia": ("Frialdad", True, "te afecta poco el daño que causas y actúas con frialdad", "sientes el impacto de tus actos en los demás"),
    "narcisismo": ("Narcisismo", False, "necesitas admiración, atención y estatus", "no necesitas que te miren para sentirte bien"),
}


def score_lado_oscuro(defn: dict, A: dict) -> dict:
    items = items_of(defn, "main")
    vals: dict[str, list[int]] = defaultdict(list)
    for it in items:
        vals[it["dim"]].append(A[it["id"]])
    means = {k: mean(v) for k, v in vals.items()}
    scales = [S(k, DARK_META[k][0], means[k], 1, 7, low="Nada", high="Mucho", good="low", desc=DARK_META[k][2][:1].upper() + DARK_META[k][2][1:] + ".")
              for k in ["maquiavelismo", "psicopatia", "narcisismo"]]
    top = max(means, key=means.get)
    summary = []
    for k in ["maquiavelismo", "psicopatia", "narcisismo"]:
        lab, fem, hi, lo = DARK_META[k]
        p = pct_of(means[k], 1, 7)
        summary.append(f"{lab} {bandg(p, fem)}: {hi if p >= 60 else lo if p < 40 else 'asoma según la situación'}.")
    flags = []
    if max(means.values()) < 2:
        headline = "Puntuaciones casi nulas en todo. Puede que sea así… o que hayas respondido para quedar bien, incluso ante ti mismo."
        flags.append({"level": "info", "text": "Casi todo el mundo tiene algo de estos rasgos. Unas puntuaciones tan bajas suelen indicar "
                                               "deseabilidad social. Si quieres un resultado útil, repítela siendo más crudo contigo."})
    else:
        lab, fem, hi, _ = DARK_META[top]
        art = "la" if fem else "el"
        headline = f"Tu lado oscuro dominante es {art} {lab.lower()}: {hi}." if pct_of(means[top], 1, 7) >= 40 else \
            f"Tu lado oscuro es discreto; el rasgo que más asoma es {art} {lab.lower()}."
    summary.append("Estos rasgos no son buenos ni malos en sí: un poco de narcisismo da seguridad y un poco de maquiavelismo ayuda a negociar. "
                   "El problema es cuando deciden por ti sin que te des cuenta.")
    compact = "Tríada oscura (Dirty Dozen, 1-7): " + ", ".join(f"{DARK_META[k][0]} {fmt(means[k])}" for k in means) + "."
    return result(headline, summary, scales, data={"means": {k: round(v, 2) for k, v in means.items()}},
                  flags=flags + quality_flags(defn, A), notable=extremes(defn, A), compact=compact)


SCS_META = {
    "amabilidad": ("Amabilidad contigo", False), "autojuicio": ("Autocrítica dura", True),
    "humanidad": ("Humanidad compartida", False), "aislamiento": ("Aislamiento", True),
    "atencion": ("Perspectiva serena", False), "sobreidentificacion": ("Quedarte atrapado", True),
}


def score_autoestima(defn: dict, A: dict) -> dict:
    rses = sum((A[it["id"]] - 1) if not it["rev"] else (4 - A[it["id"]]) for it in items_of(defn, "rses"))
    sc_items = items_of(defn, "scs")
    sub: dict[str, list[int]] = defaultdict(list)
    tot = []
    for it in sc_items:
        v = A[it["id"]]
        sub[it["dim"]].append(v)
        tot.append(6 - v if SCS_META[it["dim"]][1] else v)
    scs = mean(tot)
    rband = "baja" if rses < 15 else "alta" if rses > 25 else "normal"
    sband = "baja" if scs < 2.5 else "alta" if scs > 3.5 else "moderada"
    scales = [
        S("rosenberg", "Autoestima", rses, 0, 30, display=f"{int(rses)}/30", band=rband, low="Baja", high="Alta",
          desc="Cuánto te valoras en conjunto. Entre 15 y 25 es el rango habitual."),
        S("autocompasion", "Autocompasión", scs, 1, 5, band=sband, low="Dura", high="Amable",
          desc="Cómo te tratas cuando fallas o sufres."),
    ] + [S(k, SCS_META[k][0], mean(sub[k]), 1, 5, group="autocompasion", low="Poco", high="Mucho",
           good="low" if SCS_META[k][1] else "high") for k in SCS_META]
    if rses >= 20 and scs < 2.75:
        headline = "Te valoras, pero con condiciones: cuando fallas, te tratas con mucha dureza."
        extra = "Es una autoestima que depende del rendimiento: sube cuando las cosas salen y se hunde cuando no. Es frágil justo cuando más la necesitas."
    elif rses < 15 and scs < 2.75:
        headline = "Te valoras poco y además te castigas cuando fallas."
        extra = "Es la combinación que más alimenta el desánimo. Aprender a hablarte como le hablarías a un amigo es el punto de partida más eficaz."
    elif rses < 15:
        headline = "No te tienes en gran estima, pero cuando fallas te tratas con cierta amabilidad."
        extra = "Es una buena base para reconstruir la imagen que tienes de ti."
    elif rses >= 20 and scs >= 3.5:
        headline = "Te valoras y te tratas bien cuando fallas: la combinación más sana."
        extra = "Ojo con que no se convierta en excusa para no exigirte: la autocompasión funciona cuando va con responsabilidad."
    else:
        headline = f"Autoestima {rband} y autocompasión {sband}."
        extra = ""
    summary = [extra]
    hard = mean(sub["autojuicio"])
    if hard >= 3.5:
        summary.append("Tu voz interior es especialmente dura con tus defectos. Esa crítica no te hace mejorar: suele llevar a evitar lo que podría salir mal.")
    if mean(sub["sobreidentificacion"]) >= 3.5:
        summary.append("Cuando algo va mal te quedas atrapado dándole vueltas: el problema ocupa todo el plano.")
    compact = f"Autoestima de Rosenberg {int(rses)}/30 ({rband}); autocompasión SCS-SF {fmt(scs)}/5 ({sband}); " + \
              ", ".join(f"{SCS_META[k][0].lower()} {fmt(mean(sub[k]))}" for k in SCS_META) + "."
    return result(headline, summary, scales, data={"rses": rses, "scs": round(scs, 2)},
                  flags=quality_flags(defn, A), notable=extremes(defn, A), compact=compact)


def score_emociones(defn: dict, A: dict) -> dict:
    items = items_of(defn, "main")
    vals: dict[str, list[int]] = defaultdict(list)
    for it in items:
        vals[it["dim"]].append(A[it["id"]])
    re_, su = mean(vals["reevaluacion"]), mean(vals["supresion"])
    scales = [
        S("reevaluacion", "Reevaluación", re_, 1, 7, ref=pct_of(4.6, 1, 7), low="Poco", high="Mucho",
          desc="Cambiar cómo interpretas lo que pasa para sentirte distinto."),
        S("supresion", "Supresión", su, 1, 7, ref=pct_of(3.4, 1, 7), low="Poco", high="Mucho", good="low",
          desc="Evitar que se note lo que sientes."),
    ]
    if re_ >= 4.5 and su < 4:
        headline = "Gestionas lo que sientes reinterpretando la situación: la estrategia que mejor funciona a largo plazo."
    elif su >= 4.5 and re_ < 4.5:
        headline = "Tu forma principal de gestionar lo que sientes es que no se note. Funciona en el momento, pero cuesta caro."
    elif su >= 4.5 and re_ >= 4.5:
        headline = "Combinas las dos estrategias: reinterpretas, pero también tapas lo que sientes."
    elif re_ < 3.5 and su < 3.5:
        headline = "Apenas usas ninguna de las dos estrategias: o expresas lo que sientes tal cual, o no lo gestionas."
    else:
        headline = "Usas las dos estrategias con moderación."
    summary = [
        "La reevaluación (darle otra lectura a lo que pasa) se asocia con más emociones positivas y mejores relaciones.",
        "La supresión (que no se note) reduce lo que muestras, pero no lo que sientes: el cuerpo se activa igual y los demás te perciben más distante."
        if su >= 4 else "Suprimes poco: lo que sientes tiende a verse, para bien y para mal.",
        "Referencia aproximada: la media en población general ronda 4,6 en reevaluación y 3,4 en supresión (algo más alta en hombres).",
    ]
    compact = f"Regulación emocional (ERQ, 1-7): reevaluación {fmt(re_)}, supresión {fmt(su)}."
    return result(headline, summary, scales, flags=quality_flags(defn, A), notable=extremes(defn, A), compact=compact)


def score_voluntad(defn: dict, A: dict) -> dict:
    g = items_of(defn, "grit")
    ci = mean(_likert_v(A, it, 1, 5) for it in g if it["dim"] == "constancia")
    pe = mean(_likert_v(A, it, 1, 5) for it in g if it["dim"] == "esfuerzo")
    grit = mean(_likert_v(A, it, 1, 5) for it in g)
    sc = mean(_likert_v(A, it, 1, 5) for it in items_of(defn, "bscs"))
    m = items_of(defn, "mind")
    mi = 7 - mean(A[it["id"]] for it in m if it["dim"] == "inteligencia")
    mp = 7 - mean(A[it["id"]] for it in m if it["dim"] == "personalidad")

    def mband(x: float) -> str:
        return "fija" if x <= 3 else "de crecimiento" if x >= 4 else "mixta"

    scales = [
        S("grit", "Determinación", grit, 1, 5, low="Baja", high="Alta", desc="Pasión y perseverancia en metas largas."),
        S("constancia", "Constancia de interés", ci, 1, 5, group="grit", low="Cambias de meta", high="Mantienes el rumbo"),
        S("esfuerzo", "Perseverancia del esfuerzo", pe, 1, 5, group="grit", low="A rachas", high="Incansable"),
        S("autocontrol", "Autocontrol", sc, 1, 5, low="Impulsivo", high="Férreo", desc="Resistir tentaciones y sostener lo que toca."),
        S("mente_int", "Inteligencia cambiable", mi, 1, 6, band=f"mentalidad {mband(mi)}", low="Fija", high="Crecimiento"),
        S("mente_pers", "Personalidad cambiable", mp, 1, 6, band=f"mentalidad {mband(mp)}", low="Fija", high="Crecimiento"),
    ]
    if pe - ci >= 0.8:
        headline = "Mucho esfuerzo, poco foco: trabajas duro, pero cambias de meta antes de llegar."
    elif ci - pe >= 0.8:
        headline = "Mantienes el rumbo, pero el esfuerzo te va a rachas."
    else:
        headline = f"Determinación {bandg(pct_of(grit, 1, 5), True)} y autocontrol {band5(pct_of(sc, 1, 5))}."
    summary = [
        f"Constancia de interés {fmt(ci)}/5 y perseverancia {fmt(pe)}/5. "
        + ("La constancia es tu punto flojo: las ideas nuevas te sacan de las anteriores." if ci < 3 else
           "Te cuesta poco mantener una misma meta durante meses." if ci >= 3.8 else ""),
        f"Autocontrol {band5(pct_of(sc, 1, 5))} ({fmt(sc)}/5)."
        + (" Las tentaciones y los impulsos ganan con frecuencia." if sc < 2.8 else ""),
        f"Crees que la inteligencia {'se puede' if mi >= 4 else 'no se puede' if mi <= 3 else 'solo en parte se puede'} cambiar mucho y que la "
        f"personalidad {'sí' if mp >= 4 else 'no' if mp <= 3 else 'solo en parte'}.",
    ]
    if mp <= 3:
        summary.append("Para alguien que usa Horaculo para cambiar, creer que la forma de ser es fija es un freno: la investigación muestra "
                       "que los rasgos sí cambian con los años y con práctica deliberada.")
    compact = (f"Determinación Grit-S {fmt(grit)}/5 (constancia de interés {fmt(ci)}, perseverancia {fmt(pe)}); autocontrol BSCS {fmt(sc)}/5; "
               f"mentalidad sobre inteligencia {fmt(mi)}/6 ({mband(mi)}), sobre personalidad {fmt(mp)}/6 ({mband(mp)}).")
    return result(headline, summary, scales, flags=quality_flags(defn, A), notable=extremes(defn, A), compact=compact)


START_LABEL = {"antes6": "antes de las 6", "6a7": "entre las 6 y las 7", "7a8": "entre las 7 y las 8", "8a9": "entre las 8 y las 9",
               "9a10": "entre las 9 y las 10", "despues10": "después de las 10", "turnos": "a turnos", "no": "sin horario de trabajo"}


def score_cronotipo(defn: dict, A: dict) -> dict:
    total = sum(A[f"t{i}"] for i in range(1, 6))
    if total <= 7:
        kind, short = "claramente de noche", "un búho"
    elif total <= 11:
        kind, short = "más bien de noche", "un búho"
    elif total <= 17:
        kind, short = "intermedio", "ni búho ni alondra"
    elif total <= 21:
        kind, short = "más bien de mañana", "una alondra"
    else:
        kind, short = "claramente de mañana", "una alondra"
    start, wk, free = A["h1"], A["h2"], A["h3"]
    rec = free - wk
    mismatch = None
    if total <= 11 and start in ("antes6", "6a7", "7a8"):
        mismatch = "fuerte"
    elif total <= 14 and start in ("antes6", "6a7"):
        mismatch = "moderado"
    elif total >= 18 and start in ("despues10",):
        mismatch = "leve"
    scales = [
        S("matutinidad", "Matutinidad", total, 4, 25, display=f"{int(total)}/25", band=kind, low="Búho", high="Alondra"),
        S("sueno", "Sueño en días de trabajo", wk, 4, 10, display=f"{fmt(wk)} h", band="corto" if wk < 6.5 else "suficiente" if wk < 9 else "largo",
          low="4 h", high="10 h", ref=pct_of(7.5, 4, 10)),
        S("recuperacion", "Sueño extra en días libres", rec, -2, 4, display=f"{'+' if rec >= 0 else ''}{fmt(rec)} h",
          band="deuda de sueño" if rec >= 1.5 else "equilibrado" if rec >= -0.5 else "duermes menos en libres", low="−2 h", high="+4 h", good="low"),
    ]
    headline = f"No eres {short} (tipo {kind})" if short.startswith("ni ") else f"Eres {short} ({kind})"
    headline += {"fuerte": ", y tu horario va directamente contra tu reloj.", "moderado": ", con un horario que te obliga a madrugar más de lo natural.",
                 "leve": ", con un horario algo tardío para ti."}.get(mismatch, ".")
    when = ("Ahora mismo no trabajas." if start == "no" else "Trabajas a turnos." if start == "turnos"
            else f"Empiezas a trabajar {START_LABEL.get(start, start)}.")
    summary = [f"{when} Duermes {fmt(wk)} h en días de trabajo y {fmt(free)} h en días libres."]
    if mismatch == "fuerte":
        summary.append("Vivir con un horario de alondra siendo búho tiene nombre: «jet lag social». Se asocia con más cansancio, peor humor, "
                       "más consumo de estimulantes y peores decisiones a primera hora. No es falta de voluntad: es biología.")
    if rec >= 1.5:
        summary.append(f"En días libres duermes {fmt(rec)} h más: tu cuerpo está cobrando una deuda de sueño de la semana.")
    if wk < 6.5:
        summary.append("Dormir menos de 6,5 h de forma habitual afecta a la concentración, el autocontrol y el estado de ánimo.")
    if total <= 11:
        summary.append("Tu mejor momento para tareas que exigen cabeza es la tarde-noche; si puedes, deja para entonces lo creativo o difícil.")
    elif total >= 18:
        summary.append("Tu mejor momento es la mañana: protégela para lo importante y deja lo rutinario para la tarde.")
    compact = (f"Cronotipo (rMEQ) {int(total)}/25: {kind}. Empieza a trabajar {START_LABEL.get(start, start)}; duerme {fmt(wk)} h en días "
               f"laborables y {fmt(free)} h en libres" + (f"; desajuste {mismatch} entre reloj interno y horario" if mismatch else "") + ".")
    return result(headline, summary, scales, data={"total": total, "kind": kind, "mismatch": mismatch}, compact=compact)


# ------------------------------------------------------------------ Estado actual
def score_termometro(defn: dict, A: dict) -> dict:
    sw = sum(A[it["id"]] for it in items_of(defn, "swls"))
    who = sum(A[it["id"]] for it in items_of(defn, "who5")) * 4
    pss = sum(_likert_v(A, it, 0, 4) for it in items_of(defn, "pss"))
    uc = sum(A[it["id"]] for it in items_of(defn, "ucla"))
    sw_band = ("muy satisfecho" if sw >= 31 else "satisfecho" if sw >= 26 else "algo satisfecho" if sw >= 21 else "neutral" if sw == 20
               else "algo insatisfecho" if sw >= 15 else "insatisfecho" if sw >= 10 else "muy insatisfecho")
    who_band = "muy bajo" if who <= 28 else "bajo" if who <= 50 else "bueno" if who < 76 else "muy bueno"
    pss_band = "bajo" if pss <= 13 else "moderado" if pss <= 26 else "alto"
    uc_band = "poca soledad" if uc <= 5 else "soledad frecuente"
    scales = [
        S("satisfaccion", "Satisfacción con la vida", sw, 5, 35, display=f"{int(sw)}/35", band=sw_band, low="Insatisfecho", high="Satisfecho"),
        S("bienestar", "Bienestar (2 semanas)", who, 0, 100, display=f"{int(who)}/100", band=who_band, low="Bajo", high="Alto"),
        S("estres", "Estrés percibido (mes)", pss, 0, 40, display=f"{int(pss)}/40", band=pss_band, low="Tranquilo", high="Estresado", good="low"),
        S("soledad", "Soledad", uc, 3, 9, display=f"{int(uc)}/9", band=uc_band, low="Acompañado", high="Solo", good="low"),
    ]
    headline = f"{cap(sw_band)} con tu vida, con bienestar {who_band} y estrés {pss_band}" + (" y soledad frecuente." if uc >= 6 else ".")
    summary = []
    if sw >= 26 and who <= 50:
        summary.append("Valoras tu vida en conjunto, pero las últimas semanas no han sido buenas: el problema parece del momento, no de fondo.")
    if sw < 20 and who > 60:
        summary.append("El día a día va razonablemente, pero la vida en conjunto no se parece a la que quieres: es un problema de dirección más que de ánimo.")
    if pss >= 20:
        summary.append("El estrés que describes no viene solo de tener mucho que hacer, sino de sentir que no controlas lo importante.")
    if uc >= 6:
        summary.append("La soledad frecuente pesa tanto en la salud como otros factores de riesgo conocidos. Vale la pena tratarla como un objetivo, no como un detalle.")
    flags = []
    if who <= 28:
        flags.append({"level": "care", "text": "Tu bienestar de las dos últimas semanas sale muy bajo. No es un diagnóstico, pero es una señal para "
                                               "cuidarte: si se mantiene o te pesa, habla con tu médico de cabecera o con un psicólogo."})
    elif pss >= 27:
        flags.append({"level": "care", "text": "Tu nivel de estrés del último mes es alto. Si dura semanas, conviene bajar carga o pedir ayuda: "
                                               "el estrés sostenido pasa factura al sueño, al cuerpo y a las decisiones."})
    compact = (f"Termómetro: satisfacción con la vida SWLS {int(sw)}/35 ({sw_band}); bienestar WHO-5 {int(who)}/100 ({who_band}); "
               f"estrés PSS-10 {int(pss)}/40 ({pss_band}); soledad UCLA-3 {int(uc)}/9 ({uc_band}).")
    return result(headline, summary, scales, flags=flags + quality_flags(defn, A), notable=extremes(defn, A, 6), compact=compact)


def score_rueda(defn: dict, A: dict) -> dict:
    rows = []
    for it in items_of(defn, "main"):
        v = A[it["id"]]
        gap = v["imp"] - v["sat"]
        rows.append({"key": it["id"], "label": it["text"], "category": it.get("category"), "sat": v["sat"], "imp": v["imp"],
                     "gap": gap, "priority": round(max(0, gap) * v["imp"] / 10, 2)})
    avg = mean(r["sat"] for r in rows)
    best = max(rows, key=lambda r: (r["sat"], r["imp"]))
    worst = max(rows, key=lambda r: (r["priority"], r["gap"]))
    pri = [r for r in sorted(rows, key=lambda r: -r["priority"]) if r["priority"] > 0][:3]
    scales = [S(r["key"], r["label"], r["sat"], 0, 10, display=f"{r['sat']}/10 · importa {r['imp']}",
                band="brecha grande" if r["gap"] >= 4 else "brecha" if r["gap"] >= 2 else "en equilibrio" if r["gap"] >= -1 else "por encima de lo que te importa",
                ref=r["imp"] * 10, group="area") for r in sorted(rows, key=lambda r: -r["priority"])]
    if worst["priority"] > 0:
        headline = (f"Tu mayor brecha: {worst['label'].lower()} (te importa {worst['imp']}, estás en {worst['sat']}). "
                    f"Tu punto fuerte: {best['label'].lower()}.")
    else:
        headline = f"No hay brechas grandes: tu satisfacción está a la altura de lo que te importa. Punto fuerte: {best['label'].lower()}."
    summary = [f"Satisfacción media: {fmt(avg)}/10."]
    if pri:
        summary.append("Donde más se notaría mejorar: " + ", ".join(f"{r['label'].lower()} (estás en {r['sat']}, te importa {r['imp']})" for r in pri) + ".")
    if sum(1 for r in rows if r["imp"] >= 8) >= 10:
        summary.append("Casi todo te parece muy importante. Si todo es prioritario, nada lo es: prueba a elegir solo tres áreas este trimestre.")
    low = [r for r in rows if r["sat"] <= 3]
    if low:
        summary.append("Áreas en rojo (3 o menos): " + ", ".join(r["label"].lower() for r in low) + ".")
    compact = "Rueda de la vida (satisfacción/importancia de 0 a 10): " + "; ".join(f"{r['label']} {r['sat']}/{r['imp']}" for r in rows) + "."
    return result(headline, summary, scales, data={"areas": rows, "avg": round(avg, 2)}, compact=compact)


# ------------------------------------------------------------------ Juegos de decisión
HL_LABELS = {0: "muy amante del riesgo", 1: "muy amante del riesgo", 2: "amante del riesgo", 3: "algo amante del riesgo",
             4: "neutral al riesgo", 5: "algo averso al riesgo", 6: "averso al riesgo", 7: "muy averso al riesgo",
             8: "extremadamente averso al riesgo", 9: "extremadamente averso al riesgo", 10: "extremadamente averso al riesgo"}


def _switch_consistent(choices: list[str]) -> bool:
    """True si una lista de 'a'/'b' cambia de a → b como mucho una vez."""
    seen_b = False
    for c in choices:
        if c == "b":
            seen_b = True
        elif seen_b:
            return False
    return True


def score_riesgo(defn: dict, A: dict) -> dict:
    hl = [A[r["id"]] for r in items_of(defn, "loteria")]
    safe = hl.count("a")
    hl_ok = _switch_consistent(hl) and hl[-1] == "b"
    loss_rows = items_of(defn, "perdidas")
    acc = [r["loss"] for r in loss_rows if A[r["id"]] == "a"]
    rej = [r["loss"] for r in loss_rows if A[r["id"]] == "b"]
    loss_ok = not acc or not rej or max(acc) < min(rej)
    if not acc:
        lam, lam_txt = 3.4, "más de 3"
    elif not rej:
        lam, lam_txt = 0.8, "menos de 0,9"
    else:
        lam = 60 / ((max(a for a in acc if a < min(rej)) + min(rej)) / 2) if any(a < min(rej) for a in acc) else 60 / min(rej)
        lam_txt = fmt(lam)
    lam_band = ("te pesan más las ganancias" if lam < 1 else "baja" if lam < 1.5 else "típica" if lam <= 2.5 else "alta")
    u1, u2 = A["u1"], A["u2"]
    amb = sum(0.5 if u == "a" else -0.5 if u == "b" else 0 for u in (u1, u2))
    amb_band = "evitas lo desconocido" if amb >= 0.75 else "te atrae lo desconocido" if amb <= -0.75 else "neutral ante lo desconocido"
    ss_items = items_of(defn, "sensaciones")
    ss = mean(A[it["id"]] for it in ss_items)
    scales = [
        S("aversion_riesgo", "Aversión al riesgo", safe, 0, 10, display=f"{safe} de 10 seguras", band=HL_LABELS[safe],
          low="Arriesgado", high="Prudente", ref=60, desc="Cuántas veces elegiste la lotería segura. Ser neutral al riesgo son 4."),
        S("aversion_perdida", "Aversión a la pérdida", lam, 0.5, 4, display=f"×{lam_txt}", band=lam_band, low="Las pérdidas no pesan",
          high="Las pérdidas duelen mucho", ref=pct_of(2, 0.5, 4), desc="Cuántas veces más duele perder que alegra ganar. La media ronda ×2."),
        S("ambiguedad", "Aversión a la ambigüedad", amb, -1, 1, display={1: "Alta", 0.5: "Algo", 0: "Neutral", -0.5: "Negativa", -1: "Muy negativa"}.get(amb, fmt(amb)),
          band=amb_band, low="Te atrae", high="La evitas", ref=pct_of(0.6, -1, 1), desc="Preferir riesgos conocidos a probabilidades desconocidas."),
        S("sensaciones", "Búsqueda de sensaciones", ss, 1, 5, low="Tranquilo", high="Intenso", desc="Apetito por experiencias nuevas, intensas y arriesgadas."),
    ]
    headline = f"Con el dinero eres {HL_LABELS[safe]}" + (f", y perder te duele {lam_txt} veces lo que te alegra ganar." if acc and rej else ".")
    if not acc:
        headline = f"Con el dinero eres {HL_LABELS[safe]} y rechazaste todas las apuestas con pérdida: perder te duele más del triple que ganar."
    summary = []
    if ss >= 3.5 and safe >= 6:
        summary.append("Te atraen las sensaciones fuertes, pero con el dinero eres conservador: el riesgo que buscas es de experiencias, no financiero.")
    if ss < 2.5 and safe <= 3:
        summary.append("No buscas emociones fuertes en tu vida, pero con el dinero arriesgas más que la mayoría: ojo con ese contraste.")
    if amb >= 0.75:
        summary.append("Prefieres un riesgo conocido a uno desconocido aunque las probabilidades sean las mismas. En la vida real eso empuja a "
                       "quedarse en lo de siempre aunque lo nuevo sea igual de bueno.")
    if lam > 2.5:
        summary.append("Las pérdidas te pesan mucho: tenderás a rechazar oportunidades con riesgo moderado y a aguantar demasiado en lo que va mal para no «realizar» la pérdida.")
    elif lam < 1.2 and acc:
        summary.append("Las pérdidas apenas te frenan: es una ventaja para emprender, pero un peligro si no pones límites.")
    flags = []
    if not hl_ok:
        flags.append({"level": "info", "text": "En las loterías cambiaste de opción más de una vez o elegiste A en la última fila (donde B gana seguro). "
                                               "Puede que no se entendiera bien; el resultado de esa parte es orientativo."})
    if not loss_ok:
        flags.append({"level": "info", "text": "Aceptaste una apuesta con más pérdida y rechazaste otra con menos. El cálculo de aversión a la pérdida es aproximado."})
    compact = (f"Riesgo: {safe}/10 loterías seguras en Holt-Laury ({HL_LABELS[safe]}); aversión a la pérdida λ≈{lam_txt} ({lam_band}); "
               f"ambigüedad: {amb_band}; búsqueda de sensaciones BSSS {fmt(ss)}/5.")
    return result(headline, summary, scales, data={"safe": safe, "lambda": round(lam, 2), "ambiguity": amb},
                  flags=flags, notable=[f"Urna roja: {u1}, urna negra: {u2}", f"Apuestas aceptadas con pérdida de: {acc or 'ninguna'}"],
                  compact=compact)


def _patience_point(choices: list[str], xs: list[int]) -> tuple[int, float | None]:
    n_a = choices.count("a")
    if n_a == 0:
        return 0, 100.0
    if n_a >= len(xs):
        return n_a, None
    return n_a, (xs[n_a - 1] + xs[n_a]) / 2


def score_paciencia(defn: dict, A: dict) -> dict:
    xs = defs.PATIENCE_X
    now = [A[r["id"]] for r in items_of(defn, "ahora")]
    fut = [A[r["id"]] for r in items_of(defn, "futuro")]
    n_now, x_now = _patience_point(now, xs)
    n_fut, x_fut = _patience_point(fut, xs)
    prem = (x_now - 100) if x_now is not None else None
    prem_f = (x_fut - 100) if x_fut is not None else None
    annual = ((x_now / 100) ** 4 - 1) * 100 if x_now is not None else None
    bias = n_now - n_fut
    pband = lambda n: ("muy paciente" if n <= 1 else "paciente" if n <= 3 else "media" if n <= 6 else "impaciente" if n <= 8 else "muy impaciente")  # noqa: E731
    scales = [
        S("paciencia", "Paciencia (empezar hoy)", 10 - n_now, 0, 10, display=(f"+{fmt(prem, 0)} % para esperar" if prem is not None else "más del +100 %"),
          band=pband(n_now), low="Lo quiero ya", high="Puedo esperar"),
        S("paciencia_futuro", "Paciencia (todo en el futuro)", 10 - n_fut, 0, 10,
          display=(f"+{fmt(prem_f, 0)} % para esperar" if prem_f is not None else "más del +100 %"), band=pband(n_fut), low="Lo quiero ya", high="Puedo esperar"),
        S("sesgo_presente", "Sesgo del presente", bias, -5, 5, display=("Ninguno" if bias == 0 else f"{'+' if bias > 0 else ''}{bias} filas"),
          band="fuerte" if bias >= 3 else "moderado" if bias >= 1 else "ninguno" if bias == 0 else "inverso", low="El futuro pesa más",
          high="El ahora pesa más", good="low"),
    ]
    if prem is None:
        headline = "Ni por el doble de dinero esperarías 3 meses: para ti, lo de ahora vale muchísimo más que lo de después."
    elif prem <= 0:
        headline = "Esperarías 3 meses aunque no te pagaran más: tu yo futuro te importa tanto como el de hoy."
    else:
        headline = f"Para esperar 3 meses necesitas que te paguen al menos un {fmt(prem, 0)} % más."
    if bias >= 2 and prem_f is not None:
        headline += f" Pero si la espera empieza dentro de un año, te basta con un {fmt(prem_f, 0)} %: el «ahora» te pesa mucho más que el futuro."
    summary = []
    if annual is not None and annual > 20:
        summary.append(f"Eso equivale a exigir un interés anual de alrededor del {fmt(min(annual, 999), 0)} %. Casi ninguna inversión rinde eso: "
                       "tu yo de ahora le cobra un peaje enorme a tu yo futuro.")
    if bias >= 1:
        summary.append("El sesgo del presente es lo que hace que los planes para «el lunes» parezcan fáciles y el lunes cueste tanto. "
                       "Predice procrastinación y abandono de proyectos largos. Antídoto: decidir por adelantado y quitarte opciones (compromisos, automatismos).")
    elif bias == 0:
        summary.append("Eres coherente en el tiempo: lo que decides para el futuro lo mantendrías al llegar. Eso facilita cumplir planes.")
    flags = []
    if not _switch_consistent(now) or not _switch_consistent(fut):
        flags.append({"level": "info", "text": "Cambiaste de opción más de una vez en una de las listas; el resultado es aproximado."})
    compact = (f"Descuento temporal: pide +{fmt(prem, 0) if prem is not None else '>100'} % para esperar 3 meses empezando hoy y "
               f"+{fmt(prem_f, 0) if prem_f is not None else '>100'} % si la espera es de 12 a 15 meses; sesgo del presente {bias:+d} filas.")
    return result(headline, summary, scales, data={"n_now": n_now, "n_future": n_fut, "x_now": x_now, "x_future": x_fut},
                  flags=flags, compact=compact)


def score_confianza(defn: dict, A: dict) -> dict:
    d, o, mao, send, exp, ret, pg, pun = (A[f"j{i}"] for i in range(1, 9))
    r_ratio, e_ratio = ret / 150, exp / 300
    scales = [
        S("altruismo", "Altruismo (dictador)", d, 0, 100, display=f"{fmt(d, 0)} €", ref=28, low="Nada", high="Todo"),
        S("oferta", "Oferta justa (ultimátum)", o, 0, 100, display=f"{fmt(o, 0)} €", ref=42, low="Nada", high="Todo"),
        S("exigencia", "Exigencia de justicia", mao, 0, 100, display=f"mín. {fmt(mao, 0)} €", ref=25, low="Aceptas todo", high="Exiges mucho"),
        S("confianza", "Confianza", send, 0, 100, display=f"{fmt(send, 0)} €", ref=50, low="Desconfiado", high="Confiado"),
        S("expectativa", "Lo que esperas de los demás", exp, 0, 300, display=f"{fmt(exp, 0)} de 300 €", ref=37, low="Nada", high="Mucho"),
        S("reciprocidad", "Reciprocidad", ret, 0, 150, display=f"{fmt(ret, 0)} de 150 €", ref=37, low="Te lo quedas", high="Devuelves"),
        S("cooperacion", "Cooperación", pg, 0, 100, display=f"{fmt(pg, 0)} €", ref=50, low="Gorrón", high="Cooperador"),
        S("castigo", "Castigo al egoísta", pun, 0, 50, display=f"{fmt(pun, 0)} €", low="No es tu guerra", high="Justiciero"),
    ]
    if send >= 60 and r_ratio >= 0.33:
        headline = "Confías y correspondes: juegas a cooperar."
    elif send <= 30 and r_ratio >= 0.33:
        headline = "Desconfías de entrada, pero correspondes cuando confían en ti."
    elif send >= 60 and r_ratio < 0.2:
        headline = "Confías en los demás, pero devuelves poco: esperas de otros lo que tú no das."
    elif send <= 30 and r_ratio < 0.2:
        headline = "Ni confías ni devuelves: juegas a protegerte."
    else:
        headline = "Confianza y reciprocidad en la zona media."
    summary = []
    if e_ratio < r_ratio - 0.15:
        summary.append("Esperas que los demás devuelvan bastante menos de lo que devolverías tú: o te ves más honrado que la media, o desconfías de más.")
    elif e_ratio > r_ratio + 0.15:
        summary.append("Esperas que te devuelvan más de lo que tú devolverías en su lugar.")
    if mao > o:
        summary.append(f"Exiges más de lo que ofreces: aceptarías como mínimo {fmt(mao, 0)} € pero ofrecerías {fmt(o, 0)} €.")
    if mao >= 40:
        summary.append("Rechazarías ofertas injustas aunque pierdas dinero: tu sentido de la justicia pesa más que el beneficio.")
    elif mao == 0:
        summary.append("Aceptarías cualquier oferta: mejor algo que nada. Muy racional… y fácil de explotar.")
    if d == 0:
        summary.append("En el dictador no diste nada: cuando nadie puede reclamarte, vas a lo tuyo (como un tercio de la gente).")
    elif d >= 50:
        summary.append(f"En el dictador diste {fmt(d, 0)} € sin que nadie pudiera obligarte: generosidad muy por encima de lo habitual.")
    if pun >= 20:
        summary.append("Pagas de tu bolsillo por castigar al egoísta: la injusticia te mueve a actuar aunque te cueste.")
    if pg <= 20:
        summary.append("En el bote común pones poco: la lógica fría dice que gana el que no aporta, pero si todos piensan así, todos pierden.")
    summary.append("Las referencias son medias aproximadas de cientos de experimentos con dinero real.")
    compact = (f"Juegos económicos (de 100 €): dictador {fmt(d, 0)}; oferta ultimátum {fmt(o, 0)}; mínimo aceptable {fmt(mao, 0)}; "
               f"confianza enviada {fmt(send, 0)}; espera recibir {fmt(exp, 0)}/300; devuelve {fmt(ret, 0)}/150; bien común {fmt(pg, 0)}; "
               f"gasta {fmt(pun, 0)}/50 en castigar al egoísta.")
    return result(headline, summary, scales, compact=compact)


def score_globo(defn: dict, A: dict) -> dict:
    sec = defn["sections"][0]
    p = sec["params"]
    tr = A[sec["key"]]
    cents = p["cents"]
    ok = [t["pumps"] for t in tr if not t["exploded"]]
    adj = mean(ok) if ok else 0.0
    expl = sum(1 for t in tr if t["exploded"])
    earned = sum(t["pumps"] * cents for t in tr if not t["exploded"]) / 100
    perfect = sum((b - 1) * cents for b in p["breaks"]) / 100
    optimal = sum(32 * cents for b in p["breaks"] if b > 32) / 100
    half = len(tr) // 2
    a1 = [t["pumps"] for t in tr[:half] if not t["exploded"]]
    a2 = [t["pumps"] for t in tr[half:] if not t["exploded"]]
    after_e = [tr[i]["pumps"] for i in range(1, len(tr)) if tr[i - 1]["exploded"]]
    after_c = [tr[i]["pumps"] for i in range(1, len(tr)) if not tr[i - 1]["exploded"]]
    band = ("muy prudente" if adj < 16 else "prudente" if adj < 26 else "equilibrado" if adj <= 38 else "arriesgado" if adj <= 46 else "temerario")
    scales = [
        S("bombeos", "Inflados por globo (sin explotar)", adj, 0, 64, band=band, ref=50, low="Prudente", high="Temerario",
          desc="El óptimo matemático es parar en 32."),
        S("explosiones", "Globos explotados", expl, 0, len(tr), display=f"{expl} de {len(tr)}", low="Ninguno", high="Todos", good="low"),
        S("ganancias", "Ganancias", earned, 0, perfect, display=f"{fmt(earned, 2)} €", low="0 €", high=f"{fmt(perfect, 2)} €",
          ref=pct_of(optimal, 0, perfect), desc="La marca es lo que habrías ganado parando siempre en 32."),
    ]
    headline = f"Inflaste de media {fmt(adj)} veces los globos que cobraste (el óptimo es 32): perfil {band}."
    summary = [f"Ganaste {fmt(earned, 2)} €. Parando siempre en 32 (la mejor estrategia en promedio) habrías ganado {fmt(optimal, 2)} €; "
               f"sabiendo de antemano dónde explotaba cada globo, {fmt(perfect, 2)} €."]
    if after_e and after_c:
        diff = mean(after_c) - mean(after_e)
        if diff >= 4:
            summary.append(f"Después de una explosión inflas de media {fmt(diff)} veces menos: las pérdidas te frenan en seco durante un rato.")
        elif diff <= -4:
            summary.append(f"Después de una explosión inflas {fmt(-diff)} veces MÁS: reaccionas a las pérdidas arriesgando más, como quien quiere recuperarse.")
        else:
            summary.append("Una explosión apenas cambia lo que haces en el siguiente globo: encajas bien las pérdidas.")
    if a1 and a2:
        dd = mean(a2) - mean(a1)
        if abs(dd) >= 4:
            summary.append(f"En la segunda mitad inflaste {fmt(abs(dd))} veces {'más' if dd > 0 else 'menos'} que en la primera: "
                           + ("fuiste cogiendo confianza." if dd > 0 else "te volviste más cauto con la experiencia."))
    summary.append("La mayoría de la gente se queda por debajo del óptimo: el miedo a perder lo ya ganado pesa más que la ganancia esperada.")
    compact = (f"El globo (BART, máx. 64, óptimo 32): {fmt(adj)} inflados de media en globos cobrados, {expl}/{len(tr)} explotados, "
               f"ganó {fmt(earned, 2)} € frente a {fmt(optimal, 2)} € de la estrategia óptima.")
    return result(headline, summary, scales, data={"trials": tr, "adjusted": round(adj, 2)}, compact=compact)


# ------------------------------------------------------------------ Mente en acción
def score_reflexion(defn: dict, A: dict) -> dict:
    items = [it for it in items_of(defn, "main") if "answer" in it]
    correct, lures, notable = 0, 0, []
    for it in items:
        v = A[it["id"]]
        if it["type"] == "text":
            ok, lure = fold(v) == it["answer"], fold(v) == it["lure"]
        else:
            ok, lure = abs(float(v) - it["answer"]) < 1e-9, abs(float(v) - it["lure"]) < 1e-9
        correct += ok
        lures += (not ok) and lure
        notable.append(f"{it['text'][:60]}… → {v} ({'bien' if ok else 'respuesta intuitiva' if lure else 'mal'})")
    n = len(items)
    band = "muy intuitivo" if correct <= 2 else "intuitivo" if correct <= 4 else "reflexivo" if correct == 5 else "muy reflexivo"
    scales = [
        S("reflexion", "Reflexión cognitiva", correct, 0, n, display=f"{correct} de {n}", band=band, ref=45, low="Intuitivo", high="Reflexivo"),
        S("trampas", "Caídas en la respuesta intuitiva", lures, 0, n, display=f"{lures} de {n}", low="Ninguna", high="Todas", good="low"),
    ]
    headline = f"{correct} de {n} correctas: estilo {band}."
    if lures:
        headline += f" En {lures} de tus fallos diste justo la respuesta que «salta» sola."
    summary = [
        "Estas preguntas tienen una respuesta intuitiva que parece correcta y no lo es. Acertar exige desconfiar de la primera idea y comprobarla.",
        "Un estilo reflexivo se asocia con más paciencia y menos sesgos; uno intuitivo, con decisiones rápidas que a veces son brillantes y a veces caras."
        if correct <= 4 else "Tiendes a frenar la primera respuesta y comprobarla. El riesgo opuesto es analizar demasiado cuando hay que decidir rápido.",
    ]
    flags = []
    if A.get("q8") == "casi_todas":
        flags.append({"level": "info", "text": "Conocías casi todas las preguntas, así que el resultado sobrestima tu reflexión."})
    compact = f"Reflexión cognitiva (CRT ampliado): {correct}/{n} correctas, {lures} respuestas intuitivas erróneas; conocía las preguntas: {A.get('q8')}."
    return result(headline, summary, scales, flags=flags, notable=notable, compact=compact)


def score_stroop(defn: dict, A: dict) -> dict:
    sec = defn["sections"][0]
    tr = [t for t in A[sec["key"]] if not t["practice"]]
    for t in tr:
        t["congruent"] = t["word"] == t["ink"]
        t["correct"] = t["resp"] == t["ink"]
    acc = 100 * sum(t["correct"] for t in tr) / len(tr)
    good = lambda c: [t["rt"] for t in tr if t["congruent"] == c and t["correct"] and t["rt"] and 200 <= t["rt"] <= 3000]  # noqa: E731
    rc, ri = good(True), good(False)
    if len(rc) < 4 or len(ri) < 4:
        raise AnswerError("No hay suficientes respuestas válidas para calcular el resultado. Repite la prueba.")
    mc, mi = median(rc), median(ri)
    interf = mi - mc
    err_inc = sum(1 for t in tr if not t["congruent"] and not t["correct"])
    band = ("excelente" if interf < 50 else "bueno" if interf < 100 else "medio" if interf < 170 else "bajo" if interf < 250 else "muy bajo")
    scales = [
        S("interferencia", "Interferencia", interf, 0, 400, display=f"{fmt(interf, 0)} ms", band=f"control {band}", low="0 ms", high="400 ms",
          good="low", desc="Cuánto te frena que la palabra no encaje con el color."),
        S("precision", "Aciertos", acc, 50, 100, display=f"{fmt(acc, 0)} %", low="50 %", high="100 %"),
        S("rapidez", "Tiempo típico (palabras que encajan)", mc, 300, 1500, display=f"{fmt(mc, 0)} ms", low="Rápido", high="Lento", good="low"),
    ]
    headline = f"La palabra te frena {fmt(interf, 0)} ms y aciertas el {fmt(acc, 0)} %: control inhibitorio {band}."
    summary = [f"Con palabras que encajan con su color tardas unos {fmt(mc, 0)} ms; cuando no encajan, {fmt(mi, 0)} ms."]
    if err_inc >= 4:
        summary.append(f"Fallaste {err_inc} veces en las que no encajaban: tiendes a responder antes de frenar el automatismo (impulsividad).")
    if acc >= 97 and interf > 170:
        summary.append("Casi no fallas, pero a costa de frenar mucho: eliges precisión sobre velocidad.")
    summary.append("Los tiempos dependen del dispositivo (pantalla táctil o teclado): compara tus resultados siempre en el mismo.")
    compact = f"Stroop: interferencia {fmt(interf, 0)} ms (control {band}), {fmt(acc, 0)} % de aciertos, {err_inc} errores en ensayos incongruentes."
    return result(headline, summary, scales, data={"congruent": mc, "incongruent": mi}, compact=compact)


def score_memoria(defn: dict, A: dict) -> dict:
    sec = defn["sections"][0]
    tr = A[sec["key"]]
    out = {}
    for mode in ("f", "b"):
        ok = [len(t["seq"]) for t in tr if t["mode"] == mode and (t["resp"] == (t["seq"] if mode == "f" else t["seq"][::-1]))]
        out[mode] = max(ok) if ok else 0
    f, b = out["f"], out["b"]
    fb = "bajo" if f <= 4 else "medio-bajo" if f == 5 else "medio" if f <= 7 else "alto" if f == 8 else "muy alto"
    bb = "bajo" if b <= 3 else "medio-bajo" if b == 4 else "medio" if b <= 6 else "alto" if b == 7 else "muy alto"
    scales = [
        S("directo", "Orden directo", f, 3, 10, display=f"{f} dígitos", band=fb, ref=pct_of(6.5, 3, 10), low="3", high="10"),
        S("inverso", "Orden inverso", b, 2, 9, display=f"{b} dígitos", band=bb, ref=pct_of(5, 2, 9), low="2", high="9"),
    ]
    headline = f"Retienes {f} dígitos en orden y manipulas {b} al revés: memoria de trabajo {fb if f >= b + 1 else bb}."
    summary = ["La media adulta ronda 6-7 dígitos en orden directo y 4-5 en inverso.",
               "El orden inverso mide lo que la mente puede sostener y transformar a la vez: es el que más se relaciona con razonar y planificar."]
    if f - b >= 3:
        summary.append("La distancia entre directo e inverso es grande: almacenas bien, pero manipular información te cuesta más.")
    compact = f"Memoria de dígitos: {f} en orden directo, {b} en inverso."
    return result(headline, summary, scales, compact=compact)


# ------------------------------------------------------------------ Dilemas y escenarios
MORAL_QUAD = {
    ("bajo", "bajo"): ("Moral del sentido común", "no aceptas hacer daño por un bien mayor y tampoco te sientes obligado a sacrificarte por desconocidos."),
    ("alto", "bajo"): ("Pragmático duro", "aceptas el daño si el resultado compensa, pero no te sientes obligado a sacrificarte por desconocidos."),
    ("bajo", "alto"): ("Altruista de principios", "te importa el bien de todos por igual, pero no a cualquier precio: hay líneas que no cruzas."),
    ("alto", "alto"): ("Utilitarista de manual", "lo que cuenta es el resultado total, aunque haya que hacer daño o sacrificarse."),
}


def score_moral(defn: dict, A: dict) -> dict:
    sac = items_of(defn, "sacrificio")
    imp = mean(A[it["id"]] for it in sac if it["kind"] == "impersonal")
    per = mean(A[it["id"]] for it in sac if it["kind"] == "personal")
    ous = items_of(defn, "ous")
    ih = mean(A[it["id"]] for it in ous if it["dim"] == "dano")
    ib = mean(A[it["id"]] for it in ous if it["dim"] == "beneficencia")
    cot = items_of(defn, "cotidianos")
    hon_vals, loy = [], None
    notable = []
    for it in cot:
        opt = next(o for o in it["options"] if o["value"] == A[it["id"]])
        hon_vals.append(opt["hon"])
        if "loy" in opt:
            loy = opt["loy"]
        notable.append(f"{it['text']} → {opt['text']}")
    hon = mean(hon_vals)
    q = MORAL_QUAD[("alto" if ih >= 4 else "bajo", "alto" if ib >= 4 else "bajo")]
    scales = [
        S("sacrificio_impersonal", "Daño a distancia (palanca, vacuna)", imp, 1, 7, low="Nunca", high="Sin dudar"),
        S("sacrificio_personal", "Daño con tus manos (empujar, operar)", per, 1, 7, low="Nunca", high="Sin dudar"),
        S("dano_instrumental", "Daño instrumental (OUS)", ih, 1, 7, low="Inaceptable", high="Aceptable", desc="Aceptar hacer daño para conseguir un bien mayor."),
        S("beneficencia", "Beneficencia imparcial (OUS)", ib, 1, 7, low="Los míos primero", high="Todos por igual",
          desc="Sentirte obligado a promover el bien de todos, incluso a costa tuya."),
        S("honestidad", "Honestidad cotidiana", hon, 0, 3, display=f"{fmt(hon * 100 / 3, 0)} / 100", low="Flexible", high="Íntegro"),
    ]
    headline = f"{q[0]}: {q[1]}"
    summary = []
    gap = imp - per
    if gap >= 1.5:
        summary.append("Aceptas el daño cuando es a distancia, pero no con tus propias manos. Como la mayoría: tus juicios morales "
                       "tienen un fuerte componente emocional, no solo de cálculo.")
    elif per >= 4.5 and gap < 1:
        summary.append("Te da igual la distancia: si las cuentas salen, harías el daño con tus propias manos. Es poco habitual.")
    summary.append(f"Honestidad en situaciones cotidianas: {bandg(hon * 100 / 3, True)} ({fmt(hon * 100 / 3, 0)}/100).")
    if loy is not None:
        summary.append("Entre lealtad y verdad, ganó la lealtad." if loy >= 2 else "Entre lealtad y verdad, ganó la verdad.")
    compact = (f"Moral: daño impersonal {fmt(imp)}/7, personal {fmt(per)}/7; OUS daño instrumental {fmt(ih)}/7, beneficencia imparcial "
               f"{fmt(ib)}/7 ({q[0].lower()}); honestidad cotidiana {fmt(hon * 100 / 3, 0)}/100.")
    return result(headline, summary, scales, data={"ih": round(ih, 2), "ib": round(ib, 2), "quadrant": q[0]},
                  flags=quality_flags(defn, A), notable=notable, compact=compact)


CTX_LABEL = {"trabajo": "en el trabajo", "pareja": "con tu pareja", "amigos": "con amigos", "familia": "con tu familia", "desconocidos": "con desconocidos"}


def score_conflictos(defn: dict, A: dict) -> dict:
    items = items_of(defn, "main")
    counts = Counter(A[it["id"]] for it in items)
    by_ctx: dict[str, Counter] = defaultdict(Counter)
    notable = []
    for it in items:
        st = A[it["id"]]
        by_ctx[it["ctx"]][st] += 1
        notable.append(f"{it['text']} → {next(o['text'] for o in it['options'] if o['value'] == st)}")
    n = len(items)
    x = mean(defs.TK[A[it["id"]]]["x"] for it in items)
    y = mean(defs.TK[A[it["id"]]]["y"] for it in items)
    order = sorted(defs.TK, key=lambda k: -counts.get(k, 0))
    dom, sec = order[0], order[1]
    scales = [S(k, defs.TK[k]["label"], counts.get(k, 0), 0, n, display=f"{counts.get(k, 0)} de {n}", desc=defs.TK[k]["desc"], group="estilo",
                band="dominante" if k == dom else "secundario" if k == sec and counts.get(k, 0) else "poco usado" if counts.get(k, 0) else "no lo usas")
              for k in order]
    scales += [
        S("asertividad", "Asertividad", x, 0, 100, display=str(int(round(x))), low="Te callas", high="Te defiendes", group="eje"),
        S("cooperacion", "Cooperación", y, 0, 100, display=str(int(round(y))), low="Lo tuyo", high="Lo de los dos", group="eje"),
    ]
    headline = f"Tu estilo dominante es {defs.TK[dom]['label'].lower()} ({counts[dom]} de {n}): {defs.TK[dom]['desc'][0].lower()}{defs.TK[dom]['desc'][1:]}"
    summary = []
    if counts.get(sec):
        summary.append(f"Tu segundo recurso es {defs.TK[sec]['label'].lower()} ({counts[sec]} de {n}).")
    for ctx, c in by_ctx.items():
        top = c.most_common(1)[0][0]
        if top != dom and c[top] >= 2:
            summary.append(f"Pero {CTX_LABEL[ctx]} tiendes a {defs.TK[top]['label'].lower()}.")
    if counts.get("evi", 0) >= 4:
        summary.append("Evitas mucho el conflicto. A corto plazo trae paz; a largo, los problemas se enquistan y el malestar sale por otro lado.")
    if counts.get("comp", 0) >= 5:
        summary.append("Compites mucho: ganas discusiones, pero puede costarte relaciones y que la gente deje de contarte cosas.")
    if counts.get("col", 0) >= 7:
        summary.append("Colaboras casi siempre. Ojo: lo que eliges en un cuestionario es lo ideal; el oráculo lo contrastará con cómo cuentas tus conflictos reales.")
    compact = ("Estilos de conflicto (Thomas-Kilmann, 12 escenarios): " + ", ".join(f"{defs.TK[k]['label']} {counts.get(k, 0)}" for k in order)
               + f"; asertividad {int(x)}/100, cooperación {int(y)}/100; por contexto: "
               + "; ".join(f"{ctx}: {defs.TK[c.most_common(1)[0][0]]['label'].lower()}" for ctx, c in by_ctx.items()) + ".")
    return result(headline, summary, scales, data={"x": round(x, 1), "y": round(y, 1), "counts": dict(counts),
                                                   "by_ctx": {k: dict(v) for k, v in by_ctx.items()}},
                  notable=notable, compact=compact)


def score_duelo(defn: dict, A: dict) -> dict:
    items = items_of(defn, "main")
    by_axis: dict[str, list[dict]] = defaultdict(list)
    rts = []
    for it in items:
        v = A[it["id"]]
        row = {"id": it["id"], "axis": it["axis"], "chosen": it[v["c"]], "other": it["b" if v["c"] == "a" else "a"], "c": v["c"], "rt": v["rt"]}
        by_axis[it["axis"]].append(row)
        if v["rt"]:
            rts.append(row)
    scales, axes = [], []
    for ax, (left, right) in defs.DUEL_AXES.items():
        rows = by_axis[ax]
        nb = sum(1 for r in rows if r["c"] == "b")
        score = (2 * nb - len(rows)) / len(rows) * 100
        art = [r["rt"] for r in rows if r["rt"]]
        med = median(art) if art else None
        pole = right if score > 0 else left if score < 0 else "empate"
        axes.append({"axis": ax, "left": left, "right": right, "score": round(score), "rt": med})
        scales.append(S(ax, f"{left} / {right}", score, -100, 100, display=(f"{pole} {int(abs(score))} %" if score else "Empate"),
                        band=("muy claro" if abs(score) == 100 else "claro" if abs(score) >= 50 else "dividido"), low=left, high=right, group="eje"))
    clear = [a for a in axes if abs(a["score"]) == 100]
    if clear:
        a = clear[0]
        pole, other = (a["right"], a["left"]) if a["score"] > 0 else (a["left"], a["right"])
        headline = f"Lo tienes clarísimo: {pole.lower()} antes que {other.lower()}"
        if len(clear) > 1:
            b = clear[1]
            p2, o2 = (b["right"], b["left"]) if b["score"] > 0 else (b["left"], b["right"])
            headline += f", y {p2.lower()} antes que {o2.lower()}"
        headline += "."
    else:
        a = max(axes, key=lambda a: abs(a["score"]))
        pole = a["right"] if a["score"] > 0 else a["left"]
        headline = f"Tu inclinación más marcada: {pole.lower()}. En el resto estás más dividido de lo que crees."
    summary = []
    timed = [a for a in axes if a["rt"]]
    if timed:
        slow = max(timed, key=lambda a: a["rt"])
        fast = min(timed, key=lambda a: a["rt"])
        summary.append(f"Donde más dudas: {slow['left'].lower()} o {slow['right'].lower()} (≈{fmt(slow['rt'] / 1000)} s por duelo). "
                       f"Donde menos: {fast['left'].lower()} o {fast['right'].lower()} (≈{fmt(fast['rt'] / 1000)} s).")
    doubts = sorted(rts, key=lambda r: -r["rt"])[:5]
    if doubts:
        summary.append("Los duelos que más te costaron: " + "; ".join(f"«{r['chosen']}» frente a «{r['other']}»" for r in doubts[:3]) + ".")
    flags = []
    if rts and median(r["rt"] for r in rts) < 600:
        flags.append({"level": "info", "text": "Respondiste extremadamente rápido. Si no leíste los duelos, repítelo con un poco más de calma."})
    compact = ("Esto o aquello (32 duelos): " + "; ".join(
        f"{a['left']}↔{a['right']} {a['score']:+d}" + (f" ({fmt(a['rt'] / 1000)} s)" if a['rt'] else "") for a in axes)
               + ". Más dudas en: " + "; ".join(f"{r['chosen']} vs {r['other']}" for r in doubts[:5]) + ".")
    return result(headline, summary, scales, data={"axes": axes, "doubts": doubts},
                  flags=flags, notable=[f"{r['chosen']} (frente a {r['other']}), {r['rt']} ms" for r in sorted(rts, key=lambda r: -r["rt"])],
                  compact=compact)


def score_open(defn: dict, A: dict) -> dict:
    items = [it for it in items_of(defn, "main")]
    answered = [it for it in items if A.get(it["id"])]
    words = sum(len(re.findall(r"\w+", A[it["id"]])) for it in answered)
    noun = {"y_si": "situaciones", "capitulos": "escenas", "frases": "frases"}.get(defn["id"], "preguntas")
    headline = f"Has respondido {len(answered)} de {len(items)} {noun} ({words} palabras)."
    summary = ["Tus respuestas están en tu diario. El oráculo las analiza como cualquier relato, y además puedes pedirle "
               "una lectura conjunta de esta prueba."]
    if defn["id"] == "frases":
        skipped = [it["text"] for it in items if not A.get(it["id"])]
        if skipped:
            summary.append("Las que saltaste también dicen algo: " + "; ".join(skipped[:6]) + ".")
    compact = f"{defn['name']}: respondió {len(answered)} de {len(items)} {noun}; las respuestas completas están en su diario."
    return result(headline, summary, [], data={"answered": len(answered), "total": len(items), "words": words},
                  notable=[f"{it['text']} → {A[it['id']][:600]}" for it in answered], compact=compact)


def score_subasta(defn: dict, A: dict) -> dict:
    sec = defn["sections"][0]
    alloc = A[sec["key"]]
    names = {lot["id"]: lot["text"] for lot in sec["lots"]}
    order = sorted(alloc, key=lambda k: -alloc[k])
    hhi = sum((v / 100) ** 2 for v in alloc.values())
    scales = [S(k, names[k], alloc[k], 0, 100, display=f"{alloc[k]} monedas", band="tu gran apuesta" if alloc[k] >= 30 else
                "importante" if alloc[k] >= 15 else "algo" if alloc[k] else "renuncias", group="lote") for k in order if alloc[k] > 0]
    top = [k for k in order if alloc[k] > 0][:3]
    headline = f"Pujaste fuerte por {names[top[0]].lower()}" + (f" y {names[top[1]].lower()}" if len(top) > 1 and alloc[top[1]] >= 15 else "") + "."
    summary = []
    summary.append("Lo apostaste casi todo a pocas cartas: sabes lo que quieres (o no soportas repartir)." if hhi >= 0.3 else
                   "Repartiste mucho: quieres un poco de todo, y eso en la vida real se paga en foco." if hhi <= 0.12 else
                   "Repartiste con cierto criterio entre varias prioridades.")
    ext = sum(alloc.get(k, 0) for k in ("riqueza", "fama", "poder"))
    rel = sum(alloc.get(k, 0) for k in ("amor", "familia", "amistad"))
    if ext >= 40:
        summary.append(f"{ext} de tus 100 monedas van a cosas externas (dinero, fama, poder).")
    if rel >= 50:
        summary.append(f"{rel} de tus 100 monedas van a los vínculos (amor, familia, amistad).")
    zero = [names[k].lower() for k in order if alloc[k] == 0]
    if zero:
        summary.append("Renunciaste a: " + ", ".join(zero) + ".")
    compact = "Subasta de la vida (100 monedas): " + ", ".join(f"{names[k]} {alloc[k]}" for k in order if alloc[k] > 0) + "."
    return result(headline, summary, scales, data={"alloc": alloc, "hhi": round(hhi, 3)}, compact=compact)


def score_custom(defn: dict, A: dict) -> dict:
    items = items_of(defn, "main")
    hyps = {h["key"]: h for h in defn.get("hypotheses", [])}
    support: dict[str, list[float]] = defaultdict(list)
    notable = []
    for it in items:
        v = A.get(it["id"])
        if v is None:
            continue
        t = it.get("type", "likert")
        if t == "likert":
            support[it.get("hypothesis", "")].append(_likert_v(A, it, 1, 7))
            notable.append(f"«{it['text']}» → {scale_label('agree7', v)}" + (" (ítem inverso)" if it.get("rev") else ""))
        elif t == "choice":
            notable.append(f"{it['text']} → {next((o['text'] for o in it['options'] if o['value'] == v), v)}")
        else:
            notable.append(f"{it['text']} → {v[:800]}")
    scales = []
    for k, h in hyps.items():
        if support.get(k):
            m = mean(support[k])
            scales.append(S(k, h["statement"][:90], m, 1, 7, band="la respaldas" if m >= 5 else "la rechazas" if m <= 3 else "a medias",
                            low="No va contigo", high="Te describe", group="hipotesis"))
    headline = "Experimento completado. La lectura del oráculo dirá qué hipótesis se confirman y cuáles no."
    compact = (f"Experimento «{defn['name']}»: " + "; ".join(f"{s['label']} → {s['band']} ({s['display']}/7)" for s in scales)
               + (". " if scales else "") + "Respuestas: " + " | ".join(notable[:20]))
    return result(headline, ["Las hipótesis las planteó el oráculo a partir de lo que ya sabe de ti. Tus respuestas pueden confirmarlas, matizarlas o tirarlas abajo."],
                  scales, notable=notable, compact=compact[:4000])


SCORERS: dict[str, Callable[[dict, dict], dict]] = {
    "bigfive": score_bigfive, "valores": score_valores, "apego": score_apego, "lado_oscuro": score_lado_oscuro,
    "autoestima": score_autoestima, "emociones": score_emociones, "voluntad": score_voluntad, "cronotipo": score_cronotipo,
    "termometro": score_termometro, "rueda": score_rueda, "riesgo": score_riesgo, "paciencia": score_paciencia,
    "confianza": score_confianza, "globo": score_globo, "reflexion": score_reflexion, "stroop": score_stroop,
    "memoria": score_memoria, "moral": score_moral, "conflictos": score_conflictos, "duelo": score_duelo,
    "y_si": score_open, "capitulos": score_open, "frases": score_open, "subasta": score_subasta,
}


def score(defn: dict, answers: dict) -> tuple[dict, dict]:
    """Valida y puntúa. Devuelve (respuestas limpias, resultado)."""
    clean = validate(defn, answers)
    fn = score_custom if defn.get("custom") else SCORERS[defn["id"]]
    return clean, fn(defn, clean)
