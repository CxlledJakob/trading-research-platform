"""WP22 performance, auto labels, and sparklines on synthetic closes."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Timeframe
from app.domain.money import Currency
from app.domain.watchlist import watchlist_closes
from app.domain.watchlist.insights import (
    SPARK_POINTS,
    AutoLabel,
    Period,
    SparkRange,
    spark,
    watchlist_insights,
)

_ASSET = Asset(
    asset_id=AssetId.parse("asset-demo"),
    symbol="DEMO",
    name="Demo-Serie",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)
_START = datetime(2024, 1, 1, 22, tzinfo=timezone.utc)


def _daily(closes: list[Decimal]) -> tuple[tuple[datetime, ...], tuple[Decimal, ...]]:
    times = tuple(_START + timedelta(days=index) for index in range(len(closes)))
    return times, tuple(closes)


def _insights(closes: list[Decimal]):
    times, values = _daily(closes)
    item = watchlist_closes(_ASSET, values, times[-1])
    return watchlist_insights(item, times, values)


def _at(day: datetime) -> Decimal:
    return Decimal(100 + (day - _START).days)


def test_performance_uses_calendar_periods_back_from_the_last_bar() -> None:
    closes = [Decimal(100 + index) for index in range(400)]
    last = _START + timedelta(days=399)

    performance = _insights(closes).performance

    assert last == datetime(2025, 2, 3, 22, tzinfo=timezone.utc)
    assert performance[Period.WEEK] == Decimal(499) / _at(last - timedelta(days=7)) - 1
    assert performance[Period.MONTH] == Decimal(499) / _at(last.replace(month=1)) - 1
    assert performance[Period.QUARTER] == (
        Decimal(499) / _at(last.replace(year=2024, month=11)) - 1
    )
    assert performance[Period.YTD] == (
        Decimal(499) / _at(datetime(2024, 12, 31, 22, tzinfo=timezone.utc)) - 1
    )
    assert performance[Period.YEAR] == Decimal(499) / _at(last.replace(year=2024)) - 1


def test_a_short_series_has_no_period_it_does_not_reach() -> None:
    insights = _insights([Decimal(100 + index) for index in range(20)])

    assert insights.performance[Period.WEEK] is not None
    assert insights.performance[Period.MONTH] is None
    assert insights.performance[Period.YEAR] is None
    assert insights.performance[Period.YTD] is None
    assert insights.distance_sma_200 is None
    year = insights.sparks[SparkRange.YEAR_1]
    assert year.change is None
    assert year.start == _START
    assert len(year.closes) == 20


def test_an_empty_series_has_no_figures() -> None:
    item = watchlist_closes(_ASSET, (), None)

    insights = watchlist_insights(item, (), ())

    assert all(value is None for value in insights.performance.values())
    assert insights.labels == ()
    assert insights.sparks == {}


def test_a_long_sparkline_keeps_its_ends_and_the_point_limit() -> None:
    closes = [Decimal(100 + index) for index in range(800)]

    year = _insights(closes).sparks[SparkRange.YEAR_1]

    assert len(year.closes) == SPARK_POINTS
    assert year.closes[-1] == Decimal(899)
    assert year.closes[0] == Decimal(899 - 365)
    assert year.change == Decimal(899) / Decimal(899 - 365) - 1
    assert year.timeframe is Timeframe.DAILY


def test_five_days_counts_trading_dates_on_four_hour_bars() -> None:
    start = datetime(2024, 3, 4, tzinfo=timezone.utc)
    times = tuple(
        start + timedelta(days=day, hours=4 * slot)
        for day in range(7)
        for slot in range(6)
    )
    closes = tuple(Decimal(100 + index) for index in range(len(times)))

    built = spark(times, closes, SparkRange.DAYS_5, Timeframe.H4)

    assert built is not None
    assert built.timeframe is Timeframe.H4
    assert built.start == start + timedelta(days=1, hours=20)
    assert len(built.closes) == 5 * 6 + 1
    assert built.change == closes[-1] / closes[11] - 1


def test_distance_is_the_fraction_above_sma_200() -> None:
    insights = _insights([Decimal(10)] * 199 + [Decimal(11)])

    assert insights.distance_sma_200 == Decimal(11) / (Decimal(2001) / 200) - 1
    assert AutoLabel.ABOVE_SMA_200 in insights.labels


def test_a_recent_golden_cross_and_its_trend_are_labelled() -> None:
    closes = [Decimal(100)] * 200 + [Decimal(90)] * 40 + [Decimal(130)] * 15

    labels = _insights(closes).labels

    assert labels[:3] == (
        AutoLabel.UPTREND,
        AutoLabel.ABOVE_SMA_200,
        AutoLabel.GOLDEN_CROSS,
    )


def test_a_recent_death_cross_and_its_trend_are_labelled() -> None:
    closes = [Decimal(100)] * 200 + [Decimal(110)] * 40 + [Decimal(70)] * 15

    labels = _insights(closes).labels

    assert labels[:3] == (
        AutoLabel.DOWNTREND,
        AutoLabel.BELOW_SMA_200,
        AutoLabel.DEATH_CROSS,
    )


def test_an_old_cross_is_not_labelled() -> None:
    closes = [Decimal(100)] * 200 + [Decimal(90)] * 40 + [Decimal(130)] * 30

    labels = _insights(closes).labels

    assert AutoLabel.GOLDEN_CROSS not in labels
    assert AutoLabel.UPTREND in labels


@pytest.mark.parametrize(
    ("closes", "label"),
    [
        ([Decimal(100 + index) for index in range(30)], AutoLabel.RSI_OVERBOUGHT),
        ([Decimal(200 - index) for index in range(30)], AutoLabel.RSI_OVERSOLD),
    ],
)
def test_rsi_extremes_are_labelled(closes: list[Decimal], label: AutoLabel) -> None:
    assert _insights(closes).labels == (label,)


def test_unknown_range_is_rejected() -> None:
    with pytest.raises(ValueError, match="sparkline range"):
        SparkRange.parse("2w")
