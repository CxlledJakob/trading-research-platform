"""SQLite repository for asset master records."""

from __future__ import annotations

import sqlite3

from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.money import Currency
from app.infrastructure.storage.errors import StorageError

_INSERT = """
INSERT INTO assets (
    asset_id, symbol, name, asset_type, currency, active,
    isin, wkn, country, exchange, sector, industry,
    research_enabled, optimization_enabled, deep_intraday_enabled
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_UPDATE = """
UPDATE assets
SET symbol = ?, name = ?, asset_type = ?, currency = ?, active = ?,
    isin = ?, wkn = ?, country = ?, exchange = ?, sector = ?, industry = ?,
    research_enabled = ?, optimization_enabled = ?, deep_intraday_enabled = ?
WHERE asset_id = ?
"""


class SqliteAssetRepository:
    """Stores assets. ``asset_id`` is the primary key and is never rewritten."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def insert(self, asset: Asset) -> None:
        try:
            self._connection.execute(_INSERT, _parameters(asset))
            self._connection.commit()
        except sqlite3.IntegrityError as exc:
            self._connection.rollback()
            _raise_conflict(exc)

    def update(self, asset: Asset) -> None:
        if self.get(asset.asset_id) is None:
            raise StorageError("asset does not exist")
        try:
            self._connection.execute(_UPDATE, _update_parameters(asset))
            self._connection.commit()
        except sqlite3.IntegrityError as exc:
            self._connection.rollback()
            _raise_conflict(exc)

    def get(self, asset_id: AssetId) -> Asset | None:
        row = self._connection.execute(
            "SELECT * FROM assets WHERE asset_id = ?",
            (asset_id.value,),
        ).fetchone()
        if row is None:
            return None
        return _asset_from_row(row)

    def get_by_symbol(self, symbol: str) -> Asset | None:
        row = self._connection.execute(
            "SELECT * FROM assets WHERE symbol = ?",
            (symbol,),
        ).fetchone()
        if row is None:
            return None
        return _asset_from_row(row)

    def list_assets(self) -> tuple[Asset, ...]:
        rows = self._connection.execute(
            "SELECT * FROM assets ORDER BY symbol"
        ).fetchall()
        return tuple(_asset_from_row(row) for row in rows)

    def taxonomy_unseeded(self) -> tuple[Asset, ...]:
        """Assets the starter taxonomy has not been applied to yet."""
        rows = self._connection.execute(
            "SELECT * FROM assets WHERE taxonomy_seeded = 0 ORDER BY symbol"
        ).fetchall()
        return tuple(_asset_from_row(row) for row in rows)

    def mark_taxonomy_seeded(self, asset_id: AssetId) -> None:
        """Keep the starter taxonomy from touching this asset again."""
        self._connection.execute(
            "UPDATE assets SET taxonomy_seeded = 1 WHERE asset_id = ?",
            (asset_id.value,),
        )
        self._connection.commit()


def _parameters(asset: Asset) -> tuple[object, ...]:
    return (
        asset.asset_id.value,
        asset.symbol,
        asset.name,
        asset.asset_type.value,
        asset.currency.code,
        int(asset.active),
        asset.isin,
        asset.wkn,
        asset.country,
        asset.exchange,
        asset.sector,
        asset.industry,
        int(asset.research_enabled),
        int(asset.optimization_enabled),
        int(asset.deep_intraday_enabled),
    )


def _update_parameters(asset: Asset) -> tuple[object, ...]:
    values = _parameters(asset)
    return (*values[1:], values[0])


def _asset_from_row(row: sqlite3.Row) -> Asset:
    return Asset(
        asset_id=AssetId.parse(row["asset_id"]),
        symbol=row["symbol"],
        name=row["name"],
        asset_type=AssetType.parse(row["asset_type"]),
        currency=Currency.parse(row["currency"]),
        active=bool(row["active"]),
        isin=row["isin"],
        wkn=row["wkn"],
        country=row["country"],
        exchange=row["exchange"],
        sector=row["sector"],
        industry=row["industry"],
        research_enabled=bool(row["research_enabled"]),
        optimization_enabled=bool(row["optimization_enabled"]),
        deep_intraday_enabled=bool(row["deep_intraday_enabled"]),
    )


def _raise_conflict(exc: sqlite3.IntegrityError) -> None:
    message = str(exc).lower()
    if "assets.symbol" in message:
        raise StorageError("an asset with this symbol already exists") from exc
    if "assets.isin" in message:
        raise StorageError("an asset with this isin already exists") from exc
    if "assets.asset_id" in message:
        raise StorageError("an asset with this asset_id already exists") from exc
    raise StorageError("asset could not be stored") from exc
