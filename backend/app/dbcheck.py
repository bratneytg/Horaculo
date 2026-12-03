"""Comprobaciones de la base de datos: que se puede leer y escribir, que la clave maestra es la suya,
que el archivo no está dañado y que lo cifrado se descifra. Lo usan /api/health, el panel y
`python -m app.cli dbcheck` (que llama `bash scripts/servidor.sh estado`)."""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone

from sqlalchemy import text

from .config import get_settings
from .crypto import vault
from .db import Base, EncryptedJSON, EncryptedText, engine


def ping() -> float:
    """SELECT 1 contra la base de datos. Devuelve la latencia en ms o lanza excepción."""
    t = time.perf_counter()
    with engine().connect() as conn:
        conn.exec_driver_sql("SELECT 1").scalar_one()
    return round((time.perf_counter() - t) * 1000, 2)


def _size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def quick() -> dict:
    """Comprobación rápida (milisegundos): conexión, modo WAL, escritura y clave."""
    s = get_settings()
    path = str(s.db_path.resolve())
    out: dict = {"ok": False, "path": path, "size": _size(path), "wal_size": _size(path + "-wal"), "problems": []}
    try:
        out["latency_ms"] = ping()
        with engine().begin() as conn:
            out["journal_mode"] = conn.exec_driver_sql("PRAGMA journal_mode").scalar()
            out["foreign_keys"] = bool(conn.exec_driver_sql("PRAGMA foreign_keys").scalar())
            out["sqlite"] = conn.exec_driver_sql("SELECT sqlite_version()").scalar()
            fp = conn.execute(text("SELECT value FROM meta WHERE key='key_fingerprint'")).scalar()
            out["key_ok"] = fp == vault().fingerprint
            # prueba de escritura real (dentro de la transacción, se confirma)
            conn.execute(text("INSERT INTO meta(key, value) VALUES('last_check', :v) "
                              "ON CONFLICT(key) DO UPDATE SET value=excluded.value"),
                         {"v": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        out["writable"] = True
    except Exception as exc:  # noqa: BLE001
        out["problems"].append(f"No se puede usar la base de datos: {type(exc).__name__}: {str(exc)[:200]}")
        return out
    if out["journal_mode"] != "wal":
        out["problems"].append(f"El modo de diario es «{out['journal_mode']}» y debería ser «wal».")
    if not out["foreign_keys"]:
        out["problems"].append("Las claves foráneas están desactivadas.")
    if not out["key_ok"]:
        out["problems"].append("La clave maestra no coincide con la de esta base de datos.")
    if not os.path.isdir(str(s.data_dir)) or not os.access(str(s.data_dir), os.W_OK):
        out["problems"].append(f"No se puede escribir en la carpeta de datos {s.data_dir}.")
    out["ok"] = not out["problems"]
    return out


def _encrypted_columns() -> list[tuple[str, str, str]]:
    cols = []
    for table in Base.metadata.sorted_tables:
        for col in table.columns:
            if isinstance(col.type, (EncryptedText, EncryptedJSON)):
                cols.append((table.name, col.name, col.type.label))
    return cols


def full(sample: int = 200) -> dict:
    """Comprobación completa (segundos): integridad del archivo, claves foráneas, descifrado de
    una muestra de cada columna cifrada y número de filas por tabla."""
    out = quick()
    if "latency_ms" not in out:
        return out
    with engine().connect() as conn:
        integrity = [r[0] for r in conn.exec_driver_sql("PRAGMA integrity_check").fetchall()]
        out["integrity"] = "ok" if integrity == ["ok"] else "; ".join(integrity[:5])
        if out["integrity"] != "ok":
            out["problems"].append(f"El archivo de la base de datos tiene daños: {out['integrity']}")
        fk = conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
        if fk:
            out["problems"].append(f"{len(fk)} filas apuntan a registros que ya no existen.")
        out["tables"] = {
            t.name: conn.execute(text(f'SELECT count(*) FROM "{t.name}"')).scalar_one()
            for t in Base.metadata.sorted_tables
        }
        checked = failed = 0
        bad_cols: set[str] = set()
        v = vault()
        for table, col, label in _encrypted_columns():
            rows = conn.execute(text(
                f'SELECT "{col}" FROM "{table}" WHERE "{col}" IS NOT NULL ORDER BY rowid DESC LIMIT :n'
            ), {"n": sample}).scalars()
            for raw in rows:
                checked += 1
                try:
                    v.decrypt_text(raw, label)
                except Exception:  # noqa: BLE001
                    failed += 1
                    bad_cols.add(f"{table}.{col}")
        out["decrypt"] = {"checked": checked, "failed": failed}
        if failed:
            out["problems"].append(f"{failed} de {checked} valores cifrados no se pueden descifrar ({', '.join(sorted(bad_cols))}).")
    out["ok"] = not out["problems"]
    return out
