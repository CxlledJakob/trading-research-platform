"""Tests for UTC time, timeframes, and bars."""

from datetime import datetime, timedelta, timezone

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.market_data.time import to_utc
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity


def _bar(**overrides: object) -> Bar:
    values: dict[str, object] = {
        "asset_id": AssetId.parse("asset-aapl"),
        "timeframe": Timeframe.DAILY,
        "timestamp": datetime(2026, 10, 14, 22, 0, tzinfo=timezone(timedelta(hours=2))),
        "open": Money.of("100", "USD"),
        "high": Money.of("110", "USD"),
        "low": Money.of("90", "USD"),
        "close": Money.of("105", "USD"),
        "volume": Quantity.of("1000"),
        "adjustment": Adjustment.SPLIT,
        "source": "synthetic",
    }
    values.update(overrides)
    return Bar(**values)  # type: ignore[arg-type]


def test_aware_timestamp_is_stored_in_utc() -> None:
    moment = datetime(2026, 10, 14, 22, 0, tzinfo=timezone(timedelta(hours=2)))

    assert to_utc(moment) == datetime(2026, 10, 14, 20, 0, tzinfo=timezone.utc)


def test_naive_timestamp_is_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        to_utc(datetime(2026, 10, 14, 20, 0))


def test_timeframes_are_daily_four_hour_and_five_minute() -> None:
    assert {item.value for item in Timeframe} == {"1day", "4h", "5min"}
    assert Timeframe.parse("5min") is Timeframe.M5
    with pytest.raises(ValueError, match="1day, 4h, or 5min"):
        Timeframe.parse("1h")


def test_bar_normalizes_timestamp_and_keeps_adjustment() -> None:
    bar = _bar(timeframe=Timeframe.parse("4h"), adjustment=Adjustment.parse("raw"))

    assert bar.timestamp == datetime(2026, 10, 14, 20, 0, tzinfo=timezone.utc)
    assert bar.timeframe is Timeframe.H4
    assert bar.adjustment is Adjustment.RAW
    assert bar.source == "synthetic"


def test_bar_rejects_inconsistent_ohlc() -> None:
    with pytest.raises(ValueError, match="high must cover"):
        _bar(high=Money.of("104", "USD"))
    with pytest.raises(ValueError, match="positive"):
        _bar(low=Money.of("0", "USD"))


def test_bar_rejects_mixed_price_currencies() -> None:
    with pytest.raises(ValueError, match="one currency"):
        _bar(close=Money.of("105", "EUR"))


def test_bar_must_match_the_asset_currency() -> None:
    asset_id = AssetId.parse("asset-sie")
    asset = Asset(
        asset_id=asset_id,
        symbol="SIE",
        name="Siemens",
        asset_type=AssetType.STOCK,
        currency=Currency.parse("EUR"),
    )
    eur_bar = _bar(
        asset_id=asset_id,
        open=Money.of("100", "EUR"),
        high=Money.of("110", "EUR"),
        low=Money.of("90", "EUR"),
        close=Money.of("105", "EUR"),
    )
    usd_bar = _bar(asset_id=asset_id)

    eur_bar.matches_asset(asset)
    with pytest.raises(ValueError, match="asset currency"):
        usd_bar.matches_asset(asset)
