"""Open the local storage root.

The SQLite database is ``platform.sqlite`` in the given directory. OHLCV
files are under ``market/``. Callers pass the directory; this module does
not guess a repository path.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.infrastructure.storage.alerts import SqliteAlertRepository
from app.infrastructure.storage.assets import SqliteAssetRepository
from app.infrastructure.storage.bars import ParquetBarStore, StoredCloses, StoredScan
from app.infrastructure.storage.database import connect, initialize
from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.experiments import SqliteExperimentRepository
from app.infrastructure.storage.manual import SqliteManualRepository
from app.infrastructure.storage.mappings import SqliteSymbolMappingRepository
from app.infrastructure.storage.marks import SqliteMarksRepository
from app.infrastructure.storage.watch_views import SqliteViewRepository
from app.infrastructure.storage.optimizations import SqliteOptimizationRepository
from app.infrastructure.storage.runs import SqliteRunRepository
from app.infrastructure.storage.strategies import SqliteStrategyRepository
from app.infrastructure.storage.taxonomy import apply_starter_taxonomy
from app.infrastructure.storage.universe import apply_research_universe
from app.infrastructure.storage.updates import SqliteSeriesUpdateRepository


class Storage:
    """Asset repository, symbol-mapping repository, and bar store."""

    def __init__(self, root: Path, connection: sqlite3.Connection) -> None:
        self.root = Path(root)
        self.assets = SqliteAssetRepository(connection)
        self.mappings = SqliteSymbolMappingRepository(connection)
        self.updates = SqliteSeriesUpdateRepository(connection)
        self.runs = SqliteRunRepository(connection)
        self.manual = SqliteManualRepository(connection)
        self.alerts = SqliteAlertRepository(connection)
        self.strategies = SqliteStrategyRepository(connection)
        self.optimizations = SqliteOptimizationRepository(connection)
        self.experiments = SqliteExperimentRepository(connection)
        self.marks = SqliteMarksRepository(connection)
        self.views = SqliteViewRepository(connection)
        self.bars = ParquetBarStore(self.root / "market")
        self._connection: sqlite3.Connection | None = connection

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def __enter__(self) -> Storage:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def write_bars(self, bars: Sequence[Bar]) -> None:
        """Store bars after checking that their asset exists and matches.

        Currency mismatches stay a domain error. A missing asset or a mixed
        series is a storage error. Nothing is written when the check fails.
        """
        if not bars:
            raise StorageError("bars must not be empty")
        asset_ids = {bar.asset_id for bar in bars}
        if len(asset_ids) != 1:
            raise StorageError("bars must belong to one series")
        asset = self.assets.get(bars[0].asset_id)
        if asset is None:
            raise StorageError("asset does not exist")
        for bar in bars:
            bar.matches_asset(asset)
        self.bars.write(bars)

    def upsert_bars(self, bars: Sequence[Bar]) -> None:
        """Replace matching timestamps and keep the rest of the series.

        The same asset, currency, and source checks apply as for ``write_bars``.
        """
        if not bars:
            raise StorageError("bars must not be empty")
        asset_ids = {bar.asset_id for bar in bars}
        if len(asset_ids) != 1:
            raise StorageError("bars must belong to one series")
        asset = self.assets.get(bars[0].asset_id)
        if asset is None:
            raise StorageError("asset does not exist")
        for bar in bars:
            bar.matches_asset(asset)
        self.bars.upsert(bars)

    def read_bars(
        self,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> tuple[Bar, ...]:
        return self.bars.read(
            asset_id,
            timeframe,
            adjustment,
            start=start,
            end=end,
        )

    def scan_bars(
        self,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
    ) -> StoredScan | None:
        """Series facts for data health. A missing file is None."""
        return self.bars.scan(asset_id, timeframe, adjustment)

    def series_stamp(
        self,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
    ) -> tuple[int, int] | None:
        """Return the series file mtime and size, or None when it is absent."""
        return self.bars.series_stamp(asset_id, timeframe, adjustment)

    def read_closes(
        self,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
    ) -> StoredCloses:
        """Return closes and the last timestamp without building full bars."""
        return self.bars.read_closes(asset_id, timeframe, adjustment)


def open_storage(root: Path) -> Storage:
    """Create the data directory and open SQLite plus the Parquet root."""
    directory = Path(root)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "market").mkdir(exist_ok=True)
    connection = connect(directory / "platform.sqlite")
    try:
        initialize(connection)
        storage = Storage(directory, connection)
        apply_research_universe(storage.assets)
        apply_starter_taxonomy(storage.assets)
    except Exception:
        connection.close()
        raise
    return storage
