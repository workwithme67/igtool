"""
Database engine, session factory, and initialization.
"""
from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from igtool.database.models import Base

# ─────────────────────────── Path ───────────────────────────

def get_db_path() -> Path:
    """Return the path to the SQLite database file."""
    db_dir = Path(os.environ.get("IGTOOL_DB_DIR", Path.home() / ".igtool"))
    db_dir.mkdir(parents=True, exist_ok=True)
    return db_dir / "igtool.db"


def get_db_url() -> str:
    """Return the SQLAlchemy database URL."""
    return os.environ.get("IGTOOL_DB_URL", f"sqlite:///{get_db_path()}")


# ─────────────────────────── Engine ─────────────────────────

_engine = None
_SessionLocal = None


def get_engine():
    """Return (and create if needed) the SQLAlchemy engine."""
    global _engine
    if _engine is None:
        _engine = create_engine(
            get_db_url(),
            connect_args={"check_same_thread": False},
            echo=False,
        )
        # Enable WAL mode for better concurrency
        @event.listens_for(_engine, "connect")
        def set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return _engine


def get_session_factory() -> sessionmaker:
    """Return (and create if needed) the session factory."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(), autocommit=False, autoflush=False
        )
    return _SessionLocal


from contextlib import contextmanager


@contextmanager
def get_session():
    """Context-manager that yields a database session and commits/rolls back."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_raw_session() -> Session:
    """Return a raw (non-context-managed) database session for internal use."""
    return get_session_factory()()


def init_db() -> None:
    """Create all tables if they do not exist."""
    Base.metadata.create_all(bind=get_engine())


def reset_engine() -> None:
    """Reset the engine (used in tests to swap to in-memory DB)."""
    global _engine, _SessionLocal
    _engine = None
    _SessionLocal = None
