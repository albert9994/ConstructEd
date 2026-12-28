"""SQLite engine, SQLAlchemy session and automatic schema setup."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timezone

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

import config

SCHEMA_VERSION = 4

engine = create_engine(
    config.DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
    # A whole room polls at once: the default pool (5+10) would be too small.
    pool_size=20,
    max_overflow=40,
)


@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    """UTC without tzinfo (SQLite does not keep time zones)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


# Columns added after the first version: {table: {column: SQL definition}}.
ADDED_COLUMNS = {
    "rooms": {
        "clues_json": "JSON",
        "hint_text": "TEXT NOT NULL DEFAULT ''",
        "hint_detail": "TEXT NOT NULL DEFAULT ''",
        "scene_key": "VARCHAR(20) NOT NULL DEFAULT ''",
        "chest_puzzle_json": "JSON",
    },
    "session_participants": {"progress_json": "JSON"},
    "live_sessions": {
        "broadcast_text": "TEXT NOT NULL DEFAULT ''",
        "broadcast_id": "INTEGER NOT NULL DEFAULT 0",
        "broadcast_at": "DATETIME",
    },
}


def init_db() -> None:
    """Create missing tables and add missing columns to existing databases without deleting data.

    Each column is checked on its own, so running it again (or after an interruption) is safe.
    """
    import models  # noqa: F401  (registers the tables)

    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        for table, columns in ADDED_COLUMNS.items():
            existing = {row[1] for row in connection.exec_driver_sql(f"PRAGMA table_info({table})")}
            for name, definition in columns.items():
                if name not in existing:
                    connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
        connection.exec_driver_sql(f"PRAGMA user_version = {SCHEMA_VERSION}")
