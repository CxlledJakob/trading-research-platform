"""Watchlist 2.0 figures for one close series (WP22).

Performance periods are calendar spans back from the last bar. The
reference is the last close at or before that instant; a series that does
not reach back has no value. YTD starts at the last close before 1 January
(UTC) of the year of the last bar.

The five-day range counts trading days instead: the bars of the last five
distinct UTC dates, measured from the close before them. Every range is
built from daily closes; the caller may draw five days from four-hour bars.

A sparkline starts at the reference close and keeps at most
``SPARK_POINTS`` evenly spaced closes, always the first and the last. A
series that does not reach back is drawn from its first close and has no
range change.

Auto labels describe the last bar: price versus SMA 200, the V1 trend
(SMA 50 versus SMA 200), RSI 14 above 70 or below 30, and an SMA 50/200
cross on one of the last ``CROSS_WINDOW`` bars, where the latest cross wins.
"""

from __future__ import annotations

import calendar
from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from enum import StrEnum

from app.domain.analysis.model import TrendState
from app.domain.market_data.bar import Timeframe
from app.domain.watchlist.snapshot import WatchlistItem

SPARK_POINTS = 120
CROSS_WINDOW = 10
RSI_OVERBOUGHT = Decimal(70)
RSI_OVERSOLD = Decimal(30)
_FAST = 50
_SLOW = 200
_TRADING_DAYS = 5


class Period(StrEnum):
    WEEK = "1w"
    MONTH = "1m"
    QUARTER = "3m"
    YTD = "ytd"
    YEAR = "1y"


class SparkRange(StrEnum):
    DAYS_5 = "5d"
    MONTH_1 = "1m"
    MONTH_3 = "3m"
    MONTH_6 = "6m"
    YEAR_1 = "1y"
    YEAR_3 = "3y"

    @classmethod
    def parse(cls, value: str) -> SparkRange:
        try:
            return cls(value)
        except ValueError as exc:
            raise ValueError(f"unknown sparkline range: {value!r}") from exc


DAILY_RANGES = tuple(SparkRange)

_MONTHS = {
    Period.MONTH: 1,
    Period.QUARTER: 3,
    Period.YEAR: 12,
    SparkRange.MONTH_1: 1,
    SparkRange.MONTH_3: 3,
    SparkRange.MONTH_6: 6,
    SparkRange.YEAR_1: 12,
    SparkRange.YEAR_3: 36,
}


class AutoLabel(StrEnum):
    UPTREND = "uptrend"
    DOWNTREND = "downtrend"
    ABOVE_SMA_200 = "above_sma_200"
    BELOW_SMA_200 = "below_sma_200"
    GOLDEN_CROSS = "golden_cross"
    DEATH_CROSS = "death_cross"
    RSI_OVERBOUGHT = "rsi_overbought"
    RSI_OVERSOLD = "rsi_oversold"


@dataclass(frozen=True, slots=True)
class Spark:
    """Closes of one sparkline range."""

    range: SparkRange
    timeframe: Timeframe
    start: datetime
    end: datetime
    change: Decimal | None
    closes: tuple[Decimal, ...]


@dataclass(frozen=True, slots=True)
class Insights:
    """Performance, SMA-200 distance, auto labels, and daily sparklines."""

    performance: dict[Period, Decimal | None]
    distance_sma_200: Decimal | None
    labels: tuple[AutoLabel, ...]
    sparks: dict[SparkRange, Spark]


def watchlist_insights(
    item: WatchlistItem,
    timestamps: Sequence[datetime],
    closes: Sequence[Decimal],
) -> Insights:
    """Build the daily figures for a row from its close series."""
    _require_series(timestamps, closes)
    if not closes:
        return Insights({period: None for period in Period}, None, (), {})
    performance = {
        period: _performance(timestamps, closes, period) for period in Period
    }
    sparks: dict[SparkRange, Spark] = {}
    for spark_range in DAILY_RANGES:
        built = spark(timestamps, closes, spark_range, Timeframe.DAILY)
        if built is not None:
            sparks[spark_range] = built
    return Insights(
        performance,
        _distance(closes[-1], item.sma_200),
        _labels(item, closes),
        sparks,
    )


def spark(
    timestamps: Sequence[datetime],
    closes: Sequence[Decimal],
    spark_range: SparkRange,
    timeframe: Timeframe,
) -> Spark | None:
    """One sparkline, or None for an empty series."""
    _require_series(timestamps, closes)
    if not closes:
        return None
    if spark_range is SparkRange.DAYS_5:
        reference = _trading_days_reference(timestamps)
    else:
        reference = _reference(timestamps, _back(timestamps[-1], _MONTHS[spark_range]))
    first = 0 if reference is None else reference
    change = None if reference is None else _change(closes[reference], closes[-1])
    picked = _downsample(range(first, len(closes)))
    return Spark(
        range=spark_range,
        timeframe=timeframe,
        start=timestamps[first],
        end=timestamps[-1],
        change=change,
        closes=tuple(closes[index] for index in picked),
    )


def _performance(
    timestamps: Sequence[datetime],
    closes: Sequence[Decimal],
    period: Period,
) -> Decimal | None:
    last = timestamps[-1]
    if period is Period.YTD:
        new_year = datetime(last.year, 1, 1, tzinfo=timezone.utc)
        index = bisect_left(timestamps, new_year) - 1
        reference = index if index >= 0 else None
    elif period is Period.WEEK:
        reference = _reference(timestamps, last - timedelta(days=7))
    else:
        reference = _reference(timestamps, _back(last, _MONTHS[period]))
    if reference is None or reference == len(closes) - 1:
        return None
    return _change(closes[reference], closes[-1])


def _reference(timestamps: Sequence[datetime], target: datetime) -> int | None:
    index = bisect_right(timestamps, target) - 1
    return index if index >= 0 else None


def _trading_days_reference(timestamps: Sequence[datetime]) -> int | None:
    dates: list[date] = []
    for index in range(len(timestamps) - 1, -1, -1):
        day = timestamps[index].date()
        if not dates or dates[-1] != day:
            if len(dates) == _TRADING_DAYS:
                return index
            dates.append(day)
    return None


def _back(moment: datetime, months: int) -> datetime:
    total = moment.year * 12 + moment.month - 1 - months
    year, month = divmod(total, 12)
    day = min(moment.day, calendar.monthrange(year, month + 1)[1])
    return moment.replace(year=year, month=month + 1, day=day)


def _change(reference: Decimal, last: Decimal) -> Decimal | None:
    if reference == 0:
        return None
    return last / reference - 1


def _downsample(indices: range) -> range | list[int]:
    count = len(indices)
    if count <= SPARK_POINTS:
        return indices
    steps = SPARK_POINTS - 1
    return [
        indices[(step * (count - 1) * 2 + steps) // (2 * steps)]
        for step in range(SPARK_POINTS)
    ]


def _distance(price: Decimal, sma_200: Decimal | None) -> Decimal | None:
    if sma_200 is None or sma_200 == 0:
        return None
    return price / sma_200 - 1


def _labels(item: WatchlistItem, closes: Sequence[Decimal]) -> tuple[AutoLabel, ...]:
    labels: list[AutoLabel] = []
    if item.trend is TrendState.UP:
        labels.append(AutoLabel.UPTREND)
    elif item.trend is TrendState.DOWN:
        labels.append(AutoLabel.DOWNTREND)
    if item.versus_sma_200 is not None and item.versus_sma_200 > 0:
        labels.append(AutoLabel.ABOVE_SMA_200)
    elif item.versus_sma_200 is not None and item.versus_sma_200 < 0:
        labels.append(AutoLabel.BELOW_SMA_200)
    cross = _recent_cross(closes)
    if cross is not None:
        labels.append(cross)
    if item.rsi is not None and item.rsi > RSI_OVERBOUGHT:
        labels.append(AutoLabel.RSI_OVERBOUGHT)
    elif item.rsi is not None and item.rsi < RSI_OVERSOLD:
        labels.append(AutoLabel.RSI_OVERSOLD)
    return tuple(labels)


def _recent_cross(closes: Sequence[Decimal]) -> AutoLabel | None:
    count = len(closes)
    first = max(_SLOW, count - CROSS_WINDOW)
    for index in range(count - 1, first - 1, -1):
        now = _gap(closes, index)
        before = _gap(closes, index - 1)
        if now > 0 and before <= 0:
            return AutoLabel.GOLDEN_CROSS
        if now < 0 and before >= 0:
            return AutoLabel.DEATH_CROSS
    return None


def _gap(closes: Sequence[Decimal], index: int) -> Decimal:
    end = index + 1
    fast = sum(closes[end - _FAST : end], Decimal(0)) / Decimal(_FAST)
    slow = sum(closes[end - _SLOW : end], Decimal(0)) / Decimal(_SLOW)
    return fast - slow


def _require_series(timestamps: Sequence[datetime], closes: Sequence[Decimal]) -> None:
    if len(timestamps) != len(closes):
        raise ValueError("every close needs its timestamp")
