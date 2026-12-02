import base64

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from conftest import next_code


def _key():
    k = ec.generate_private_key(ec.SECP256R1())
    pub = k.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return k, base64.b64encode(pub).decode()


def _sign(k, device_id, nonce):
    msg = f"horaculo-device-login\n{device_id}\n{nonce}".encode()
    return base64.b64encode(k.sign(msg, ec.ECDSA(hashes.SHA256()))).decode()


def test_fingerprint_login_flow(authed):
    c = authed
    k, pub = _key()
    # registrar exige 2FA
    assert c.post("/api/devices", json={"name": "Pixel", "public_key": pub, "code": "000000"}).status_code == 400
    r = c.post("/api/devices", json={"name": "Pixel", "public_key": pub, "code": next_code(c.secret)})
    assert r.status_code == 200, r.text
    dev = r.json()["device_id"]
    assert c.get("/api/devices").json()[0]["name"] == "Pixel"

    c.post("/api/auth/logout")
    assert c.get("/api/stats").status_code == 401

    nonce = c.post("/api/auth/device/challenge", json={"device_id": dev}).json()["nonce"]
    r = c.post("/api/auth/device/login", json={"device_id": dev, "nonce": nonce, "signature": _sign(k, dev, nonce)})
    assert r.status_code == 200, r.text
    assert c.get("/api/stats").status_code == 200

    # el reto no se puede reutilizar
    c.post("/api/auth/logout")
    r = c.post("/api/auth/device/login", json={"device_id": dev, "nonce": nonce, "signature": _sign(k, dev, nonce)})
    assert r.status_code == 401

    # otra clave (otro móvil) no sirve
    k2, _ = _key()
    nonce = c.post("/api/auth/device/challenge", json={"device_id": dev}).json()["nonce"]
    r = c.post("/api/auth/device/login", json={"device_id": dev, "nonce": nonce, "signature": _sign(k2, dev, nonce)})
    assert r.status_code == 401


def test_revoked_device_cannot_login(authed):
    c = authed
    k, pub = _key()
    dev = c.post("/api/devices", json={"name": "Viejo", "public_key": pub, "code": next_code(c.secret)}).json()["device_id"]
    assert c.delete(f"/api/devices/{dev}").status_code == 200
    c.post("/api/auth/logout")
    assert c.post("/api/auth/device/challenge", json={"device_id": dev}).status_code == 401


def test_rejects_non_p256_keys(authed):
    from cryptography.hazmat.primitives.asymmetric import rsa

    rk = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub = base64.b64encode(rk.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
    r = authed.post("/api/devices", json={"name": "x", "public_key": pub, "code": next_code(authed.secret)})
    assert r.status_code == 400


def test_password_bots_cannot_lock_out_fingerprint(authed):
    """Con el servidor en internet: fallos de contraseña (bots) no bloquean la huella."""
    c = authed
    k, pub = _key()
    dev = c.post("/api/devices", json={"name": "Pixel", "public_key": pub, "code": next_code(c.secret)}).json()["device_id"]
    c.post("/api/auth/logout")
    for _ in range(5):
        c.post("/api/auth/login", json={"password": "Bot-Intento-12345", "code": "123456"})
    assert c.post("/api/auth/login", json={"password": "x", "code": "1"}).status_code == 429
    nonce = c.post("/api/auth/device/challenge", json={"device_id": dev}).json()["nonce"]
    r = c.post("/api/auth/device/login", json={"device_id": dev, "nonce": nonce, "signature": _sign(k, dev, nonce)})
    assert r.status_code == 200, r.text


def test_unknown_devices_are_not_logged(authed):
    before = len(authed.get("/api/auth/events").json())
    for i in range(20):
        assert authed.post("/api/auth/device/challenge", json={"device_id": f"{i:032x}"}).status_code == 401
    assert len(authed.get("/api/auth/events").json()) == before


def test_correct_password_wrong_2fa_raises_alert(authed):
    from conftest import PASSWORD
    c = authed
    c.post("/api/auth/logout")
    assert c.post("/api/auth/login", json={"password": PASSWORD, "code": "000000"}).status_code == 401
    assert c.post("/api/auth/login", json={"password": PASSWORD, "code": next_code(c.secret)}).status_code == 200
    ev = c.get("/api/auth/events").json()
    assert any(e["alert"] for e in ev)
    assert c.get("/api/stats").json()["security_alerts"] == 1
