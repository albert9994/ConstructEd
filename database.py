"""Motorul SQLite, sesiunea SQLAlchemy și inițializarea automată a schemei."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timezone

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

import config

SCHEMA_VERSION = 1

engine = create_engine(
    config.DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 15},
    # O clasă întreagă face polling simultan: pool-ul implicit (5+10) ar fi prea mic.
    pool_size=20,
    max_overflow=40,
)


@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    """UTC fără tzinfo (SQLite nu păstrează fusul orar)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


# Migrări viitoare: {versiune_țintă: ["ALTER TABLE ...", ...]}
MIGRATIONS: dict[int, list[str]] = {}


def init_db() -> None:
    """Creează tabelele lipsă și aplică migrările în ordine (PRAGMA user_version)."""
    import models  # noqa: F401  (înregistrează tabelele)

    with engine.connect() as connection:
        current = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        for version in sorted(MIGRATIONS):
            if current and version > current:
                for statement in MIGRATIONS[version]:
                    connection.exec_driver_sql(statement)
        connection.exec_driver_sql(f"PRAGMA user_version = {SCHEMA_VERSION}")
