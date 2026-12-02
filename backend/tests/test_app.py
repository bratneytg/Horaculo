import sqlite3

from conftest import PASSWORD, SETUP_TOKEN, current_code, next_code, wait_job


def test_status_and_setup_requires_token(client):
    assert client.get("/api/auth/status").json() == {"setup_required": True, "authenticated": False}
    r = client.post("/api/auth/setup", json={"setup_token": "malo", "password": PASSWORD})
    assert r.status_code == 403
    r = client.post("/api/auth/setup", json={"setup_token": SETUP_TOKEN, "password": "corta"})
    assert r.status_code == 400


def test_protected_routes_need_session(client):
    assert client.get("/api/entries").status_code == 401
    assert client.get("/api/stats").status_code == 401


def test_csrf_header_required(authed):
    r = authed.post("/api/entries", json={"body": "hola"}, headers={"X-Horaculo": ""})
    assert r.status_code == 403
    r = authed.post("/api/entries", json={"body": "hola"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_security_headers(client):
    r = client.get("/api/health")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"


def test_login_flow_and_rate_limit(authed):
    authed.post("/api/auth/logout")
    assert authed.get("/api/stats").status_code == 401
    # contraseña mala
    for _ in range(5):
        r = authed.post("/api/auth/login", json={"password": "Incorrecta-Pass-1", "code": "000000"})
        assert r.status_code == 401
    r = authed.post("/api/auth/login", json={"password": PASSWORD, "code": next_code(authed.secret)})
    assert r.status_code == 429  # bloqueado tras 5 fallos


def test_login_with_totp_and_recovery(authed):
    authed.post("/api/auth/logout")
    r = authed.post("/api/auth/login", json={"password": PASSWORD, "code": next_code(authed.secret)})
    assert r.status_code == 200, r.text
    # el mismo código no se puede reutilizar
    authed.post("/api/auth/logout")
    r = authed.post("/api/auth/login", json={"password": PASSWORD, "code": next_code(authed.secret)})
    assert r.status_code == 401
    code = authed.recovery[0]
    r = authed.post("/api/auth/login", json={"password": PASSWORD, "code": code})
    assert r.status_code == 200 and r.json()["used_recovery_code"]
    authed.post("/api/auth/logout")
    r = authed.post("/api/auth/login", json={"password": PASSWORD, "code": code})
    assert r.status_code == 401  # un solo uso


def test_full_flow(authed, tmp_path):
    c = authed
    qs = c.get("/api/questions/next").json()["items"]
    assert qs, "el banco de preguntas debería estar sembrado"
    secret_text = "Mi primer recuerdo es la casa de mi abuela en el pueblo, olía a pan."
    r = c.post("/api/entries", json={"kind": "question", "question_id": qs[0]["id"], "category": qs[0]["category"],
                                     "body": secret_text, "intensity": 4, "valence": 1})
    assert r.status_code == 200, r.text
    assert r.json()["xp_gained"] > 0
    job = wait_job(c, r.json()["job_id"])
    assert job["status"] == "done", job
    eid = r.json()["entry"]["id"]
    e = c.get(f"/api/entries/{eid}").json()
    assert e["analysis"]["insights"] and e["question"]

    # entrada privada: no se analiza
    r = c.post("/api/entries", json={"body": "Esto es solo para mí", "private": True, "category": "miedos"})
    assert r.json()["job_id"] is None

    # perfil necesita 3 no privadas
    assert c.post("/api/profile/generate").status_code == 400
    for i in range(3):
        r = c.post("/api/entries", json={"body": f"Relato número {i} sobre trabajo y constancia", "category": "trabajo"})
        wait_job(c, r.json()["job_id"])
    r = c.post("/api/profile/generate")
    job = wait_job(c, r.json()["job_id"])
    assert job["status"] == "done", job
    p = c.get("/api/profile").json()
    assert len(p["profile"]["big_five"]) == 5
    assert p["profile"]["_mock"] is True
    missions = c.get("/api/missions").json()
    assert missions
    r = c.patch(f"/api/missions/{missions[0]['id']}", json={"status": "done"})
    assert r.json()["xp_gained"] > 0

    # simulador
    r = c.post("/api/scenarios", json={"situation": "Estoy pensando en dejar DHL para montar mi propia app",
                                       "options": ["Dejarlo ya", "Hacerlo por las tardes"], "horizon": "1a"})
    assert r.status_code == 200, r.text
    job = wait_job(c, r.json()["job_id"])
    assert job["status"] == "done", job
    sc = c.get(f"/api/scenarios/{r.json()['scenario']['id']}").json()
    for path in sc["result"]["paths"]:
        assert abs(sum(s["probability"] for s in path["scenarios"]) - 100) <= 2

    # preguntas IA
    r = c.post("/api/questions/generate", json={"count": 4})
    assert wait_job(c, r.json()["job_id"])["status"] == "done"

    st = c.get("/api/stats").json()
    assert st["entries"] == 5 and st["level"]["xp"] > 0
    assert any(a["unlocked"] for a in st["achievements"])
    assert c.get("/api/timeline").json()
    assert c.get("/api/insights/summary").json()["total"] > 0

    # cifrado en reposo: el texto no aparece en claro en la BD
    db_file = tmp_path / "data" / "horaculo.db"
    con = sqlite3.connect(db_file)
    con.execute("PRAGMA wal_checkpoint(FULL)")
    raw = b"".join(str(row).encode() for row in con.execute("SELECT body, title FROM entries"))
    con.close()
    assert b"abuela" not in raw
    assert b"abuela" not in db_file.read_bytes()

    # export exige 2FA
    assert c.post("/api/export", json={"code": "000000"}).status_code == 400
    r = c.post("/api/export", json={"code": next_code(c.secret)})
    assert r.status_code == 200 and "abuela" in r.text

    # borrado total
    r = c.post("/api/wipe", json={"code": "123456", "confirm": "BORRAR TODO"})
    assert r.status_code == 400
    reset_totp_replay()
    r = c.post("/api/wipe", json={"code": current_code(c.secret), "confirm": "BORRAR TODO"})
    assert r.status_code == 200, r.text
    assert c.get("/api/stats").json()["entries"] == 0


def reset_totp_replay():
    """Simula que ha pasado tiempo: permite reutilizar la ventana TOTP actual en el test."""
    from app.db import db_session
    from app.models import User

    with db_session() as db:
        for u in db.query(User):
            u.totp_last_step = 0
        db.commit()


def test_audio_upload_validation(authed):
    r = authed.post("/api/audio", files={"file": ("a.txt", b"hola" * 50, "text/plain")})
    assert r.status_code == 415
    r = authed.post("/api/audio", files={"file": ("a.webm", b"no es audio" * 20, "audio/webm")})
    assert r.status_code == 415
    fake_webm = b"\x1a\x45\xdf\xa3" + b"\x00" * 200
    r = authed.post("/api/audio", files={"file": ("a.webm", fake_webm, "audio/webm")})
    assert r.status_code == 200
    j = wait_job(authed, r.json()["job_id"])
    assert j["status"] == "error"  # transcripción desactivada en tests
    clip = authed.get(f"/api/audio/{r.json()['clip']['id']}").json()
    assert clip["status"] == "error"


def test_transcription_pipeline(authed, monkeypatch, tmp_path):
    """Whisper real no está disponible en CI: se sustituye el modelo y se prueba el resto del flujo."""
    from types import SimpleNamespace

    import app.config
    import app.transcribe as tr

    monkeypatch.setattr(app.config.get_settings(), "transcribe", True)
    seen = {}

    class FakeModel:
        def transcribe(self, path, **kw):
            with open(path, "rb") as f:
                seen["bytes"] = f.read()
            segs = [SimpleNamespace(text=" Hola, esto es", end=1.0), SimpleNamespace(text=" una prueba.", end=2.0)]
            return iter(segs), SimpleNamespace(duration=2.0)

    monkeypatch.setattr(tr, "_get_model", lambda: FakeModel())
    audio = b"\x1a\x45\xdf\xa3" + b"audio-de-prueba" * 20
    r = authed.post("/api/audio", files={"file": ("nota.webm", audio, "audio/webm")})
    assert r.status_code == 200
    clip_id = r.json()["clip"]["id"]
    # en disco el audio está cifrado
    raw = (tmp_path / "data" / "audio" / f"{clip_id}.bin").read_bytes() if (tmp_path / "data" / "audio" / f"{clip_id}.bin").exists() else b""
    assert b"audio-de-prueba" not in raw
    j = wait_job(authed, r.json()["job_id"])
    assert j["status"] == "done", j
    assert seen["bytes"] == audio  # Whisper recibe el audio descifrado
    clip = authed.get(f"/api/audio/{clip_id}").json()
    assert clip["transcript"] == "Hola, esto es una prueba."
    assert clip["has_file"] is False  # por defecto se borra tras transcribir
    assert not (tmp_path / "data" / "audio" / f"{clip_id}.bin").exists()
    # y se puede guardar como entrada de voz
    r = authed.post("/api/entries", json={"kind": "audio", "body": clip["transcript"], "audio_id": clip_id, "category": "mente"})
    assert r.status_code == 200
    e = authed.get(f"/api/entries/{r.json()['entry']['id']}").json()
    assert e["audio"]["id"] == clip_id


def test_additive_migration_adds_new_columns(tmp_path):
    """Una BD de una versión anterior (sin una columna nueva) se actualiza sola al arrancar."""
    import sqlite3

    from app.crypto import generate_master_key, init_vault
    from app.db import init_engine

    init_vault(generate_master_key())
    db = tmp_path / "vieja.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE questions (id INTEGER PRIMARY KEY, source VARCHAR(8), category VARCHAR(24), depth VARCHAR(12), "
                "status VARCHAR(12), bank_key VARCHAR(16), text TEXT, rationale TEXT, entry_id INTEGER, created_at DATETIME)")
    con.execute("INSERT INTO questions (id, source, category, depth, status, text) VALUES (1, 'bank', 'otros', 'ligera', 'open', 'x')")
    con.commit()
    con.close()
    init_engine(str(db))
    con = sqlite3.connect(db)
    cols = {r[1] for r in con.execute("PRAGMA table_info(questions)")}
    assert "from_entry_id" in cols
    assert con.execute("SELECT count(*) FROM questions").fetchone()[0] == 1  # los datos siguen ahí
