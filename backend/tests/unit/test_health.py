"""Weekday coverage, freshness, and the checks that do not need a calendar."""

from datetime import datetime, timedelta, timezone

from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.market_data.health import (
    ERROR,
    OK,
    WARNING,
    UpdateFact,
    assess_bars,
    rejected_series,
    weekdays_inclusive,
)
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity

_NOW = datetime(2026, 10, 21, tzinfo=timezone.utc)


def _asset(symbol: str, asset_type: AssetType = AssetType.STOCK) -> Asset:
    return Asset(
        asset_id=AssetId.parse(f"asset-{symbol.lower()}"),
        symbol=symbol,
        name=symbol,
        asset_type=asset_type,
        currency=Currency.parse("USD"),
    )


def _bar(
    asset: Asset,
    day: datetime,
    *,
    timeframe: Timeframe = Timeframe.DAILY,
    adjustment: Adjustment = Adjustment.SPLIT,
    source: str = "yfinance",
) -> Bar:
    return Bar(
        asset_id=asset.asset_id,
        timeframe=timeframe,
        timestamp=day,
        open=Money.of("100", "USD"),
        high=Money.of("110", "USD"),
        low=Money.of("90", "USD"),
        close=Money.of("105", "USD"),
        volume=Quantity.of("1"),
        adjustment=adjustment,
        source=source,
    )


def _check(report, name: str):
    return next(item for item in report.checks if item.name == name)


def test_weekdays_count_monday_through_sunday() -> None:
    monday = datetime(2024, 1, 1).date()

    assert weekdays_inclusive(monday, monday) == 1
    assert weekdays_inclusive(monday, datetime(2024, 1, 5).date()) == 5
    assert weekdays_inclusive(monday, datetime(2024, 1, 7).date()) == 5
    assert weekdays_inclusive(monday, datetime(2024, 1, 8).date()) == 6
    assert (
        weekdays_inclusive(datetime(2024, 1, 6).date(), datetime(2024, 1, 7).date())
        == 0
    )


def test_a_short_weekday_series_warns_and_keeps_a_fresh_bar() -> None:
    asset = _asset("AAPL")
    start = datetime(2026, 10, 19, tzinfo=timezone.utc)
    bars = [_bar(asset, start + timedelta(days=offset)) for offset in range(3)]

    report = assess_bars(
        asset,
        Timeframe.DAILY,
        bars,
        expected_adjustment=Adjustment.SPLIT,
        providers=("yfinance",),
        update=UpdateFact("updated", ""),
        now=_NOW,
    )

    assert report.status == WARNING
    assert _check(report, "coverage").status == WARNING
    assert _check(report, "gaps").status == OK
    assert _check(report, "freshness").status == OK
    assert _check(report, "ohlc").status == OK
    assert _check(report, "adjustment").detail == "split"


def test_missing_weekday_and_stale_bar_are_warnings() -> None:
    asset = _asset("AAPL")
    monday = datetime(2026, 10, 5, tzinfo=timezone.utc)
    bars = [_bar(asset, monday), _bar(asset, monday + timedelta(days=2))]

    report = assess_bars(
        asset,
        Timeframe.DAILY,
        bars,
        expected_adjustment=Adjustment.SPLIT,
        providers=("yfinance",),
        update=UpdateFact("updated", ""),
        now=_NOW,
    )

    assert _check(report, "gaps").detail == "1 weekday has no bar"
    assert _check(report, "freshness").status == WARNING
    assert report.status == WARNING


def test_crypto_uses_calendar_days_and_a_shorter_freshness_window() -> None:
    asset = _asset("BTC", AssetType.CRYPTO)
    first = datetime(2026, 10, 18, tzinfo=timezone.utc)
    bars = [
        _bar(asset, first, adjustment=Adjustment.RAW, source="coingecko"),
        _bar(
            asset,
            first + timedelta(days=2),
            adjustment=Adjustment.RAW,
            source="coingecko",
        ),
    ]

    fresh = assess_bars(
        asset,
        Timeframe.DAILY,
        bars,
        expected_adjustment=Adjustment.RAW,
        providers=("coingecko",),
        update=UpdateFact("updated", ""),
        now=datetime(2026, 10, 20, tzinfo=timezone.utc),
    )
    stale = assess_bars(
        asset,
        Timeframe.DAILY,
        bars,
        expected_adjustment=Adjustment.RAW,
        providers=("coingecko",),
        update=UpdateFact("updated", ""),
        now=datetime(2026, 10, 23, tzinfo=timezone.utc),
    )

    assert _check(fresh, "gaps").detail == "1 calendar day has no bar"
    assert _check(fresh, "freshness").status == OK
    assert _check(stale, "freshness").detail == "last bar is 3 days old"
    assert _check(stale, "freshness").status == WARNING


def test_four_hour_series_has_no_expected_count() -> None:
    asset = _asset("AAPL")
    bars = [
        _bar(
            asset,
            datetime(2026, 10, 20, 14, tzinfo=timezone.utc),
            timeframe=Timeframe.H4,
        )
    ]

    report = assess_bars(
        asset,
        Timeframe.H4,
        bars,
        expected_adjustment=Adjustment.SPLIT,
        providers=("yfinance",),
        update=UpdateFact("updated", ""),
        now=_NOW,
    )

    assert {item.name for item in report.checks}.isdisjoint({"coverage", "gaps"})
    assert report.status == OK


def test_duplicate_and_backwards_timestamps_are_errors() -> None:
    asset = _asset("AAPL")
    moment = datetime(2026, 10, 20, tzinfo=timezone.utc)
    later = _bar(asset, moment)
    earlier = _bar(asset, moment - timedelta(days=1))

    report = assess_bars(
        asset,
        Timeframe.DAILY,
        (later, later, earlier),
        expected_adjustment=Adjustment.SPLIT,
        providers=("yfinance",),
        update=UpdateFact("updated", ""),
        now=_NOW,
    )

    assert _check(report, "duplicates").status == ERROR
    assert _check(report, "chronology").status == ERROR
    assert report.status == ERROR


def test_csv_source_and_a_rejected_bar_stay_distinct() -> None:
    asset = _asset("NDX", AssetType.INDEX)
    bar = _bar(
        asset,
        datetime(2026, 10, 20, 8, tzinfo=timezone.utc),
        timeframe=Timeframe.M5,
        adjustment=Adjustment.RAW,
        source="csv:mt5:icmarkets",
    )

    imported = assess_bars(
        asset,
        Timeframe.M5,
        (bar,),
        expected_adjustment=Adjustment.RAW,
        providers=(),
        update=UpdateFact("updated", ""),
        now=_NOW,
    )
    rejected = rejected_series(asset, Timeframe.DAILY, "high must cover open and close")

    assert _check(imported, "mapping").status == OK
    assert imported.status == OK
    assert rejected.status == ERROR
    assert rejected.bar_count == 0
    assert rejected.checks[0].detail == "high must cover open and close"


def test_unknown_source_is_a_warning() -> None:
    asset = _asset("AAPL")
    bar = _bar(asset, datetime(2026, 10, 20, tzinfo=timezone.utc), source="synthetic")

    report = assess_bars(
        asset,
        Timeframe.DAILY,
        (bar,),
        expected_adjustment=Adjustment.SPLIT,
        providers=("yfinance",),
        update=None,
        now=_NOW,
    )

    assert _check(report, "mapping").status == WARNING
    assert _check(report, "incremental").detail == "no stored update"
