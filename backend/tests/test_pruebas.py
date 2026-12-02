"""Pruebas psicológicas: puntuación de cada instrumento y flujo completo de la API."""
import pytest
from conftest import wait_job
from fake_answers import fake

from app.psico import BY_ID, INSTRUMENTS, AnswerError, public_definition, score
from app.psico.scoring import score_bigfive


@pytest.mark.parametrize("defn", INSTRUMENTS, ids=lambda d: d["id"])
@pytest.mark.parametrize("mode", [None, "hi", "lo"])
def test_every_instrument_scores(defn, mode):
    for seed in range(3):
        _, res = score(defn, fake(defn, seed, mode))
        assert res["headline"] and res["compact"]
        for s in res["scales"]:
            assert 0 <= s["pct"] <= 100, (defn["id"], s)
    pub = public_definition(defn)
    # la definición pública no lleva las claves de puntuación
    blob = repr(pub)
    assert "'rev'" not in blob and "'answer'" not in blob and "'hon'" not in blob


def test_incomplete_answers_are_rejected():
    d = BY_ID["valores"]
    a = fake(d)
    a.pop("v05")
    with pytest.raises(AnswerError):
        score(d, a)
    a["v05"] = 9  # fuera de escala
    with pytest.raises(AnswerError):
        score(d, a)


def test_bigfive_keys_and_extremes():
    d = BY_ID["bigfive"]
    # todo "me describe totalmente": los ítems inversos compensan → ningún dominio en el extremo
    _, res = score(d, fake(d, 0, "hi"))
    doms = {x["key"]: x["pct"] for x in res["data"]["domains"]}
    assert all(15 <= v <= 85 for v in doms.values()), doms
    assert any("misma respuesta" in f["text"] for f in res["flags"])
    # alguien muy responsable: ítems de C directos al máximo, inversos al mínimo
    a = fake(d, 1)
    for it in d["sections"][0]["items"]:
        if it["domain"] == "responsabilidad":
            a[it["id"]] = 1 if it["rev"] else 5
    res = score_bigfive(d, a)
    assert {x["key"]: x["pct"] for x in res["data"]["domains"]}["responsabilidad"] == 100


def test_risk_holt_laury_and_loss_aversion():
    d = BY_ID["riesgo"]
    a = fake(d, 0)
    for p in range(1, 11):
        a[f"l{p}"] = "a" if p <= 6 else "b"
    for x in (20, 30, 40, 50, 60, 70):
        a[f"x{x}"] = "a" if x <= 20 else "b"
    _, res = score(d, a)
    s = {x["key"]: x for x in res["scales"]}
    assert s["aversion_riesgo"]["value"] == 6
    assert abs(s["aversion_perdida"]["value"] - 60 / 25) < 0.01  # acepta perder 20, rechaza 30 → λ≈2,4
    assert not res["flags"]


def test_patience_present_bias():
    d = BY_ID["paciencia"]
    a = {}
    xs = [100, 103, 106, 110, 115, 120, 130, 145, 165, 200]
    for i, x in enumerate(xs):
        a[f"h{x}"] = "a" if i < 6 else "b"   # hoy: necesita ~25 % más
        a[f"f{x}"] = "a" if i < 2 else "b"   # en el futuro: le vale ~4,5 %
    _, res = score(d, a)
    assert res["data"]["n_now"] == 6 and res["data"]["n_future"] == 2
    assert "sesgo del presente" in " ".join(res["summary"]).lower()


def test_bart_recomputes_explosions_from_breaks():
    d = BY_ID["globo"]
    breaks = d["sections"][0]["params"]["breaks"]
    trials = [{"pumps": 64, "exploded": False} for _ in breaks]  # el cliente miente: todos explotan
    _, res = score(d, {"globo": trials})
    assert res["data"]["adjusted"] == 0
    assert all(t["exploded"] for t in res["data"]["trials"])


def test_reflection_answers():
    d = BY_ID["reflexion"]
    a = {"q1": 10, "q2": 100, "q3": 24, "q4": 1, "q5": 7, "q6": "Junio", "q7": 27, "q8": "ninguna"}
    _, res = score(d, a)
    s = {x["key"]: x for x in res["scales"]}
    assert s["reflexion"]["value"] == 0 and s["trampas"]["value"] == 7
    a = {"q1": 5, "q2": 5, "q3": 47, "q4": 2, "q5": 8, "q6": "lucía", "q7": 0, "q8": "ninguna"}
    _, res = score(d, a)
    assert {x["key"]: x for x in res["scales"]}["reflexion"]["value"] == 7


def test_open_requires_minimum():
    d = BY_ID["y_si"]
    with pytest.raises(AnswerError):
        score(d, {})
    _, res = score(d, {"y01": "Me compraría una casa con jardín."})
    assert res["data"]["answered"] == 1


def _run(c, iid, answers, private=False):
    r = c.post(f"/api/pruebas/i/{iid}/start", json={"private": private})
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    assert c.put(f"/api/pruebas/s/{sid}", json={"answers": answers}).status_code == 200
    r = c.post(f"/api/pruebas/s/{sid}/complete")
    assert r.status_code == 200, r.text
    return sid, r.json()


def test_api_flow(authed):
    c = authed
    cat = c.get("/api/pruebas").json()
    assert cat["total"] == len(INSTRUMENTS) and cat["recommended"] == "cronotipo"
    d = c.get("/api/pruebas/i/valores").json()["definition"]
    assert d["sections"][0]["items"][0]["text"] and "like6" in d["scales"]

    # progreso parcial y reanudación
    sid = c.post("/api/pruebas/i/valores/start", json={}).json()["id"]
    partial = {k: v for k, v in list(fake(BY_ID["valores"]).items())[:5]}
    c.put(f"/api/pruebas/s/{sid}", json={"answers": partial})
    assert c.post("/api/pruebas/i/valores/start", json={}).json()["id"] == sid
    item = next(i for i in c.get("/api/pruebas").json()["items"] if i["id"] == "valores")
    assert item["in_progress"]["answered"] == 5
    assert c.post(f"/api/pruebas/s/{sid}/complete").status_code == 400  # incompleta

    sid, out = _run(c, "valores", fake(BY_ID["valores"]))
    assert out["xp_gained"] == 30
    res = c.get(f"/api/pruebas/r/{sid}").json()
    assert res["result"]["headline"] and res["definition"]["name"] == "Brújula de valores"

    # repetir en menos de 24 h apenas da XP
    _, out2 = _run(c, "valores", fake(BY_ID["valores"], 2))
    assert out2["xp_gained"] == 5

    # lectura del oráculo (modo demo) y preguntas de seguimiento
    job = c.post(f"/api/pruebas/r/{sid}/lectura").json()["job_id"]
    assert wait_job(c, job)["status"] == "done"
    res = c.get(f"/api/pruebas/r/{sid}").json()
    assert res["reading"]["summary"] and res["reading"]["follow_up_questions"]
    qs = c.get("/api/questions/next?limit=50").json()["items"]
    assert any(q["source"] == "test" for q in qs)

    # ficha y stats
    ficha = c.get("/api/pruebas/ficha").json()["items"]
    assert ficha[0]["instrument"] == "valores"
    st = c.get("/api/stats").json()
    assert st["tests_done"] == 1 and st["level"]["xp"] >= 35


def test_open_test_creates_entries_and_profile(authed):
    c = authed
    sid, out = _run(c, "y_si", {"y01": "Dejaría de trabajar en el reparto y montaría mi estudio.", "y07": "No, quiero lo real."})
    assert len(out["result"]["entries"]) == 2
    for j in out["jobs"]:
        assert wait_job(c, j)["status"] == "done"
    eid = out["result"]["entries"][0]["id"]
    e = c.get(f"/api/entries/{eid}").json()
    assert e["question"].startswith("Mañana te tocan") and "prueba" in e["tags"] and e["analysis"]

    # frases incompletas: una sola entrada
    ans = {f"f{i:02d}": f"respuesta {i}" for i in range(1, 12)}
    _, out = _run(c, "frases", ans)
    assert len(out["result"]["entries"]) == 1

    # con 2 relatos + pruebas ya se puede generar el perfil, y las pruebas entran en él
    _run(c, "cronotipo", fake(BY_ID["cronotipo"]))
    job = c.post("/api/profile/generate").json()["job_id"]
    assert wait_job(c, job)["status"] == "done"
    p = c.get("/api/profile").json()["profile"]
    assert p["test_discrepancies"]


def test_private_results_never_reach_ai(authed):
    c = authed
    sid, out = _run(c, "y_si", {"y02": "Algo muy íntimo"}, private=True)
    assert out["jobs"] == []
    e = c.get(f"/api/entries/{out['result']['entries'][0]['id']}").json()
    assert e["private"] is True
    assert c.post(f"/api/pruebas/r/{sid}/lectura").status_code == 400
    from app.db import db_session
    from app.psico.context import tests_digest
    with db_session() as db:
        assert tests_digest(db) == ""
    # pasar a no privada y otra vez a privada borra la lectura
    c.patch(f"/api/pruebas/r/{sid}", json={"private": False})
    job = c.post(f"/api/pruebas/r/{sid}/lectura").json()["job_id"]
    wait_job(c, job)
    assert c.get(f"/api/pruebas/r/{sid}").json()["reading"]
    c.patch(f"/api/pruebas/r/{sid}", json={"private": True})
    assert c.get(f"/api/pruebas/r/{sid}").json()["reading"] is None


def test_experiment_cycle(authed):
    c = authed
    job = c.post("/api/pruebas/experimentos", json={"focus": "mis proyectos"}).json()["job_id"]
    j = wait_job(c, job)
    assert j["status"] == "done", j
    iid = j["result"]["instrument"]
    d = c.get(f"/api/pruebas/i/{iid}").json()["definition"]
    assert d["custom"] and d["hypotheses"] and d["group"] == "experimentos"
    answers = {}
    for it in d["sections"][0]["items"]:
        answers[it["id"]] = {"likert": 6, "choice": (it.get("options") or [{}])[0].get("value"), "text": "Lo dejé al aburrirme."}[it["type"]]
    sid, out = _run(c, iid, answers)
    assert out["jobs"], "el experimento lanza la lectura sola"
    for jid in out["jobs"]:
        wait_job(c, jid)
    res = c.get(f"/api/pruebas/r/{sid}").json()
    assert {h["verdict"] for h in res["reading"]["hypotheses"]} <= {"confirmada", "matizada", "refutada", "sin_datos"}
    assert res["reading"]["hypotheses"][0]["statement"]
    assert c.delete(f"/api/pruebas/experimentos/{iid[3:]}").status_code == 200
    assert c.get(f"/api/pruebas/i/{iid}").status_code == 404


def test_wipe_and_export_include_tests(authed):
    c = authed
    _run(c, "cronotipo", fake(BY_ID["cronotipo"]))
    from conftest import next_code
    r = c.post("/api/export", json={"code": next_code(c.secret)})
    assert r.status_code == 200 and r.json()["tests"]
