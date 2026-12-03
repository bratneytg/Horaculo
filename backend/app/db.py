"""Motor SQLite, sesión y tipos de columna cifrados."""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import Text, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from .crypto import vault


class Base(DeclarativeBase):
    pass


class EncryptedText(TypeDecorator):
    """Texto cifrado con AES-GCM. El nombre lógico del campo se usa como AAD para
    impedir que un valor cifrado se mueva a otra columna."""

    impl = Text
    cache_ok = True

    def __init__(self, label: str, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.label = label

    def process_bind_param(self, value: str | None, dialect: Any) -> str | None:
        if value is None:
            return None
        return vault().encrypt_text(str(value), self.label)

    def process_result_value(self, value: str | None, dialect: Any) -> str | None:
        if value is None:
            return None
        return vault().decrypt_text(value, self.label)


class EncryptedJSON(TypeDecorator):
    impl = Text
    cache_ok = True

    def __init__(self, label: str, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.label = label

    def process_bind_param(self, value: Any, dialect: Any) -> str | None:
        if value is None:
            return None
        return vault().encrypt_text(json.dumps(value, ensure_ascii=False), self.label)

    def process_result_value(self, value: str | None, dialect: Any) -> Any:
        if value is None:
            return None
        return json.loads(vault().decrypt_text(value, self.label))


_engine: Engine | None = None
SessionLocal = sessionmaker(autoflush=False, expire_on_commit=False)


def init_engine(db_path: str) -> Engine:
    global _engine
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    _engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False, "timeout": 30},
        pool_pre_ping=True,   # descarta conexiones rotas antes de usarlas
        future=True,
    )

    @event.listens_for(_engine, "connect")
    def _pragmas(dbapi_conn, _record):  # noqa: ANN001
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA secure_delete=ON")  # sobrescribe con ceros lo borrado
        cur.execute("PRAGMA busy_timeout=30000")
        cur.close()

    SessionLocal.configure(bind=_engine)
    Base.metadata.create_all(_engine)
    _add_missing_columns(_engine)
    try:
        os.chmod(db_path, 0o600)
    except OSError:
        pass
    return _engine


def _add_missing_columns(eng: Engine) -> None:
    """Migración aditiva: create_all crea tablas nuevas pero no columnas nuevas en tablas que
    ya existen. Con la actualización automática, cada versión puede añadir columnas; aquí se
    añaden (como opcionales) sin tocar los datos. Nunca se borra ni se cambia nada."""
    import logging

    log = logging.getLogger("horaculo.db")
    with eng.begin() as conn:
        for table in Base.metadata.sorted_tables:
            existing = {row[1] for row in conn.exec_driver_sql(f'PRAGMA table_info("{table.name}")')}
            for col in table.columns:
                if col.name in existing:
                    continue
                ddl_type = col.type.compile(dialect=eng.dialect)
                conn.exec_driver_sql(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {ddl_type}')
                log.warning("Migración: añadida la columna %s.%s", table.name, col.name)


def engine() -> Engine:
    assert _engine is not None, "engine no inicializado"
    return _engine


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
