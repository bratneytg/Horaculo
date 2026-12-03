import pytest

PANEL_PW = "clave-del-panel-de-prueba-2026"


@pytest.fixture()
def panel(authed, monkeypatch):
    import app.config
    from fastapi.testclient import TestClient

    from app.panel import server

    monkeypatch.setattr(app.config.get_settings(), "panel_password", PANEL_PW)
    server._sessions.clear()
    server._fails.clear()
    server._global[:] = [0, 0.0]
    with TestClient(server.create_panel(), base_url="http://testserver") as c:
        c.headers.update({"X-Panel": "1"})
        yield c


def test_health_checks_database(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["ok"] and r.json()["db_ms"] >= 0


def test_dbcheck_full(authed):
    authed.post("/api/entries", json={"kind": "story", "category": "infancia", "body": "Un recuerdo con datos cifrados."})
    from app.dbcheck import full

    r = full()
    assert r["ok"], r["problems"]
    assert r["journal_mode"] == "wal" and r["key_ok"] and r["writable"] and r["integrity"] == "ok"
    assert r["decrypt"]["checked"] > 0 and r["decrypt"]["failed"] == 0
    assert r["tables"]["entries"] == 1


def test_default_models_haiku_and_opus(authed):
    from app.ai import models_cfg

    m = models_cfg.current()["models"]
    assert m["entry"] == m["questions"] == m["transcript"] == "claude-haiku-5-5"
    assert m["profile"] == m["scenario"] == "claude-opus-5-5"
    st = authed.get("/api/ai/status").json()
    assert {x["task"]: x["model"] for x in st["models"]}["profile"] == "claude-opus-5-5"


def test_panel_requires_password(panel):
    assert panel.get("/api/sesion").json() == {"logged_in": False, "configured": True}
    assert panel.get("/api/datos").status_code == 401
    assert panel.post("/api/entrar", json={"clave": "mal"}).status_code == 401
    # sin la cabecera propia no se acepta nada que cambie cosas (CSRF)
    assert panel.post("/api/entrar", json={"clave": PANEL_PW}, headers={"X-Panel": ""}).status_code == 403
    assert panel.post("/api/entrar", json={"clave": PANEL_PW},
                      headers={"Origin": "https://malo.example"}).status_code == 403
    r = panel.post("/api/entrar", json={"clave": PANEL_PW})
    assert r.status_code == 200 and "httponly" in r.headers["set-cookie"].lower()
    assert panel.get("/api/sesion").json()["logged_in"]


def test_panel_lockout(panel):
    for _ in range(5):
        assert panel.post("/api/entrar", json={"clave": "mal"}).status_code == 401
    assert panel.post("/api/entrar", json={"clave": PANEL_PW}).status_code == 429


def test_panel_page_has_nonce_csp(panel):
    r = panel.get("/")
    csp = r.headers["content-security-policy"]
    assert "nonce-" in csp and "__NONCE__" not in r.text and "unsafe-inline" not in csp


def test_panel_overview_and_models(panel, authed):
    authed.post("/api/entries", json={"kind": "story", "category": "infancia", "body": "Texto secreto del diario."})
    panel.post("/api/entrar", json={"clave": PANEL_PW})
    d = panel.get("/api/datos").json()
    assert d["db"]["ok"] and d["counts"]["entries"] == 1
    assert "Texto secreto" not in str(d)  # el panel nunca enseña el contenido
    tasks = {t["task"]: t for t in d["ai"]["tasks"]}
    assert tasks["profile"]["model"] == "claude-opus-5-5"

    r = panel.put("/api/ia/modelos", json={"models": {"scenario": "claude-sonnet-5-5"}, "polish": False})
    assert r.status_code == 200 and r.json()["models"]["scenario"] == "claude-sonnet-5-5"
    from app.ai import models_cfg
    assert models_cfg.model_for("scenario") == "claude-sonnet-5-5" and not models_cfg.current()["polish"]
    # volver al valor por defecto
    panel.put("/api/ia/modelos", json={"models": {"scenario": None}})
    assert models_cfg.model_for("scenario") == "claude-opus-5-5"
    assert panel.put("/api/ia/modelos", json={"models": {"scenario": "gpt; drop"}}).status_code == 400
    assert panel.put("/api/ia/modelos", json={"models": {"nada": "claude-haiku-5-5"}}).status_code == 400

    full = panel.post("/api/bd/comprobar").json()
    assert full["ok"] and full["integrity"] == "ok"


def test_panel_close_app_sessions(panel, authed):
    panel.post("/api/entrar", json={"clave": PANEL_PW})
    assert authed.get("/api/stats").status_code == 200
    assert panel.post("/api/sesiones/cerrar").json()["closed"] >= 1
    assert authed.get("/api/stats").status_code == 401


def test_panel_disabled_without_password(authed, monkeypatch):
    import app.config
    from fastapi.testclient import TestClient

    from app.panel import server

    monkeypatch.setattr(app.config.get_settings(), "panel_password", "corta")
    with TestClient(server.create_panel()) as c:
        assert c.get("/api/sesion").json()["configured"] is False
        assert c.post("/api/entrar", json={"clave": "corta"}, headers={"X-Panel": "1"}).status_code == 503


def test_old_sonnet_env_migrates_to_haiku(authed, monkeypatch):
    import app.config
    from app.ai import models_cfg
    from app.db import db_session
    from app.models import Meta

    monkeypatch.setattr(app.config.get_settings(), "model_fast", "claude-sonnet-5-5")
    with db_session() as db:
        db.delete(db.get(Meta, "models_v2"))
        db.commit()
        assert models_cfg.migrate_old_defaults(db)
        assert not models_cfg.migrate_old_defaults(db)  # solo una vez
    assert models_cfg.model_for("entry") == "claude-haiku-5-5"
    assert models_cfg.model_for("profile") == "claude-opus-5-5"


def test_panel_login_through_tailscale_proxy(panel, monkeypatch):
    """Tailscale reescribe Host: se acepta el nombre público de Horaculo en el puerto del panel."""
    import app.config

    monkeypatch.setattr(app.config.get_settings(), "allowed_origins", "https://horaculo.red-ejemplo.ts.net")
    h = {"Host": "horaculo-app:8001", "Origin": "https://horaculo.red-ejemplo.ts.net:8741"}
    assert panel.post("/api/entrar", json={"clave": PANEL_PW}, headers=h).status_code == 200
    bad = {"Host": "horaculo-app:8001", "Origin": "https://otra.ts.net:8741"}
    assert panel.post("/api/entrar", json={"clave": PANEL_PW}, headers=bad).status_code == 403
