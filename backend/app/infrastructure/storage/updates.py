"""Persisted result of one series update."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Timeframe
from app.infrastructure.storage.errors import StorageError

_STATUSES = frozenset({"updated", "failed", "skipped"})

_UPSERT = """
INSERT INTO series_updates (
    asset_id, timeframe, adjustment, source, updated_at, bar_count, status, error
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (asset_id, timeframe, adjustment) DO UPDATE SET
    source = excluded.source,
    updated_at = excluded.updated_at,
    bar_count = excluded.bar_count,
    status = excluded.status,
    error = excluded.error
"""


@dataclass(frozen=True, slots=True)
class SeriesUpdate:
    """The latest update attempt for one raw, split, or other series."""

    asset_id: AssetId
    timeframe: Timeframe
    adjustment: Adjustment
    source: str
    updated_at: datetime
    bar_count: int
    status: str
    error: str


class SqliteSeriesUpdateRepository:
    """Stores one row per asset, timeframe, and adjustment."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, update: SeriesUpdate) -> None:
        if update.status not in _STATUSES:
            raise StorageError("update status is invalid")
        if update.bar_count < 0:
            raise StorageError("update bar_count cannot be negative")
        self._connection.execute(_UPSERT, _parameters(update))
        self._connection.commit()

    def get(
        self,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
    ) -> SeriesUpdate | None:
        row = self._connection.execute(
            """
            SELECT * FROM series_updates
            WHERE asset_id = ? AND timeframe = ? AND adjustment = ?
            """,
            (asset_id.value, timeframe.value, adjustment.value),
        ).fetchone()
        if row is None:
            return None
        return _update_from_row(row)

    def list_updates(self) -> tuple[SeriesUpdate, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM series_updates
            ORDER BY updated_at DESC, asset_id, timeframe
            """
        ).fetchall()
        return tuple(_update_from_row(row) for row in rows)


def _parameters(update: SeriesUpdate) -> tuple[object, ...]:
    return (
        update.asset_id.value,
        update.timeframe.value,
        update.adjustment.value,
        update.source,
        _stamp(update.updated_at),
        update.bar_count,
        update.status,
        update.error,
    )


def _stamp(moment: datetime) -> str:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise StorageError("update time must be timezone-aware")
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _update_from_row(row: sqlite3.Row) -> SeriesUpdate:
    return SeriesUpdate(
        asset_id=AssetId.parse(row["asset_id"]),
        timeframe=Timeframe.parse(row["timeframe"]),
        adjustment=Adjustment.parse(row["adjustment"]),
        source=row["source"],
        updated_at=datetime.fromisoformat(row["updated_at"].replace("Z", "+00:00")),
        bar_count=row["bar_count"],
        status=row["status"],
        error=row["error"],
    )
