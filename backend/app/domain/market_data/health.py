"""Data-health checks for one stored series.

Daily gaps use weekdays for stocks, ETFs, and indexes, and calendar days
for crypto. A difference is a warning: holidays look like missing bars.
Four-hour and five-minute series have no expected count. Age alone is a
warning, never an error. The caller decides which series are in the report.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.market_data.time import to_utc

OK = "ok"
WARNING = "warning"
ERROR = "error"
_RANK = {OK: 0, WARNING: 1, ERROR: 2}
_TEN_YEARS = 3652
_STOCK_STALE_DAYS = 5
_CRYPTO_STALE_DAYS = 2


@dataclass(frozen=True, slots=True)
class HealthCheck:
    """One named check and its status."""

    name: str
    status: str
    detail: str


@dataclass(frozen=True, slots=True)
class UpdateFact:
    """The stored update row, without the storage type."""

    status: str
    error: str


@dataclass(frozen=True, slots=True)
class SeriesHealth:
    """Health of one asset and one timeframe."""

    asset_id: AssetId
    symbol: str
    timeframe: Timeframe
    status: str
    first: datetime | None
    last: datetime | None
    bar_count: int
    checks: tuple[HealthCheck, ...]


def rejected_series(asset: Asset, timeframe: Timeframe, error: str) -> SeriesHealth:
    """A series the updater refused to store, such as a broken OHLC bar."""
    check = HealthCheck("ohlc", ERROR, error.strip() or "bar was rejected")
    return _row(asset, timeframe, None, None, 0, (check,))


def assess_bars(
    asset: Asset,
    timeframe: Timeframe,
    bars: Sequence[Bar],
    *,
    expected_adjustment: Adjustment,
    providers: Sequence[str],
    update: UpdateFact | None,
    now: datetime,
) -> SeriesHealth:
    """Check one series that was stored, including an empty updated series."""
    if not bars:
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
            expected_adjustment=expected_adjustment,
            providers=providers,
            update=update,
            now=now,
        )
    stamps = [bar.timestamp for bar in bars]
    adjustments = {bar.adjustment for bar in bars}
    sources = {bar.source for bar in bars}
    return assess_facts(
        asset,
        timeframe,
        bar_count=len(bars),
        first=min(stamps),
        last=max(stamps),
        duplicate=_has_duplicate(bars),
        backward=_goes_backward(bars),
        ohlc_ok=True,
        utc_ok=all(bar.timestamp.utcoffset() == timedelta(0) for bar in bars),
        found_adjustment=next(iter(adjustments)) if len(adjustments) == 1 else None,
        source=next(iter(sources)) if len(sources) == 1 else None,
        expected_adjustment=expected_adjustment,
        providers=providers,
        update=update,
        now=now,
    )


def assess_facts(
    asset: Asset,
    timeframe: Timeframe,
    *,
    bar_count: int,
    first: datetime | None,
    last: datetime | None,
    duplicate: bool,
    backward: bool,
    ohlc_ok: bool,
    utc_ok: bool,
    found_adjustment: Adjustment | None,
    source: str | None,
    expected_adjustment: Adjustment,
    providers: Sequence[str],
    update: UpdateFact | None,
    now: datetime,
) -> SeriesHealth:
    """Check a series from stored facts, without rebuilding each bar."""
    moment = to_utc(now)
    if bar_count == 0:
        checks = (
            HealthCheck("bar_count", WARNING, "series is empty"),
            _incremental(update),
        )
        return _row(asset, timeframe, None, None, 0, checks)
    checks = [
        HealthCheck("bar_count", OK, f"{bar_count} bars"),
        _ohlc(ohlc_ok),
        _chronology(backward),
        _duplicates(duplicate),
        _timezone(utc_ok),
        _adjustment(found_adjustment, expected_adjustment),
        HealthCheck("timeframe", OK, "native"),
        _freshness(asset, last, moment),
        _mapping(source, timeframe, providers),
        _incremental(update),
    ]
    if timeframe is Timeframe.DAILY and first is not None and last is not None:
        checks.extend(_daily_span(asset, first.date(), last.date(), bar_count))
    return _row(asset, timeframe, first, last, bar_count, tuple(checks))


def weekdays_inclusive(start: date, end: date) -> int:
    """Count Monday-to-Friday dates from ``start`` through ``end``."""
    if end < start:
        return 0
    days = (end - start).days + 1
    full, extra = divmod(days, 7)
    count = full * 5
    origin = start + timedelta(days=full * 7)
    for offset in range(extra):
        if (origin + timedelta(days=offset)).weekday() < 5:
            count += 1
    return count


def _daily_span(
    asset: Asset, first: date, last: date, actual: int
) -> tuple[HealthCheck, ...]:
    span = (last - first).days
    if span < _TEN_YEARS:
        coverage = HealthCheck("coverage", WARNING, f"series covers {span} days")
    else:
        coverage = HealthCheck("coverage", OK, f"series covers {span} days")
    return coverage, _gaps(asset, first, last, actual)


def _gaps(asset: Asset, first: date, last: date, actual: int) -> HealthCheck:
    if asset.asset_type is AssetType.CRYPTO:
        expected = (last - first).days + 1
        if actual < expected:
            return HealthCheck(
                "gaps", WARNING, _missing(expected - actual, "calendar day")
            )
        if actual > expected:
            return HealthCheck(
                "gaps", WARNING, _extra(actual - expected, "calendar days")
            )
        return HealthCheck("gaps", OK, "one bar on each calendar day")
    expected = weekdays_inclusive(first, last)
    if actual < expected:
        return HealthCheck("gaps", WARNING, _missing(expected - actual, "weekday"))
    if actual > expected:
        return HealthCheck("gaps", WARNING, _extra(actual - expected, "weekdays"))
    return HealthCheck("gaps", OK, "one bar on each weekday")


def _missing(count: int, noun: str) -> str:
    if count == 1:
        return f"1 {noun} has no bar"
    plural = "calendar days" if noun == "calendar day" else "weekdays"
    return f"{count} {plural} have no bar"


def _extra(count: int, noun: str) -> str:
    if count == 1:
        return f"1 bar more than the {noun}"
    return f"{count} bars more than the {noun}"


def _has_duplicate(bars: Sequence[Bar]) -> bool:
    seen: set[datetime] = set()
    for bar in bars:
        if bar.timestamp in seen:
            return True
        seen.add(bar.timestamp)
    return False


def _goes_backward(bars: Sequence[Bar]) -> bool:
    previous: datetime | None = None
    for bar in bars:
        if previous is not None and bar.timestamp < previous:
            return True
        previous = bar.timestamp
    return False


def _ohlc(ok: bool) -> HealthCheck:
    if ok:
        return HealthCheck("ohlc", OK, "stored bars satisfy ohlc")
    return HealthCheck("ohlc", ERROR, "stored bars break ohlc")


def _chronology(backward: bool) -> HealthCheck:
    if backward:
        return HealthCheck("chronology", ERROR, "timestamps go backwards")
    return HealthCheck("chronology", OK, "timestamps increase")


def _duplicates(duplicate: bool) -> HealthCheck:
    if duplicate:
        return HealthCheck("duplicates", ERROR, "duplicate timestamp")
    return HealthCheck("duplicates", OK, "timestamps are unique")


def _timezone(utc_ok: bool) -> HealthCheck:
    if utc_ok:
        return HealthCheck("timezone", OK, "timestamps are UTC")
    return HealthCheck("timezone", ERROR, "timestamp is not UTC")


def _adjustment(found: Adjustment | None, expected: Adjustment) -> HealthCheck:
    if found is expected:
        return HealthCheck("adjustment", OK, expected.value)
    label = "mixed" if found is None else found.value
    return HealthCheck(
        "adjustment",
        ERROR,
        f"adjustment is {label}, expected {expected.value}",
    )


def _freshness(asset: Asset, last: datetime | None, now: datetime) -> HealthCheck:
    if last is None:
        return HealthCheck("freshness", ERROR, "timestamp is missing")
    age = (now.date() - last.date()).days
    if asset.asset_type is AssetType.CRYPTO:
        limit = _CRYPTO_STALE_DAYS
    else:
        limit = _STOCK_STALE_DAYS
    detail = f"last bar is {age} days old"
    if age > limit:
        return HealthCheck("freshness", WARNING, detail)
    return HealthCheck("freshness", OK, detail)


def _mapping(
    source: str | None, timeframe: Timeframe, providers: Sequence[str]
) -> HealthCheck:
    if source is None:
        return HealthCheck("mapping", WARNING, "series has more than one source")
    if timeframe is Timeframe.M5 and source.startswith("csv:mt5:"):
        return HealthCheck("mapping", OK, source)
    if source in providers:
        return HealthCheck("mapping", OK, source)
    return HealthCheck("mapping", WARNING, f"source {source} has no symbol mapping")


def _incremental(update: UpdateFact | None) -> HealthCheck:
    if update is None:
        return HealthCheck("incremental", WARNING, "no stored update")
    if update.status == "updated":
        return HealthCheck("incremental", OK, "update can continue")
    if update.status == "skipped":
        return HealthCheck("incremental", WARNING, "update was skipped")
    if update.status == "failed":
        detail = update.error.strip() or "update failed"
        return HealthCheck("incremental", WARNING, f"last update failed: {detail}")
    return HealthCheck("incremental", ERROR, "update status is invalid")


def _row(
    asset: Asset,
    timeframe: Timeframe,
    first: datetime | None,
    last: datetime | None,
    bar_count: int,
    checks: tuple[HealthCheck, ...],
) -> SeriesHealth:
    status = OK
    for check in checks:
        if _RANK[check.status] > _RANK[status]:
            status = check.status
    return SeriesHealth(
        asset_id=asset.asset_id,
        symbol=asset.symbol,
        timeframe=timeframe,
        status=status,
        first=first,
        last=last,
        bar_count=bar_count,
        checks=checks,
    )
