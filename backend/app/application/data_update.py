"""Initial and incremental market-data updates.

An empty series is loaded from the selected provider. A series that already
exists is refreshed from its latest timestamp, including that bar, and older
bars stay as stored. A different provider is not written over the series.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from typing import Protocol

from app.domain.assets.asset import Asset
from app.domain.assets.mapping import SymbolMapping
from app.domain.market_data.bar import Adjustment, Bar, Timeframe, series_adjustment
from app.domain.market_data.time import to_utc
from app.infrastructure.providers import select_mapping
from app.infrastructure.storage.store import Storage
from app.infrastructure.storage.updates import SeriesUpdate

UPDATED = "updated"
FAILED = "failed"
SKIPPED = "skipped"
_TIMEFRAMES = (Timeframe.DAILY, Timeframe.H4)
_LOG = logging.getLogger("app.data_update")


class SeriesFetcher(Protocol):
    """The provider registry method the updater calls."""

    def fetch(
        self,
        asset: Asset,
        mapping: SymbolMapping,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> tuple[Bar, ...]:
        """Return normalized bars for one mapping."""


class UpdateError(Exception):
    """Raised when a stored series must not be changed."""


class DataUpdater:
    """Updates every active asset for Daily and 4H."""

    def __init__(
        self,
        storage: Storage,
        registry: SeriesFetcher,
        clock: Callable[[], datetime],
    ) -> None:
        self._storage = storage
        self._registry = registry
        self._clock = clock

    def update_all(self) -> tuple[SeriesUpdate, ...]:
        results: list[SeriesUpdate] = []
        for asset in self._storage.assets.list_assets():
            for timeframe in _TIMEFRAMES:
                results.append(self.update_series(asset, timeframe))
        return tuple(results)

    def update_series(self, asset: Asset, timeframe: Timeframe) -> SeriesUpdate:
        updated_at = datetime.now(timezone.utc)
        try:
            updated_at = _clock(self._clock)
            return self._update_series(asset, timeframe, updated_at)
        except Exception as exc:
            message = _error_text(exc)
            _LOG.warning(
                "update failed asset=%s timeframe=%s error=%s",
                asset.asset_id.value,
                timeframe.value,
                message,
            )
            record = _record(
                asset,
                timeframe,
                series_adjustment(asset.asset_type),
                source="",
                updated_at=updated_at,
                bar_count=0,
                status=FAILED,
                error=message,
            )
            self._storage.updates.save(record)
            return record

    def _update_series(
        self,
        asset: Asset,
        timeframe: Timeframe,
        updated_at: datetime,
    ) -> SeriesUpdate:
        adjustment = series_adjustment(asset.asset_type)
        if not asset.active:
            record = _record(
                asset,
                timeframe,
                adjustment,
                source="",
                updated_at=updated_at,
                bar_count=0,
                status=SKIPPED,
                error="",
            )
            self._storage.updates.save(record)
            return record
        mappings = self._storage.mappings.list_for_asset(asset.asset_id)
        mapping = select_mapping(mappings, timeframe)
        existing = self._storage.read_bars(asset.asset_id, timeframe, adjustment)
        _require_same_provider(existing, mapping.provider)
        start = existing[-1].timestamp if existing else None
        fetched = self._registry.fetch(asset, mapping, start=start, end=updated_at)
        fresh = _tail(existing, fetched)
        _require_fetched_series(fresh, asset, mapping.provider, adjustment)
        if fresh:
            self._storage.upsert_bars(fresh)
        record = _record(
            asset,
            timeframe,
            adjustment,
            source=mapping.provider,
            updated_at=updated_at,
            bar_count=len(fresh),
            status=UPDATED,
            error="",
        )
        self._storage.updates.save(record)
        return record


def _record(
    asset: Asset,
    timeframe: Timeframe,
    adjustment: Adjustment,
    *,
    source: str,
    updated_at: datetime,
    bar_count: int,
    status: str,
    error: str,
) -> SeriesUpdate:
    return SeriesUpdate(
        asset_id=asset.asset_id,
        timeframe=timeframe,
        adjustment=adjustment,
        source=source,
        updated_at=updated_at,
        bar_count=bar_count,
        status=status,
        error=error,
    )


def _clock(clock: Callable[[], datetime]) -> datetime:
    try:
        return to_utc(clock())
    except (TypeError, ValueError) as exc:
        raise UpdateError("update clock must be timezone-aware") from exc


def _require_same_provider(existing: Sequence[Bar], provider: str) -> None:
    if not existing:
        return
    sources = {bar.source for bar in existing}
    if len(sources) != 1:
        raise UpdateError("stored series has more than one source")
    stored = existing[0].source
    if stored != provider:
        raise UpdateError(
            f"stored series uses {stored}; selected provider is {provider}"
        )


def _require_fetched_series(
    bars: Sequence[Bar],
    asset: Asset,
    provider: str,
    adjustment: Adjustment,
) -> None:
    for bar in bars:
        bar.matches_asset(asset)
        if bar.adjustment is not adjustment:
            raise UpdateError("provider returned another adjustment")
        if bar.source != provider:
            raise UpdateError("provider returned another source")


def _tail(existing: Sequence[Bar], fetched: Sequence[Bar]) -> tuple[Bar, ...]:
    if not existing:
        return tuple(fetched)
    cutoff = existing[-1].timestamp
    return tuple(bar for bar in fetched if bar.timestamp >= cutoff)


def _error_text(exc: Exception) -> str:
    return str(exc).replace("\n", " ")[:300]
