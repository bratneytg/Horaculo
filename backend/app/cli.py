"""Utilidades de línea de comandos.

    python -m app.cli genkey          -> genera una clave maestra nueva
    python -m app.cli gentoken        -> genera un token de instalación
    python -m app.cli reset-account   -> borra la cuenta y los móviles vinculados (NO los datos) para repetir el setup
    python -m app.cli dbcheck         -> comprueba la base de datos (conexión, clave, integridad, descifrado)
    python -m app.cli genpanel        -> genera una contraseña para el panel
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
    elif cmd == "genpanel":
        print(secrets.token_urlsafe(18))
    elif cmd == "dbcheck":
        import json

        from .config import get_settings
        from .crypto import init_vault
        from .db import init_engine
        from .dbcheck import full

        s = get_settings()
        key = s.resolved_master_key()
        if not key:
            sys.exit("Falta la clave maestra")
        init_vault(key)
        if not s.db_path.exists():
            sys.exit(f"No existe la base de datos en {s.db_path}")
        init_engine(str(s.db_path))
        r = full()
        if "--json" in sys.argv:
            print(json.dumps(r, ensure_ascii=False, default=str))
        else:
            mb = r.get("size", 0) / 1e6
            print(f"Base de datos: {r['path']} ({mb:.1f} MB, SQLite {r.get('sqlite', '?')}, modo {r.get('journal_mode', '?')})")
            if "latency_ms" in r:
                print(f"Conexión: correcta ({r['latency_ms']} ms), escritura {'correcta' if r.get('writable') else 'FALLA'}")
                print(f"Clave maestra: {'la correcta' if r.get('key_ok') else 'NO COINCIDE'}")
            if "integrity" in r:
                print(f"Integridad del archivo: {r['integrity']}")
                d = r["decrypt"]
                print(f"Descifrado: {d['checked'] - d['failed']} de {d['checked']} valores de muestra correctos")
                t = r["tables"]
                print(f"Contenido: {t.get('entries', 0)} entradas, {t.get('profile_versions', 0)} perfiles, "
                      f"{t.get('scenarios', 0)} simulaciones, {t.get('jobs', 0)} tareas")
            for p in r["problems"]:
                print(f"PROBLEMA: {p}")
            print("Todo correcto." if r["ok"] else "Hay problemas.")
        sys.exit(0 if r["ok"] else 1)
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
