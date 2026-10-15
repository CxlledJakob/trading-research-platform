"""SQLite connection setup."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.schema import SCHEMA_SQL, SCHEMA_VERSION


def connect(path: Path) -> sqlite3.Connection:
    """Open a SQLite database with foreign keys enabled."""
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def initialize(connection: sqlite3.Connection) -> None:
    """Create the schema once.

    A database from another schema version is left untouched and rejected.
    """
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        connection.executescript(
            SCHEMA_SQL + f"\nPRAGMA user_version = {SCHEMA_VERSION};"
        )
        connection.commit()
        return
    if version != SCHEMA_VERSION:
        raise StorageError(f"unsupported database version: {version}")
