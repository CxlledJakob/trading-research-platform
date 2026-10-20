"""SQLite connection setup."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.schema import (
    ALERTS_SQL,
    MANUAL_SQL,
    RUN_SOURCE_SQL,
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
    """Create the schema, or add later tables and columns to an older database.

    A database from a newer schema version is left untouched and rejected.
    """
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    steps = {
        0: SCHEMA_SQL + SERIES_UPDATES_SQL + RUNS_SQL + MANUAL_SQL + ALERTS_SQL,
        1: SERIES_UPDATES_SQL + RUNS_SQL + MANUAL_SQL + ALERTS_SQL,
        2: RUNS_SQL + MANUAL_SQL + ALERTS_SQL,
        3: MANUAL_SQL + ALERTS_SQL,
        4: ALERTS_SQL,
        5: "",
    }
    if version == SCHEMA_VERSION:
        return
    if version not in steps:
        raise StorageError(f"unsupported database version: {version}")
    _apply(connection, steps[version] + RUN_SOURCE_SQL)


def _apply(connection: sqlite3.Connection, sql: str) -> None:
    connection.executescript(sql + f"\nPRAGMA user_version = {SCHEMA_VERSION};")
    connection.commit()
