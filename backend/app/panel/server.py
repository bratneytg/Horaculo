"""Servidor del panel de control (puerto propio, contraseña propia).

Corre en el mismo proceso que la app (comparte la base de datos, la clave y las colas de trabajo),
pero escucha en otro puerto y no comparte sesiones con ella. Seguridad:
- Contraseña propia (secrets/panel_password, mínimo 16 caracteres), comparación en tiempo constante.
- Bloqueo de 15 min tras 5 fallos desde una IP o 20 en total; cada intento queda en el registro de seguridad.
- Sesión en memoria (se pierde al reiniciar), cookie HttpOnly + SameSite=Strict, caduca a las 12 h.
- Peticiones que cambian algo: cabecera propia X-Panel y Origin del propio panel (contra CSRF).
- CSP con nonce y sin recursos externos; nada se guarda en caché.
- Pensado para escuchar solo en 127.0.0.1 y publicarse por Tailscale SIN Funnel (solo tu red privada).
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import jobs
from ..ai import models_cfg
from ..config import get_settings
from ..db import get_db
from ..models import AudioClip, AuthSession, Device, Entry
from ..security import log_event
from . import data

log = logging.getLogger("horaculo.panel")

COOKIE = "horaculo_panel"
SESSION_S = 12 * 3600
MAX_FAILS_IP = 5
MAX_FAILS_GLOBAL = 20
LOCK_S = 15 * 60
MIN_PASSWORD = 16
PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")

_lock = threading.Lock()
_sessions: dict[str, float] = {}
_fails: dict[str, tuple[int, float]] = {}
_global = [0, 0.0]


def _sha(s: str) -> bytes:
    return hashlib.sha256(s.encode()).digest()


def _ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "desconocida"


def _secure(request: Request) -> bool:
    return request.headers.get("x-forwarded-proto", request.url.scheme) == "https"


def _headers(nonce: str | None = None) -> dict[str, str]:
    csp = (f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; "
           "img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
           if nonce else "default-src 'none'; frame-ancestors 'none'")
    return {
        "Content-Security-Policy": csp, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow",
        "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Resource-Policy": "same-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    }


def _password() -> str | None:
    p = get_settings().resolved_panel_password()
    return p if p and len(p) >= MIN_PASSWORD else None


def _logged_in(request: Request) -> bool:
    token = request.cookies.get(COOKIE)
    if not token:
        return False
    with _lock:
        exp = _sessions.get(token)
        if not exp:
            return False
        if exp < time.time():
            _sessions.pop(token, None)
            return False
    return True


def require_panel(request: Request) -> None:
    if not _logged_in(request):
        raise HTTPException(401, "Sesión no iniciada")


def _hostname(host: str) -> str | None:
    return urlparse("//" + host.strip()).hostname


def _check_origin(request: Request) -> None:
    if request.headers.get("x-panel") != "1":
        raise HTTPException(403, "Petición rechazada")
    origin = request.headers.get("origin")
    if origin and origin != "null":
        # Se compara el nombre del equipo, sin el puerto. Tailscale reescribe la cabecera Host
        # (llega "horaculo-app:8001"), así que también vale el nombre público de Horaculo
        # (HORACULO_ALLOWED_ORIGINS, lo rellena servidor.sh publicar) en cualquier puerto.
        hosts = {_hostname(request.headers.get("host") or "")}
        if request.headers.get("x-forwarded-host"):
            hosts.add(_hostname(request.headers["x-forwarded-host"].split(",")[0]))
        hosts |= {urlparse(o.strip()).hostname for o in get_settings().allowed_origins.split(",") if o.strip()}
        hosts.discard(None)
        hosts.discard("")
        if urlparse(origin).hostname not in hosts:
            log.warning("Panel: origen rechazado (%s)", urlparse(origin).hostname)
            raise HTTPException(403, "Origen no permitido. En el servidor: bash scripts/servidor.sh publicar")


class LoginIn(BaseModel):
    clave: str = Field(max_length=256)


class ModelsIn(BaseModel):
    models: dict[str, str | None] = Field(default_factory=dict)
    polish: bool | None = None


class RetryIn(BaseModel):
    what: str = Field(pattern="^(audios|entradas)$")


def create_panel() -> FastAPI:
    app = FastAPI(title="Horaculo · Panel", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def _security(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            try:
                _check_origin(request)
            except HTTPException as exc:
                return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=_headers())
        response = await call_next(request)
        for k, v in _headers().items():
            response.headers.setdefault(k, v)
        return response

    @app.get("/healthz")
    def healthz():
        return Response("ok", media_type="text/plain")

    @app.get("/favicon.ico")
    def favicon():
        return Response(status_code=204)

    @app.get("/", response_class=HTMLResponse)
    def page():
        nonce = secrets.token_urlsafe(16)
        return HTMLResponse(PAGE.replace("__NONCE__", nonce), headers=_headers(nonce))

    @app.get("/api/sesion")
    def session(request: Request):
        return {"logged_in": _logged_in(request), "configured": _password() is not None}

    @app.post("/api/entrar")
    def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
        expected = _password()
        if not expected:
            raise HTTPException(503, "El panel no tiene contraseña. En el servidor: bash scripts/servidor.sh panel")
        ip = _ip(request)
        t = time.time()
        with _lock:
            n, until = _fails.get(ip, (0, 0.0))
            if until > t or _global[1] > t:
                wait = int(max(until, _global[1]) - t)
                raise HTTPException(429, f"Demasiados intentos. Espera {max(1, wait // 60)} min.")
        if not hmac.compare_digest(_sha(body.clave), _sha(expected)):
            with _lock:
                n += 1
                _fails[ip] = (0, t + LOCK_S) if n >= MAX_FAILS_IP else (n, 0.0)
                _global[0] += 1
                if _global[0] >= MAX_FAILS_GLOBAL:
                    _global[:] = [0, t + LOCK_S]
            log_event(db, "panel_login", False, ip)
            db.commit()
            log.warning("Panel: contraseña incorrecta")
            raise HTTPException(401, "Contraseña incorrecta")
        token = secrets.token_urlsafe(32)
        with _lock:
            _fails.pop(ip, None)
            _global[0] = 0
            for k in [k for k, exp in _sessions.items() if exp < t]:
                _sessions.pop(k, None)
            _sessions[token] = t + SESSION_S
        log_event(db, "panel_login", True, ip)
        db.commit()
        r = JSONResponse({"ok": True})
        r.set_cookie(COOKIE, token, max_age=SESSION_S, httponly=True, samesite="strict",
                     secure=_secure(request), path="/")
        return r

    @app.post("/api/salir")
    def logout(request: Request):
        token = request.cookies.get(COOKIE)
        if token:
            with _lock:
                _sessions.pop(token, None)
        r = JSONResponse({"ok": True})
        r.delete_cookie(COOKIE, path="/")
        return r

    auth = [Depends(require_panel)]

    @app.get("/api/datos", dependencies=auth)
    def datos(db: Session = Depends(get_db)):
        return data.overview(db)

    @app.post("/api/bd/comprobar", dependencies=auth)
    def db_check():
        from ..dbcheck import full

        return full()

    @app.put("/api/ia/modelos", dependencies=auth)
    def save_models(body: ModelsIn, db: Session = Depends(get_db)):
        try:
            return models_cfg.save(db, models=body.models, polish=body.polish)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/ia/probar", dependencies=auth)
    def test_ai():
        from ..routers.system import ai_test

        return ai_test()

    @app.post("/api/reintentar", dependencies=auth)
    def retry(body: RetryIn, db: Session = Depends(get_db)):
        from ..ai.services import analyze_entry
        from ..transcribe import transcribe_clip

        n = 0
        if body.what == "audios":
            for c in db.scalars(select(AudioClip).where(AudioClip.status == "error", AudioClip.has_file.is_(True))):
                c.status, c.error = "pending", None
                db.commit()
                jobs.submit(db, "transcribe", transcribe_clip, ref_id=c.id, heavy=True, clip_id=c.id)
                n += 1
        else:
            if not get_settings().ai_enabled:
                raise HTTPException(400, "La IA no está configurada")
            ids = db.scalars(select(Entry.id).where(Entry.private.is_(False), Entry.analysis.is_(None))).all()
            for entry_id in ids:
                jobs.submit(db, "analyze_entry", analyze_entry, ref_id=str(entry_id), entry_id=entry_id)
                n += 1
        return {"queued": n}

    @app.post("/api/sesiones/cerrar", dependencies=auth)
    def close_sessions(request: Request, db: Session = Depends(get_db)):
        n = db.execute(delete(AuthSession)).rowcount
        log_event(db, "panel_logout_all", True, _ip(request))
        db.commit()
        return {"closed": n}

    @app.delete("/api/dispositivos/{device_id}", dependencies=auth)
    def remove_device(device_id: str, request: Request, db: Session = Depends(get_db)):
        d = db.get(Device, device_id)
        if not d:
            raise HTTPException(404, "No existe")
        db.delete(d)
        log_event(db, "panel_device_removed", True, _ip(request))
        db.commit()
        return {"ok": True}

    return app


panel_app = create_panel()
