"""Genera respuestas sintéticas válidas para cualquier definición (uso en pruebas)."""
import random
from app.psico.scales import SCALES
from app.psico.scoring import fields

def fake(defn, seed=0, extreme=None):
    r = random.Random(seed)
    A = {}
    for fid, kind, it, sec in fields(defn):
        if kind == "likert":
            vals = [v for v, _ in SCALES[sec["scale"]]]
            A[fid] = vals[-1] if extreme == "hi" else vals[0] if extreme == "lo" else r.choice(vals)
        elif kind == "choice":
            A[fid] = r.choice(it["options"])["value"]
        elif kind == "number":
            A[fid] = it.get("answer", r.uniform(it.get("min", 0), it.get("max", 10)))
        elif kind == "slider":
            A[fid] = r.randrange(it.get("min", 0), it.get("max", 100) + 1, it.get("step", 1))
        elif kind == "dual":
            A[fid] = {"sat": r.randint(0, 10), "imp": r.randint(0, 10)}
        elif kind == "pair":
            A[fid] = {"c": r.choice("ab"), "rt": r.randint(500, 4000)}
        elif kind == "mpl":
            A[fid] = "a" if r.random() < 0.5 else "b"
        elif kind == "text":
            A[fid] = "Respuesta de prueba con varias palabras " * r.randint(1, 5)
        elif kind == "allocate":
            lots = [l["id"] for l in it["lots"]]
            alloc = {k: 0 for k in lots}
            for _ in range(it["budget"] // it.get("step", 5)):
                alloc[r.choice(lots[:5])] += it.get("step", 5)
            A[fid] = alloc
        elif kind == "game":
            g, p = it["game"], it["params"]
            if g == "bart":
                A[fid] = [{"pumps": min(r.randint(5, 50), b), "exploded": False} for b in p["breaks"]]
            elif g == "stroop":
                keys = [c["key"] for c in p["colors"]]
                tr = []
                for i in range(p["trials"] + p["practice"]):
                    w, ink = r.choice(keys), r.choice(keys)
                    tr.append({"word": w, "ink": ink, "resp": ink if r.random() < .93 else r.choice(keys),
                               "rt": r.randint(450, 800) + (150 if w != ink else 0), "practice": i < p["practice"]})
                A[fid] = tr
            elif g == "digits":
                tr = []
                for L in range(3, 9):
                    s = "".join(str(r.randint(0, 9)) for _ in range(L))
                    tr.append({"mode": "f", "seq": s, "resp": s if L < 7 else "0"})
                for L in range(2, 7):
                    s = "".join(str(r.randint(0, 9)) for _ in range(L))
                    tr.append({"mode": "b", "seq": s, "resp": s[::-1] if L < 5 else "1"})
                A[fid] = tr
    return A
