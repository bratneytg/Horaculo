"""Punto de entrada de Horaculo."""
from __future__ import annotations

import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from . import jobs
from .config import get_settings
from .crypto import CryptoError, generate_master_key, init_vault
from .db import db_session, init_engine
from .models import Meta
from .routers import audio, auth, devices, entries, missions, profile, questions, scenarios, system

log = logging.getLogger("horaculo")

UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "media-src 'self' blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'self'"
)


class SecurityMiddleware(BaseHTTPMiddleware):
    """Cabeceras de seguridad + protección CSRF (cabecera propia y Origin) para la API."""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/") and request.method in UNSAFE:
            if request.headers.get("x-horaculo") != "1":
                return JSONResponse({"detail": "Petición rechazada (CSRF)"}, status_code=403)
            origin = request.headers.get("origin")
            if origin and origin != "null":
                s = get_settings()
                allowed = {(request.headers.get("host") or "").strip()}
                if s.trust_proxy and request.headers.get("x-forwarded-host"):
                    allowed.add(request.headers["x-forwarded-host"].split(",")[0].strip())
                allowed |= {urlparse(o.strip()).netloc for o in s.allowed_origins.split(",") if o.strip()}
                if urlparse(origin).netloc not in allowed:
                    return JSONResponse({"detail": "Origen no permitido"}, status_code=403)
        response = await call_next(request)
        h = response.headers
        h["Content-Security-Policy"] = CSP
        h["X-Content-Type-Options"] = "nosniff"
        h["X-Frame-Options"] = "DENY"
        h["Referrer-Policy"] = "no-referrer"
        h["X-Robots-Tag"] = "noindex, nofollow"
        h["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=(), payment=(), usb=()"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        h["Cross-Origin-Resource-Policy"] = "same-origin"
        if get_settings().cookie_secure:
            h["Strict-Transport-Security"] = "max-age=31536000"
        if path.startswith("/api/"):
            h["Cache-Control"] = "no-store"
        return response


def _init_crypto() -> None:
    s = get_settings()
    key = s.resolved_master_key()
    if not key:
        if s.dev:
            dev_key = s.data_dir / "dev-master.key"
            s.data_dir.mkdir(parents=True, exist_ok=True)
            if not dev_key.exists():
                dev_key.write_text(generate_master_key())
                os.chmod(dev_key, 0o600)
            key = dev_key.read_text().strip()
            log.warning("MODO DEV: usando clave maestra de desarrollo en %s", dev_key)
        else:
            sys.exit("ERROR: falta la clave maestra (HORACULO_MASTER_KEY o HORACULO_MASTER_KEY_FILE). "
                     "Ejecuta scripts/install.sh o genera una con: python -m app.cli genkey")
    vault = init_vault(key)
    if not os.access(str(s.data_dir), os.W_OK):
        sys.exit(f"ERROR: no puedo escribir en la carpeta de datos {s.data_dir} (revisa los permisos del volumen).")
    init_engine(str(s.db_path))
    with db_session() as db:
        fp = db.get(Meta, "key_fingerprint")
        if fp is None:
            db.add(Meta(key="key_fingerprint", value=vault.fingerprint))
            db.commit()
        elif fp.value != vault.fingerprint:
            raise CryptoError("La clave maestra no coincide con la de esta base de datos. "
                              "No arranco para no corromper datos.")
    from .db import engine

    with engine().connect() as conn:
        qc = [r[0] for r in conn.exec_driver_sql("PRAGMA quick_check").fetchall()]
        mode = conn.exec_driver_sql("PRAGMA journal_mode").scalar()
    if qc != ["ok"]:
        log.critical("La base de datos tiene daños: %s. Haz una copia de data/ y ejecuta: "
                     "bash scripts/servidor.sh estado", "; ".join(qc[:3]))
    log.info("Base de datos lista: %s (modo %s)", s.db_path, mode)


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(s.data_dir, 0o700)
    except OSError:
        pass
    _init_crypto()
    from .ai import models_cfg

    models_cfg.reset_cache()
    with db_session() as db:
        if models_cfg.migrate_old_defaults(db):
            log.info("Recogida de datos cambiada a Haiku (antes Sonnet por el .env de ejemplo)")
    jobs.recover_interrupted()
    with db_session() as db:
        questions.seed_bank(db)
    if not s.resolved_setup_token():
        log.warning("No hay HORACULO_SETUP_TOKEN: no se podrá crear la cuenta hasta configurarlo.")
    if not s.ai_enabled:
        log.warning("Sin ANTHROPIC_API_KEY: la IA está desactivada (activa HORACULO_AI_MOCK=true para la demo).")
    yield
    jobs.shutdown()


def create_app() -> FastAPI:
    s = get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = FastAPI(
        title="Horaculo", lifespan=lifespan,
        docs_url="/api/docs" if s.dev else None, redoc_url=None,
        openapi_url="/api/openapi.json" if s.dev else None,
    )
    app.add_middleware(SecurityMiddleware)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        msgs = []
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", []) if x != "body")
            msgs.append(f"{loc}: {err.get('msg')}" if loc else err.get("msg"))
        return JSONResponse({"detail": "; ".join(msgs)[:500]}, status_code=422)

    for r in (auth, devices, entries, audio, questions, profile, scenarios, missions, system):
        app.include_router(r.router)

    @app.api_route("/api/health", methods=["GET", "HEAD"])
    def health():
        # Si la base de datos no responde, el contenedor se marca como no sano y la
        # actualización automática vuelve a la versión anterior.
        from .dbcheck import ping

        try:
            return {"ok": True, "db_ms": ping()}
        except Exception:  # noqa: BLE001
            log.exception("La base de datos no responde")
            return JSONResponse({"ok": False, "detail": "La base de datos no responde"}, status_code=503)

    static = s.static_dir or Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if static.exists():
        assets = static / "assets"
        if assets.exists():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")
        index = static / "index.html"

        @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
        def spa(full_path: str):
            if full_path.startswith("api/"):
                return JSONResponse({"detail": "No encontrado"}, status_code=404)
            candidate = (static / full_path).resolve()
            if full_path and candidate.is_file() and static.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return app


app = create_app()
