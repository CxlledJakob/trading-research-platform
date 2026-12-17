"""SQLite connection setup."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.schema import (
    ALERTS_SQL,
    EDGE_SQL,
    EXPERIMENT_SQL,
    LIBRARY_SQL,
    MANUAL_SQL,
    MARKS_SQL,
    MINUTE_SQL,
    MONTE_SQL,
    OPTIMIZER_SQL,
    RUN_SOURCE_SQL,
    RUNS_SQL,
    SCHEMA_SQL,
    SCHEMA_VERSION,
    SERIES_UPDATES_SQL,
    SPLIT_SQL,
    TAXONOMY_SQL,
    UNIVERSE_SQL,
    VIEWS_SQL,
    WALK_SQL,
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

    Each block names the version that introduced it; every block after the
    stored version runs once. A database from a newer schema version is left
    untouched and rejected.
    """
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == SCHEMA_VERSION:
        return
    if not 0 <= version < SCHEMA_VERSION:
        raise StorageError(f"unsupported database version: {version}")
    _apply(connection, "".join(sql for since, sql in _BLOCKS if since > version))


_BLOCKS = (
    (1, SCHEMA_SQL),
    (2, SERIES_UPDATES_SQL),
    (3, RUNS_SQL),
    (4, MANUAL_SQL),
    (5, ALERTS_SQL),
    (6, RUN_SOURCE_SQL),
    (7, LIBRARY_SQL),
    (8, OPTIMIZER_SQL),
    (9, SPLIT_SQL),
    (10, WALK_SQL),
    (11, MONTE_SQL),
    (12, EDGE_SQL),
    (13, EXPERIMENT_SQL),
    (14, UNIVERSE_SQL),
    (15, MINUTE_SQL),
    (16, TAXONOMY_SQL),
    (17, MARKS_SQL),
    (18, VIEWS_SQL),
)


def _apply(connection: sqlite3.Connection, sql: str) -> None:
    connection.executescript(sql + f"\nPRAGMA user_version = {SCHEMA_VERSION};")
    connection.commit()
