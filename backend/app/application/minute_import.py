"""Import a five-minute MetaTrader export for one deep asset.

The series is stored raw under ``csv:mt5:<broker>``. A later file from the
same broker replaces matching timestamps. A different broker is rejected.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from app.application.errors import InvalidRequest, NotFound
from app.domain.assets.asset import Asset
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Timeframe
from app.infrastructure.mt5_csv import parse_mt5_csv
from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.store import Storage
from app.infrastructure.storage.updates import SeriesUpdate

_MAX_CSV_CHARS = 64 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class MinuteImport:
    """One finished five-minute import, counted after the merge."""

    source: str
    bar_count: int
    first: datetime
    last: datetime


class MinuteImports:
    """Write a deep-asset five-minute CSV into the bar store."""

    def __init__(self, storage: Storage) -> None:
        self._storage = storage

    def import_csv(
        self,
        asset_id: str,
        timezone_name: str,
        broker: str,
        csv_text: str,
    ) -> MinuteImport:
        if len(csv_text) > _MAX_CSV_CHARS:
            raise InvalidRequest("csv is larger than 64 MiB")
        asset = self._asset(asset_id)
        if not asset.deep_intraday_enabled:
            raise InvalidRequest("five-minute data is limited to the deep assets")
        try:
            bars = parse_mt5_csv(csv_text, timezone_name, broker, asset)
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(str(exc)) from exc
        try:
            self._storage.upsert_bars(bars)
        except StorageError as exc:
            message = str(exc)
            if "source differs" in message:
                message = "this series already belongs to another source"
            raise InvalidRequest(message) from exc
        stored = self._storage.read_bars(asset.asset_id, Timeframe.M5, Adjustment.RAW)
        self._storage.updates.save(
            SeriesUpdate(
                asset_id=asset.asset_id,
                timeframe=Timeframe.M5,
                adjustment=Adjustment.RAW,
                source=bars[0].source,
                updated_at=datetime.now(timezone.utc),
                bar_count=len(stored),
                status="updated",
                error="",
            )
        )
        return MinuteImport(
            source=bars[0].source,
            bar_count=len(stored),
            first=stored[0].timestamp,
            last=stored[-1].timestamp,
        )

    def _asset(self, asset_id: str) -> Asset:
        try:
            parsed = AssetId.parse(asset_id)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        asset = self._storage.assets.get(parsed)
        if asset is None:
            raise NotFound("asset does not exist")
        return asset
