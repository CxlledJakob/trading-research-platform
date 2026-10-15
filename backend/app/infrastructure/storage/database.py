"""SQLite connection setup."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.schema import (
    SCHEMA_SQL,
    SCHEMA_VERSION,
    SERIES_UPDATES_SQL,
)


def connect(path: Path) -> sqlite3.Connection:
    """Open a SQLite database with foreign keys enabled."""
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def initialize(connection: sqlite3.Connection) -> None:
    """Create the schema, or add the update log to a version-1 database.

    A database from a newer schema version is left untouched and rejected.
    """
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        _apply(connection, SCHEMA_SQL + SERIES_UPDATES_SQL)
        return
    if version == 1:
        _apply(connection, SERIES_UPDATES_SQL)
        return
    if version != SCHEMA_VERSION:
        raise StorageError(f"unsupported database version: {version}")


def _apply(connection: sqlite3.Connection, sql: str) -> None:
    connection.executescript(sql + f"\nPRAGMA user_version = {SCHEMA_VERSION};")
    connection.commit()
