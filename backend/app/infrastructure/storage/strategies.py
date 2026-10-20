"""SQLite storage for library strategies and their fixed versions."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from app.domain.market_data.time import to_utc
from app.domain.research.strategy_version import StrategyKind
from app.infrastructure.storage.errors import StorageError


@dataclass(frozen=True, slots=True)
class StoredStrategy:
    strategy_id: str
    name: str
    kind: StrategyKind
    archived: bool
    created_at: datetime


@dataclass(frozen=True, slots=True)
class StoredVersion:
    """One version as stored: canonical program text and parameter JSON."""

    strategy_id: str
    version: int
    source: str
    parameters: str
    notes: str
    created_at: datetime


class SqliteStrategyRepository:
    """Strategies keep their versions; a stored version is never rewritten."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def strategies(self, *, archived: bool) -> tuple[StoredStrategy, ...]:
        rows = self._connection.execute(
            f"""
            SELECT strategy_id, name, kind, archived, created_at
            FROM strategies
            {"" if archived else "WHERE archived = 0"}
            ORDER BY created_at, strategy_id
            """
        ).fetchall()
        return tuple(_strategy(row) for row in rows)

    def get(self, strategy_id: str) -> StoredStrategy | None:
        row = self._connection.execute(
            """
            SELECT strategy_id, name, kind, archived, created_at
            FROM strategies
            WHERE strategy_id = ?
            """,
            (strategy_id,),
        ).fetchone()
        return None if row is None else _strategy(row)

    def versions(self, strategy_id: str) -> tuple[StoredVersion, ...]:
        rows = self._connection.execute(
            """
            SELECT strategy_id, version, source, parameters, notes, created_at
            FROM strategy_versions
            WHERE strategy_id = ?
            ORDER BY version
            """,
            (strategy_id,),
        ).fetchall()
        return tuple(_version(row) for row in rows)

    def version(self, strategy_id: str, version: int) -> StoredVersion | None:
        row = self._connection.execute(
            """
            SELECT strategy_id, version, source, parameters, notes, created_at
            FROM strategy_versions
            WHERE strategy_id = ? AND version = ?
            """,
            (strategy_id, version),
        ).fetchone()
        return None if row is None else _version(row)

    def latest_versions(self) -> dict[str, int]:
        rows = self._connection.execute(
            """
            SELECT strategy_id, MAX(version)
            FROM strategy_versions
            GROUP BY strategy_id
            """
        ).fetchall()
        return {row[0]: row[1] for row in rows}

    def create(self, strategy: StoredStrategy, first: StoredVersion) -> None:
        if first.version != 1 or first.strategy_id != strategy.strategy_id:
            raise StorageError("a new strategy starts with its own version 1")
        self._connection.execute("BEGIN")
        try:
            self._connection.execute(
                """
                INSERT INTO strategies (
                    strategy_id, name, kind, archived, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    strategy.strategy_id,
                    strategy.name,
                    strategy.kind.value,
                    1 if strategy.archived else 0,
                    to_utc(strategy.created_at).isoformat(),
                ),
            )
            self._insert_version(first)
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

    def add_version(self, version: StoredVersion) -> None:
        """Append the next version number; a gap or a reused number fails."""
        self._connection.execute("BEGIN")
        try:
            latest = self._connection.execute(
                "SELECT MAX(version) FROM strategy_versions WHERE strategy_id = ?",
                (version.strategy_id,),
            ).fetchone()[0]
            if latest is None or version.version != latest + 1:
                raise StorageError("versions are numbered without gaps")
            self._insert_version(version)
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

    def set_archived(self, strategy_id: str, archived: bool) -> None:
        updated = self._connection.execute(
            "UPDATE strategies SET archived = ? WHERE strategy_id = ?",
            (1 if archived else 0, strategy_id),
        )
        if updated.rowcount != 1:
            self._connection.rollback()
            raise StorageError("unknown strategy")
        self._connection.commit()

    def _insert_version(self, version: StoredVersion) -> None:
        self._connection.execute(
            """
            INSERT INTO strategy_versions (
                strategy_id, version, source, parameters, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                version.strategy_id,
                version.version,
                version.source,
                version.parameters,
                version.notes,
                to_utc(version.created_at).isoformat(),
            ),
        )


def _strategy(row: sqlite3.Row) -> StoredStrategy:
    return StoredStrategy(
        strategy_id=row["strategy_id"],
        name=row["name"],
        kind=StrategyKind(row["kind"]),
        archived=bool(row["archived"]),
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _version(row: sqlite3.Row) -> StoredVersion:
    return StoredVersion(
        strategy_id=row["strategy_id"],
        version=row["version"],
        source=row["source"],
        parameters=row["parameters"],
        notes=row["notes"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )
