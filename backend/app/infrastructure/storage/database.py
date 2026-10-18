"""SQLite connection setup."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.schema import (
    ALERTS_SQL,
    MANUAL_SQL,
    RUNS_SQL,
    SCHEMA_SQL,
    SCHEMA_VERSION,
    SERIES_UPDATES_SQL,
)


def connect(path: Path) -> sqlite3.Connection:
    """Open a SQLite database with foreign keys enabled.

    Request handlers run on worker threads, so the connection is not pinned
    to the thread that opened it. One connection is still used by one caller
    at a time.
    """
    connection = sqlite3.connect(path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def initialize(connection: sqlite3.Connection) -> None:
    """Create the schema, or add later tables to an older database.

    A database from a newer schema version is left untouched and rejected.
    """
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        _apply(
            connection,
            SCHEMA_SQL + SERIES_UPDATES_SQL + RUNS_SQL + MANUAL_SQL + ALERTS_SQL,
        )
        return
    if version == 1:
        _apply(connection, SERIES_UPDATES_SQL + RUNS_SQL + MANUAL_SQL + ALERTS_SQL)
        return
    if version == 2:
        _apply(connection, RUNS_SQL + MANUAL_SQL + ALERTS_SQL)
        return
    if version == 3:
        _apply(connection, MANUAL_SQL + ALERTS_SQL)
        return
    if version == 4:
        _apply(connection, ALERTS_SQL)
        return
    if version != SCHEMA_VERSION:
        raise StorageError(f"unsupported database version: {version}")


def _apply(connection: sqlite3.Connection, sql: str) -> None:
    connection.executescript(sql + f"\nPRAGMA user_version = {SCHEMA_VERSION};")
    connection.commit()
