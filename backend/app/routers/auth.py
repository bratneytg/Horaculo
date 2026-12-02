from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import AuthEvent, AuthSession, User
from ..security import (
    PASSWORD_ALERT, check_rate_limit, client_ip, create_session, current_session, destroy_session, hash_password, log_event,
    new_recovery_codes, new_totp_secret, password_problems, qr_svg, require_user, session_token_hash,
    totp_uri, use_recovery_code, verify_password, verify_totp,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _user(db: Session) -> User | None:
    return db.scalars(select(User).limit(1)).first()


def _check_setup_token(token: str) -> None:
    expected = get_settings().resolved_setup_token()
    if not expected:
        raise HTTPException(503, "Falta HORACULO_SETUP_TOKEN en el servidor; configúralo para crear la cuenta.")
    if not secrets.compare_digest(token.strip(), expected):
        raise HTTPException(403, "Token de instalación incorrecto")


@router.get("/status")
def status(request: Request, db: Session = Depends(get_db)):
    u = _user(db)
    return {
        "setup_required": u is None or not u.totp_confirmed,
        "authenticated": bool(u and u.totp_confirmed and current_session(request, db)),
    }


class SetupIn(BaseModel):
    setup_token: str = Field(max_length=200)
    password: str = Field(max_length=256)


@router.post("/setup")
def setup(body: SetupIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    check_rate_limit(db, ip)
    u = _user(db)
    if u and u.totp_confirmed:
        raise HTTPException(409, "La cuenta ya existe")
    try:
        _check_setup_token(body.setup_token)
    except HTTPException:
        log_event(db, "setup", False, ip, "token incorrecto")
        db.commit()
        raise
    problems = password_problems(body.password)
    if problems:
        raise HTTPException(400, "Contraseña débil: " + ", ".join(problems))
    secret = new_totp_secret()
    if u is None:
        u = User(password_hash=hash_password(body.password), totp_secret=secret)
        db.add(u)
    else:
        u.password_hash = hash_password(body.password)
        u.totp_secret = secret
        u.totp_last_step = 0
    db.commit()
    uri = totp_uri(secret)
    return {"otpauth_uri": uri, "qr_svg": qr_svg(uri), "secret": secret}


class SetupConfirmIn(BaseModel):
    setup_token: str = Field(max_length=200)
    code: str = Field(max_length=12)


@router.post("/setup/confirm")
def setup_confirm(body: SetupConfirmIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    check_rate_limit(db, ip)
    _check_setup_token(body.setup_token)
    u = _user(db)
    if not u or u.totp_confirmed:
        raise HTTPException(409, "No hay una instalación pendiente")
    if not verify_totp(u, body.code):
        log_event(db, "setup", False, ip, "código 2FA incorrecto")
        db.commit()
        raise HTTPException(400, "Código incorrecto. Revisa la hora del móvil y vuelve a probar.")
    codes, macs = new_recovery_codes()
    u.recovery_codes = macs
    u.totp_confirmed = True
    log_event(db, "setup", True, ip, "cuenta creada")
    create_session(db, u, request, response)
    db.commit()
    return {"recovery_codes": codes}


class LoginIn(BaseModel):
    password: str = Field(max_length=256)
    code: str = Field(max_length=20)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    check_rate_limit(db, ip)
    u = _user(db)
    pw_ok = verify_password(u.password_hash if (u and u.totp_confirmed) else None, body.password)
    code_ok = False
    used_recovery = False
    if pw_ok and u:
        code_ok = verify_totp(u, body.code)
        if not code_ok and len(body.code.strip()) >= 10:
            code_ok = used_recovery = use_recovery_code(u, body.code)
    if not (pw_ok and code_ok and u):
        # Contraseña buena + 2FA malo es una señal seria: alguien conoce tu contraseña
        log_event(db, "login", False, ip, PASSWORD_ALERT if pw_ok else "credenciales incorrectas")
        db.commit()
        raise HTTPException(401, "Contraseña o código incorrectos")
    log_event(db, "login", True, ip, "con código de recuperación" if used_recovery else None)
    create_session(db, u, request, response)
    db.commit()
    return {"ok": True, "used_recovery_code": used_recovery,
            "recovery_codes_left": len(u.recovery_codes or [])}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    destroy_session(db, request, response)
    db.commit()
    return {"ok": True}


class PasswordIn(BaseModel):
    current: str = Field(max_length=256)
    new: str = Field(max_length=256)
    code: str = Field(max_length=12)


@router.post("/password")
def change_password(body: PasswordIn, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    ip = client_ip(request)
    check_rate_limit(db, ip)
    if not verify_password(user.password_hash, body.current) or not verify_totp(user, body.code):
        log_event(db, "login", False, ip, "cambio de contraseña fallido")
        db.commit()
        raise HTTPException(400, "Contraseña actual o código incorrectos")
    problems = password_problems(body.new)
    if problems:
        raise HTTPException(400, "Contraseña débil: " + ", ".join(problems))
    user.password_hash = hash_password(body.new)
    current = session_token_hash(request)
    db.execute(delete(AuthSession).where(AuthSession.token_hash != current))
    log_event(db, "password", True, ip)
    db.commit()
    return {"ok": True}


class CodeIn(BaseModel):
    code: str = Field(max_length=12)


@router.post("/recovery-codes")
def regenerate_recovery(body: CodeIn, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    if not verify_totp(user, body.code):
        raise HTTPException(400, "Código incorrecto")
    codes, macs = new_recovery_codes()
    user.recovery_codes = macs
    log_event(db, "recovery", True, client_ip(request), "códigos regenerados")
    db.commit()
    return {"recovery_codes": codes}


@router.get("/sessions")
def sessions(request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    current = session_token_hash(request)
    rows = db.scalars(select(AuthSession).order_by(AuthSession.last_seen.desc())).all()
    return [{"id": s.token_hash[:12], "current": s.token_hash == current, "created_at": s.created_at,
             "last_seen": s.last_seen, "ip": s.ip, "user_agent": s.user_agent} for s in rows]


@router.post("/sessions/revoke-others")
def revoke_others(request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    current = session_token_hash(request)
    n = db.execute(delete(AuthSession).where(AuthSession.token_hash != current)).rowcount
    db.commit()
    return {"revoked": n}


@router.get("/events")
def events(user: User = Depends(require_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuthEvent).order_by(AuthEvent.id.desc()).limit(60)).all()
    return [{"ts": e.ts, "event": e.event, "ok": e.ok, "ip": e.ip, "detail": e.detail,
             "alert": (not e.ok) and e.detail == PASSWORD_ALERT} for e in rows]
