"""Autenticación: contraseña argon2id + TOTP obligatorio, sesiones y límites de intentos."""
from __future__ import annotations

import hashlib
import io
import secrets
import time
from datetime import datetime, timedelta, timezone

import pyotp
import qrcode
import qrcode.image.svg
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .crypto import vault
from .db import get_db
from .models import AuthEvent, AuthSession, User, now

_ph = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=2)
_DUMMY_HASH = _ph.hash("horaculo-dummy-password")

MIN_PASSWORD_LEN = 12
MAX_FAILS_PER_IP = 5           # contraseña: fallos por IP en 15 minutos
MAX_FAILS_GLOBAL = 60          # contraseña: fallos totales en 1 hora (frena ataques repartidos)
MAX_FAILS_PER_DEVICE = 10      # huella: fallos por móvil en 15 minutos (independiente de la contraseña)
PASSWORD_ALERT = "contraseña correcta, código 2FA incorrecto"


def cookie_name() -> str:
    # El prefijo __Host- obliga a Secure + Path=/ + sin Domain (no se puede pisar desde subdominios)
    return "__Host-horaculo" if get_settings().cookie_secure else "horaculo_session"


# --- Contraseñas -------------------------------------------------------------
def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(pw_hash: str | None, pw: str) -> bool:
    try:
        return _ph.verify(pw_hash or _DUMMY_HASH, pw) and pw_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_problems(pw: str) -> list[str]:
    problems = []
    if len(pw) < MIN_PASSWORD_LEN:
        problems.append(f"mínimo {MIN_PASSWORD_LEN} caracteres")
    if pw.lower() == pw or pw.upper() == pw:
        problems.append("mezcla mayúsculas y minúsculas")
    if not any(c.isdigit() for c in pw) and not any(not c.isalnum() for c in pw):
        problems.append("añade algún número o símbolo")
    if len(set(pw)) < 6:
        problems.append("demasiados caracteres repetidos")
    return problems


# --- TOTP ---------------------------------------------------------------------
def new_totp_secret() -> str:
    return pyotp.random_base32(length=32)


def totp_uri(secret: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name="yo", issuer_name="Horaculo")


def qr_svg(data: str) -> str:
    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode()


def verify_totp(user: User, code: str) -> bool:
    """Valida un código TOTP con ventana ±1 y protección contra reutilización."""
    code = "".join(ch for ch in code if ch.isdigit())
    if len(code) != 6:
        return False
    totp = pyotp.TOTP(user.totp_secret)
    current = int(time.time()) // 30
    for step in (current - 1, current, current + 1):
        if step <= (user.totp_last_step or 0):
            continue
        if secrets.compare_digest(totp.at(step * 30), code):
            user.totp_last_step = step
            return True
    return False


def new_recovery_codes(n: int = 10) -> tuple[list[str], list[str]]:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    codes = ["-".join("".join(secrets.choice(alphabet) for _ in range(5)) for _ in range(2)) for _ in range(n)]
    return codes, [vault().mac(c) for c in codes]


def use_recovery_code(user: User, code: str) -> bool:
    norm = code.strip().upper().replace(" ", "")
    if len(norm) == 10 and "-" not in norm:
        norm = norm[:5] + "-" + norm[5:]
    mac = vault().mac(norm)
    remaining = list(user.recovery_codes or [])
    for stored in remaining:
        if secrets.compare_digest(stored, mac):
            remaining.remove(stored)
            user.recovery_codes = remaining
            return True
    return False


# --- IP del cliente / rate limit --------------------------------------------
def client_ip(request: Request) -> str:
    if get_settings().trust_proxy:
        xff = request.headers.get("x-forwarded-for")
        if xff:
            return xff.split(",")[-1].strip()
        real = request.headers.get("x-real-ip")
        if real:
            return real.strip()
    return request.client.host if request.client else "desconocida"


def log_event(db: Session, event: str, ok: bool, ip: str, detail: str | None = None, key: str | None = None) -> None:
    """Registra un evento. `key` permite contar fallos por algo distinto de la IP (p. ej. un móvil)."""
    db.add(AuthEvent(event=event, ok=ok, ip_mac=vault().mac(key or "ip:" + ip), ip=ip, detail=detail))
    # Con el servidor en internet los bots llenan el registro: se poda de vez en cuando
    if secrets.randbelow(50) == 0:
        db.execute(delete(AuthEvent).where(AuthEvent.ts < now() - timedelta(days=180)))
        excess = (db.scalar(select(func.count()).select_from(AuthEvent)) or 0) - 20_000
        if excess > 0:
            oldest = select(AuthEvent.id).order_by(AuthEvent.id).limit(excess).scalar_subquery()
            db.execute(delete(AuthEvent).where(AuthEvent.id.in_(oldest)))


def check_device_rate_limit(db: Session, device_id: str) -> None:
    fails = db.scalar(
        select(func.count()).select_from(AuthEvent).where(
            AuthEvent.ok.is_(False), AuthEvent.event == "device_login",
            AuthEvent.ip_mac == vault().mac("dev:" + device_id), AuthEvent.ts > now() - timedelta(minutes=15),
        )
    )
    if (fails or 0) >= MAX_FAILS_PER_DEVICE:
        raise HTTPException(429, "Demasiados intentos con la huella. Espera unos minutos.")


def check_rate_limit(db: Session, ip: str) -> None:
    """Límite para contraseña/2FA. El login con huella tiene su propio contador, así que
    los bots que prueban contraseñas desde internet no pueden dejarte fuera de la app."""
    t = now()
    ip_mac = vault().mac("ip:" + ip)
    fails_ip = db.scalar(
        select(func.count()).select_from(AuthEvent).where(
            AuthEvent.ok.is_(False), AuthEvent.ip_mac == ip_mac, AuthEvent.ts > t - timedelta(minutes=15),
            AuthEvent.event.in_(["login", "setup"]),
        )
    )
    fails_all = db.scalar(
        select(func.count()).select_from(AuthEvent).where(
            AuthEvent.ok.is_(False), AuthEvent.ts > t - timedelta(hours=1),
            AuthEvent.event.in_(["login", "setup"]),
        )
    )
    if (fails_ip or 0) >= MAX_FAILS_PER_IP or (fails_all or 0) >= MAX_FAILS_GLOBAL:
        raise HTTPException(429, "Demasiados intentos fallidos. Espera unos minutos.")


# --- Sesiones -------------------------------------------------------------------
def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: User, request: Request, response: Response) -> None:
    s = get_settings()
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(
        token_hash=_hash_token(token), user_id=user.id,
        expires_at=now() + timedelta(hours=s.session_max_hours),
        ip=client_ip(request), user_agent=(request.headers.get("user-agent") or "")[:300],
    ))
    response.set_cookie(
        cookie_name(), token, httponly=True, secure=s.cookie_secure, samesite="strict", path="/",
        max_age=s.session_max_hours * 3600,
    )


def destroy_session(db: Session, request: Request, response: Response) -> None:
    token = request.cookies.get(cookie_name())
    if token:
        sess = db.get(AuthSession, _hash_token(token))
        if sess:
            db.delete(sess)
    response.delete_cookie(cookie_name(), path="/", secure=get_settings().cookie_secure, samesite="strict")


def current_session(request: Request, db: Session) -> AuthSession | None:
    token = request.cookies.get(cookie_name())
    if not token:
        return None
    sess = db.get(AuthSession, _hash_token(token))
    if not sess:
        return None
    t = now()
    idle = timedelta(minutes=get_settings().session_idle_minutes)
    expires = _aware(sess.expires_at)
    last = _aware(sess.last_seen)
    if t > expires or t - last > idle:
        db.delete(sess)
        db.commit()
        return None
    if (t - last).total_seconds() > 30:
        sess.last_seen = t
        db.commit()
    return sess


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def session_token_hash(request: Request) -> str | None:
    token = request.cookies.get(cookie_name())
    return _hash_token(token) if token else None


def require_user(request: Request, db: Session = Depends(get_db)) -> User:
    sess = current_session(request, db)
    if not sess:
        raise HTTPException(401, "Sesión no válida o caducada")
    user = db.get(User, sess.user_id)
    if not user or not user.totp_confirmed:
        raise HTTPException(401, "Sesión no válida")
    return user
