"""SQLite repository for provider symbol mappings."""

from __future__ import annotations

import sqlite3

from app.domain.assets.mapping import SymbolMapping
from app.domain.ids import AssetId
from app.domain.market_data.bar import Timeframe
from app.infrastructure.storage.errors import StorageError

_INSERT = """
INSERT INTO symbol_mappings (
    asset_id, provider, provider_symbol, market, timeframe, priority
) VALUES (?, ?, ?, ?, ?, ?)
"""


class SqliteSymbolMappingRepository:
    """Stores provider symbols apart from the asset master record."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def insert(self, mapping: SymbolMapping) -> None:
        found = self._connection.execute(
            "SELECT 1 FROM assets WHERE asset_id = ?",
            (mapping.asset_id.value,),
        ).fetchone()
        if found is None:
            raise StorageError("asset does not exist")
        try:
            self._connection.execute(_INSERT, _parameters(mapping))
            self._connection.commit()
        except sqlite3.IntegrityError as exc:
            self._connection.rollback()
            raise StorageError("symbol mapping already exists") from exc

    def list_for_asset(self, asset_id: AssetId) -> tuple[SymbolMapping, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM symbol_mappings
            WHERE asset_id = ?
            ORDER BY priority, provider, market, timeframe
            """,
            (asset_id.value,),
        ).fetchall()
        return tuple(_mapping_from_row(row) for row in rows)

    def list_all(self) -> tuple[SymbolMapping, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM symbol_mappings
            ORDER BY asset_id, priority, provider, timeframe
            """
        ).fetchall()
        return tuple(_mapping_from_row(row) for row in rows)


def _parameters(mapping: SymbolMapping) -> tuple[object, ...]:
    market = mapping.market if mapping.market is not None else ""
    return (
        mapping.asset_id.value,
        mapping.provider,
        mapping.provider_symbol,
        market,
        mapping.timeframe.value,
        mapping.priority,
    )


def _mapping_from_row(row: sqlite3.Row) -> SymbolMapping:
    market = row["market"] or None
    return SymbolMapping(
        asset_id=AssetId.parse(row["asset_id"]),
        provider=row["provider"],
        provider_symbol=row["provider_symbol"],
        timeframe=Timeframe.parse(row["timeframe"]),
        priority=row["priority"],
        market=market,
    )
