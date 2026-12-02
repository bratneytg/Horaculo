"""Login con huella desde la app Android.

1. Con la sesión abierta (contraseña + 2FA) y otro código 2FA, el móvil registra una clave
   pública EC P-256. La privada se genera en el Android Keystore y solo firma tras la huella.
2. Para entrar: el servidor da un reto de un solo uso (2 min) y el móvil lo firma.
   Posesión del móvil + huella = dos factores.
"""
from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import timedelta, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import load_der_public_key
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Device, DeviceChallenge, User, now
from ..security import (
    check_device_rate_limit, check_rate_limit, client_ip, create_session, log_event, require_user, verify_totp,
)

router = APIRouter(prefix="/api", tags=["devices"])
MAX_DEVICES = 5
CHALLENGE_TTL = timedelta(minutes=2)


def signed_message(device_id: str, nonce: str) -> bytes:
    # Debe coincidir exactamente con lo que firma la app (DeviceKey.kt)
    return f"horaculo-device-login\n{device_id}\n{nonce}".encode()


def _load_key(b64: str) -> ec.EllipticCurvePublicKey:
    try:
        key = load_der_public_key(base64.b64decode(b64, validate=True))
    except Exception as exc:
        raise HTTPException(400, "Clave pública no válida") from exc
    if not isinstance(key, ec.EllipticCurvePublicKey) or key.curve.name != "secp256r1":
        raise HTTPException(400, "Se esperaba una clave EC P-256")
    return key


def _aware(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    public_key: str = Field(max_length=400)
    code: str = Field(max_length=12)


@router.post("/devices")
def register(body: RegisterIn, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    ip = client_ip(request)
    check_rate_limit(db, ip)
    if not verify_totp(user, body.code):
        log_event(db, "login", False, ip, "registro de dispositivo: código 2FA incorrecto")
        db.commit()
        raise HTTPException(400, "Código 2FA incorrecto")
    _load_key(body.public_key)
    if (db.scalar(select(func.count()).select_from(Device)) or 0) >= MAX_DEVICES:
        raise HTTPException(400, f"Máximo {MAX_DEVICES} dispositivos. Quita alguno en Ajustes.")
    d = Device(name=body.name.strip(), public_key=body.public_key)
    db.add(d)
    log_event(db, "device", True, ip, f"huella activada en {d.name}")
    db.commit()
    return {"device_id": d.id}


@router.get("/devices", dependencies=[Depends(require_user)])
def list_devices(db: Session = Depends(get_db)):
    return [{"id": d.id, "name": d.name, "created_at": d.created_at, "last_used": d.last_used}
            for d in db.scalars(select(Device).order_by(Device.created_at))]


@router.delete("/devices/{device_id}")
def revoke(device_id: str, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    d = db.get(Device, device_id)
    if not d:
        raise HTTPException(404, "No existe")
    log_event(db, "device", True, client_ip(request), f"huella quitada de {d.name}")
    db.delete(d)
    db.commit()
    return {"ok": True}


class ChallengeIn(BaseModel):
    device_id: str = Field(max_length=32)


@router.post("/auth/device/challenge")
def challenge(body: ChallengeIn, request: Request, db: Session = Depends(get_db)):
    d = db.get(Device, body.device_id)
    if not d:
        # Un identificador desconocido no sirve para nada: no se registra (evita llenar el log con bots)
        raise HTTPException(401, "Este móvil ya no está vinculado. Entra con contraseña y vuelve a activar la huella.")
    check_device_rate_limit(db, d.id)
    db.execute(delete(DeviceChallenge).where(DeviceChallenge.expires_at < now()))
    nonce = secrets.token_urlsafe(32)
    db.add(DeviceChallenge(nonce_hash=hashlib.sha256(nonce.encode()).hexdigest(), device_id=d.id,
                           expires_at=now() + CHALLENGE_TTL))
    db.commit()
    return {"nonce": nonce}


class DeviceLoginIn(BaseModel):
    device_id: str = Field(max_length=32)
    nonce: str = Field(max_length=100)
    signature: str = Field(max_length=300)


@router.post("/auth/device/login")
def device_login(body: DeviceLoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    d = db.get(Device, body.device_id)
    if not d:
        raise HTTPException(401, "Este móvil ya no está vinculado.")
    check_device_rate_limit(db, d.id)
    ch = db.get(DeviceChallenge, hashlib.sha256(body.nonce.encode()).hexdigest())
    ok = False
    if ch and d and ch.device_id == d.id and _aware(ch.expires_at) > now():
        db.delete(ch)  # un solo uso, salga bien o mal
        try:
            sig = base64.b64decode(body.signature, validate=True)
            _load_key(d.public_key).verify(sig, signed_message(d.id, body.nonce), ec.ECDSA(hashes.SHA256()))
            ok = True
        except (InvalidSignature, ValueError, HTTPException):
            ok = False
    user = db.scalars(select(User).where(User.totp_confirmed.is_(True)).limit(1)).first()
    if not ok or not user:
        log_event(db, "device_login", False, ip, f"huella: firma o reto no válidos ({d.name})", key="dev:" + d.id)
        db.commit()
        raise HTTPException(401, "No se pudo verificar la huella. Vuelve a intentarlo.")
    d.last_used = now()
    log_event(db, "login", True, ip, f"con huella ({d.name})")
    create_session(db, user, request, response)
    db.commit()
    return {"ok": True}
