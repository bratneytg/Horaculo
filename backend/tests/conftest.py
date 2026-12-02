import importlib
import os
import sys
import time

import pyotp
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

SETUP_TOKEN = "token-de-prueba-123"
PASSWORD = "Contraseña-Muy-Segura-42"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from app.crypto import generate_master_key

    monkeypatch.setenv("HORACULO_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("HORACULO_MASTER_KEY", generate_master_key())
    monkeypatch.setenv("HORACULO_SETUP_TOKEN", SETUP_TOKEN)
    monkeypatch.setenv("HORACULO_COOKIE_SECURE", "false")
    monkeypatch.setenv("HORACULO_AI_MOCK", "true")
    monkeypatch.setenv("HORACULO_TRANSCRIBE", "false")
    monkeypatch.setenv("HORACULO_STATIC_DIR", str(tmp_path / "nostatic"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    import app.config
    app.config.get_settings.cache_clear()
    import app.main
    importlib.reload(app.main)
    from fastapi.testclient import TestClient

    with TestClient(app.main.app, base_url="http://testserver") as c:
        c.headers.update({"X-Horaculo": "1"})
        yield c
    app.config.get_settings.cache_clear()


def next_code(secret: str) -> str:
    """Código TOTP del siguiente paso (evita la protección anti-reutilización en tests)."""
    return pyotp.TOTP(secret).at(time.time() + 30)


def current_code(secret: str) -> str:
    return pyotp.TOTP(secret).now()


@pytest.fixture()
def authed(client):
    r = client.post("/api/auth/setup", json={"setup_token": SETUP_TOKEN, "password": PASSWORD})
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]
    r = client.post("/api/auth/setup/confirm", json={"setup_token": SETUP_TOKEN, "code": current_code(secret)})
    assert r.status_code == 200, r.text
    client.secret = secret
    client.recovery = r.json()["recovery_codes"]
    return client


def wait_job(client, job_id, timeout=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("done", "error"):
            return j
        time.sleep(0.05)
    raise AssertionError("job timeout")
