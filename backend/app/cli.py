"""Utilidades de línea de comandos.

    python -m app.cli genkey          -> genera una clave maestra nueva
    python -m app.cli gentoken        -> genera un token de instalación
    python -m app.cli reset-account   -> borra la cuenta y los móviles vinculados (NO los datos) para repetir el setup
"""
from __future__ import annotations

import secrets
import sys

from .crypto import generate_master_key


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "genkey":
        print(generate_master_key())
    elif cmd == "gentoken":
        print(secrets.token_urlsafe(24))
    elif cmd == "reset-account":
        from sqlalchemy import delete

        from .config import get_settings
        from .crypto import init_vault
        from .db import db_session, init_engine
        from .models import AuthSession, Device, User

        s = get_settings()
        key = s.resolved_master_key()
        if not key:
            sys.exit("Falta la clave maestra")
        init_vault(key)
        init_engine(str(s.db_path))
        with db_session() as db:
            db.execute(delete(AuthSession))
            db.execute(delete(Device))
            db.execute(delete(User))
            db.commit()
        print("Cuenta borrada (tus datos siguen intactos). Vuelve a abrir la web y repite el setup con el token.")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
