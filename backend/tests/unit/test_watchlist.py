"""Daily watchlist snapshot on synthetic bars."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.domain.analysis.model import TrendState
from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.domain.watchlist import Watchlist, watchlist_item

_ASSET = Asset(
    asset_id=AssetId.parse("asset-demo"),
    symbol="DEMO",
    name="Demo-Serie",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
    active=False,
)
_START = datetime(2024, 1, 1, tzinfo=timezone.utc)


def _bars(
    closes: list[str], *, timeframe: Timeframe = Timeframe.DAILY
) -> tuple[Bar, ...]:
    rows: list[Bar] = []
    for index, close in enumerate(closes):
        price = Money.of(close, "EUR")
        rows.append(
            Bar(
                asset_id=_ASSET.asset_id,
                timeframe=timeframe,
                timestamp=_START + timedelta(days=index),
                open=price,
                high=price,
                low=price,
                close=price,
                volume=Quantity.of("1"),
                adjustment=Adjustment.SPLIT,
                source="synthetic",
            )
        )
    return tuple(rows)


def test_short_series_has_price_and_change_without_indicators() -> None:
    item = watchlist_item(_ASSET, _bars(["100", "110"]))

    assert item.price == Money.of("110", "EUR")
    assert item.daily_change == Decimal("0.1")
    assert item.daily_change_amount == Money.of("10", "EUR")
    assert item.macd is None
    assert item.sma_50 is None
    assert item.sma_100 is None
    assert item.sma_200 is None
    assert item.versus_sma_200 is None
    assert item.trend is None
    assert item.rsi is None
    assert item.as_of == _START + timedelta(days=1)


def test_flat_series_is_sideways_on_its_average() -> None:
    item = watchlist_item(_ASSET, _bars(["10"] * 200))

    assert item.price == Money.of("10", "EUR")
    assert item.daily_change == Decimal(0)
    assert item.daily_change_amount == Money.of("0", "EUR")
    assert item.macd == Decimal(0)
    assert item.macd_histogram == Decimal(0)
    assert item.sma_50 == Decimal(10)
    assert item.sma_100 == Decimal(10)
    assert item.sma_200 == Decimal(10)
    assert item.versus_sma_200 == Decimal(0)
    assert item.trend is TrendState.SIDEWAYS
    assert item.rsi == Decimal(50)


def test_last_rise_is_above_sma_200_and_up() -> None:
    item = watchlist_item(_ASSET, _bars(["10"] * 199 + ["11"]))

    assert item.daily_change == Decimal("0.1")
    assert item.daily_change_amount == Money.of("1", "EUR")
    assert item.sma_50 == Decimal(501) / Decimal(50)
    assert item.sma_100 == Decimal(1001) / Decimal(100)
    assert item.sma_200 == Decimal(2001) / Decimal(200)
    assert item.versus_sma_200 == Decimal(1)
    assert item.trend is TrendState.UP
    assert item.rsi is not None


def test_missing_bars_leave_the_row_empty() -> None:
    item = watchlist_item(_ASSET, ())

    assert item.symbol == "DEMO"
    assert item.price is None
    assert item.daily_change is None
    assert item.as_of is None


def test_intraday_bars_are_rejected() -> None:
    with pytest.raises(ValueError, match="daily"):
        watchlist_item(_ASSET, _bars(["10", "11"], timeframe=Timeframe.H4))


def test_watchlist_rejects_a_foreign_row() -> None:
    with pytest.raises(TypeError, match="WatchlistItem"):
        Watchlist(("nope",))  # type: ignore[arg-type]
