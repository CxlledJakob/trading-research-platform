"""Build the data-health report from stored bars and update rows.

A failed update is included only when the bars themselves were rejected.
Missing mappings and provider rejections stay out of this report. The
report does not change what a backtest or an optimization can run.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.domain.assets.asset import Asset
from app.domain.market_data.bar import Adjustment, Timeframe, series_adjustment
from app.domain.market_data.health import (
    SeriesHealth,
    UpdateFact,
    assess_facts,
    rejected_series,
)
from app.domain.market_data.time import to_utc
from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.store import Storage

_TIMEFRAMES = (Timeframe.DAILY, Timeframe.H4, Timeframe.M5)
_STATUS_ORDER = {"error": 0, "warning": 1, "ok": 2}
_FRAME_ORDER = {Timeframe.DAILY: 0, Timeframe.H4: 1, Timeframe.M5: 2}
_BAR_REJECTIONS = (
    "high must cover",
    "low must cover",
    "high must be greater",
    "ohlc prices must",
    "prices must be positive",
)


class DataHealth:
    """Read every stored series and assess it."""

    def __init__(self, storage: Storage) -> None:
        self._storage = storage

    def report(self, now: datetime | None = None) -> tuple[SeriesHealth, ...]:
        moment = to_utc(now or datetime.now(timezone.utc))
        rows: list[SeriesHealth] = []
        for asset in self._storage.assets.list_assets():
            providers = tuple(
                item.provider
                for item in self._storage.mappings.list_for_asset(asset.asset_id)
            )
            for timeframe in _TIMEFRAMES:
                row = self._one(asset, timeframe, providers, moment)
                if row is not None:
                    rows.append(row)
        return tuple(sorted(rows, key=_order))

    def _one(
        self,
        asset: Asset,
        timeframe: Timeframe,
        providers: tuple[str, ...],
        now: datetime,
    ) -> SeriesHealth | None:
        adjustment = _adjustment(asset, timeframe)
        update = self._storage.updates.get(asset.asset_id, timeframe, adjustment)
        fact = None if update is None else UpdateFact(update.status, update.error)
        try:
            scan = self._storage.scan_bars(asset.asset_id, timeframe, adjustment)
        except StorageError as exc:
            return rejected_series(asset, timeframe, str(exc))
        if scan is not None and scan.bar_count > 0:
            return assess_facts(
                asset,
                timeframe,
                bar_count=scan.bar_count,
                first=scan.first,
                last=scan.last,
                duplicate=scan.duplicate,
                backward=scan.backward,
                ohlc_ok=scan.ohlc_ok,
                utc_ok=scan.utc,
                found_adjustment=_found_adjustment(scan.adjustment),
                source=scan.source,
                expected_adjustment=adjustment,
                providers=providers,
                update=fact,
                now=now,
            )
        if fact is not None and fact.status == "failed" and _bar_rejection(fact.error):
            return rejected_series(asset, timeframe, fact.error)
        if fact is not None and fact.status == "updated":
            return assess_facts(
                asset,
                timeframe,
                bar_count=0,
                first=None,
                last=None,
                duplicate=False,
                backward=False,
                ohlc_ok=True,
                utc_ok=True,
                found_adjustment=None,
                source=None,
                expected_adjustment=adjustment,
                providers=providers,
                update=fact,
                now=now,
            )
        return None


def _adjustment(asset: Asset, timeframe: Timeframe) -> Adjustment:
    """Same key the bar store uses: raw for five minutes, else the asset rule."""
    if timeframe is Timeframe.M5:
        return Adjustment.RAW
    return series_adjustment(asset.asset_type)


def _found_adjustment(value: str | None) -> Adjustment | None:
    if value is None:
        return None
    try:
        return Adjustment.parse(value)
    except ValueError:
        return None


def _bar_rejection(error: str) -> bool:
    text = error.lower()
    return any(phrase in text for phrase in _BAR_REJECTIONS)


def _order(row: SeriesHealth) -> tuple[object, ...]:
    return (_STATUS_ORDER[row.status], row.symbol, _FRAME_ORDER[row.timeframe])
