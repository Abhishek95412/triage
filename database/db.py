"""SQLite connection and schema helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


@contextmanager
def connect(database_path: str | Path) -> Iterator[sqlite3.Connection]:
    """Open a row-oriented SQLite connection and always close it."""
    db = sqlite3.connect(str(database_path))
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@contextmanager
def transaction(db: sqlite3.Connection) -> Iterator[None]:
    """Commit a transaction on success and roll it back on failure."""
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def init_db(database_path: str | Path) -> None:
    """Create the database tables and indexes if they do not exist."""
    with connect(database_path) as db:
        db.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
