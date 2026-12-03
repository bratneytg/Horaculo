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
    check_rate_limit, client_ip, create_session, current_session, destroy_session, hash_password, log_event,
    password_problems, require_user, session_token_hash, verify_password,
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
def setup(body: SetupIn, request: Request, response: Response, db: Session = Depends(get_db)):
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
    # totp_confirmed se conserva como "cuenta lista" (ya no hay 2FA: contraseña + huella)
    if u is None:
        u = User(password_hash=hash_password(body.password), totp_secret="", totp_confirmed=True)
        db.add(u)
    else:
        u.password_hash = hash_password(body.password)
        u.totp_confirmed = True
    db.flush()
    log_event(db, "setup", True, ip, "cuenta creada")
    create_session(db, u, request, response)
    db.commit()
    return {"ok": True}


class LoginIn(BaseModel):
    password: str = Field(max_length=256)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    check_rate_limit(db, ip)
    u = _user(db)
    ok = verify_password(u.password_hash if (u and u.totp_confirmed) else None, body.password)
    if not (ok and u):
        log_event(db, "login", False, ip, "contraseña incorrecta")
        db.commit()
        raise HTTPException(401, "Contraseña incorrecta")
    log_event(db, "login", True, ip, "con contraseña")
    create_session(db, u, request, response)
    db.commit()
    return {"ok": True}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    destroy_session(db, request, response)
    db.commit()
    return {"ok": True}


class PasswordIn(BaseModel):
    current: str = Field(max_length=256)
    new: str = Field(max_length=256)


@router.post("/password")
def change_password(body: PasswordIn, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    ip = client_ip(request)
    check_rate_limit(db, ip)
    if not verify_password(user.password_hash, body.current):
        log_event(db, "login", False, ip, "cambio de contraseña fallido")
        db.commit()
        raise HTTPException(400, "La contraseña actual no es correcta")
    problems = password_problems(body.new)
    if problems:
        raise HTTPException(400, "Contraseña débil: " + ", ".join(problems))
    user.password_hash = hash_password(body.new)
    current = session_token_hash(request)
    db.execute(delete(AuthSession).where(AuthSession.token_hash != current))
    log_event(db, "password", True, ip)
    db.commit()
    return {"ok": True}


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
    return [{"ts": e.ts, "event": e.event, "ok": e.ok, "ip": e.ip, "detail": e.detail} for e in rows]
