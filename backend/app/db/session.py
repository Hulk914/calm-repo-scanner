"""SQLite WAL supports short concurrent transactions on a shared local volume."""

from functools import lru_cache

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine():
    settings = get_settings()
    settings.prepare_storage()
    engine = create_engine(settings.database_url, connect_args={"check_same_thread": False,
                           "timeout": settings.sqlite_busy_timeout_ms / 1000}, pool_pre_ping=True)

    @event.listens_for(engine, "connect")
    def configure_sqlite(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute(f"PRAGMA busy_timeout={settings.sqlite_busy_timeout_ms}")
        cursor.close()

    return engine


def session() -> Session:
    """Always create one session per unit of work, never across worker processes."""
    return Session(get_engine(), expire_on_commit=False)


def initialize_database() -> None:
    from app.db import models  # Register tables before metadata.create_all.
    Base.metadata.create_all(get_engine())
