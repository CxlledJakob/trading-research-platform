"""SMA, Wilder RSI, and MACD on one bar series.

Each value at a bar uses only that bar and older bars. The first values stay
empty until the period is complete. RSI uses Wilder's smoothing with period
14. MACD uses the 12 and 26 close EMAs and a 9-period EMA of the MACD line.
An EMA starts at the simple average of its first period.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from app.domain.analysis.model import (
    Feature,
    IndicatorPoint,
    IndicatorSeries,
    TrendPoint,
    TrendState,
    require_bars,
)
from app.domain.market_data.bar import Bar

SMA_PERIODS = (50, 100, 200)
RSI_PERIOD = 14
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9


def close_series(bars: Sequence[Bar]) -> IndicatorSeries:
    """Close prices of one series, named ``close``."""
    checked = require_bars(bars)
    return _series(
        "close",
        checked,
        [bar.close.amount for bar in checked],
    )


def sma(bars: Sequence[Bar], period: int) -> IndicatorSeries:
    """Simple moving average of close over ``period`` bars."""
    checked = require_bars(bars)
    length = _period(period)
    closes = [bar.close.amount for bar in checked]
    values: list[Decimal | None] = [None] * len(closes)
    if len(closes) >= length:
        window = sum(closes[:length], Decimal(0))
        values[length - 1] = window / Decimal(length)
        for index in range(length, len(closes)):
            window += closes[index] - closes[index - length]
            values[index] = window / Decimal(length)
    return _series(f"sma_{length}", checked, values)


def rsi(bars: Sequence[Bar], period: int = RSI_PERIOD) -> IndicatorSeries:
    """Wilder RSI of close. Flat changes are 50, and no losses are 100."""
    checked = require_bars(bars)
    length = _period(period)
    closes = [bar.close.amount for bar in checked]
    values: list[Decimal | None] = [None] * len(closes)
    if len(closes) > length:
        gains, losses = _changes(closes, 1, length + 1)
        avg_gain = sum(gains, Decimal(0)) / Decimal(length)
        avg_loss = sum(losses, Decimal(0)) / Decimal(length)
        values[length] = _rsi_value(avg_gain, avg_loss)
        for index in range(length + 1, len(closes)):
            gain, loss = _change(closes[index] - closes[index - 1])
            avg_gain = (avg_gain * Decimal(length - 1) + gain) / Decimal(length)
            avg_loss = (avg_loss * Decimal(length - 1) + loss) / Decimal(length)
            values[index] = _rsi_value(avg_gain, avg_loss)
    return _series(f"rsi_{length}", checked, values)


def macd(
    bars: Sequence[Bar],
    *,
    fast: int = MACD_FAST,
    slow: int = MACD_SLOW,
    signal: int = MACD_SIGNAL,
) -> tuple[IndicatorSeries, IndicatorSeries, IndicatorSeries]:
    """MACD line, signal line, and histogram."""
    checked = require_bars(bars)
    fast_period = _period(fast)
    slow_period = _period(slow)
    signal_period = _period(signal)
    if fast_period >= slow_period:
        raise ValueError("macd fast period must be shorter than the slow period")
    closes = [bar.close.amount for bar in checked]
    fast_ema = _ema(closes, fast_period)
    slow_ema = _ema(closes, slow_period)
    line = [
        None if fast_value is None or slow_value is None else fast_value - slow_value
        for fast_value, slow_value in zip(fast_ema, slow_ema, strict=True)
    ]
    valid = [value for value in line if value is not None]
    signal_values = _ema(valid, signal_period)
    aligned: list[Decimal | None] = [None] * (len(line) - len(valid))
    aligned.extend(signal_values)
    histogram = [
        None
        if macd_value is None or signal_value is None
        else macd_value - signal_value
        for macd_value, signal_value in zip(line, aligned, strict=True)
    ]
    prefix = f"macd_{fast_period}_{slow_period}"
    return (
        _series(prefix, checked, line),
        _series(f"{prefix}_signal_{signal_period}", checked, aligned),
        _series(f"{prefix}_histogram_{signal_period}", checked, histogram),
    )


def trend(fast: IndicatorSeries, slow: IndicatorSeries) -> tuple[TrendPoint, ...]:
    """Up when the fast average is above the slow average.

    V1 compares SMA 50 with SMA 200. Equal averages are sideways. Price
    versus SMA 200 is a separate feature.
    """
    _same_bars(fast, slow)
    points: list[TrendPoint] = []
    for fast_point, slow_point in zip(fast.points, slow.points, strict=True):
        state: TrendState | None
        if fast_point.value is None or slow_point.value is None:
            state = None
        elif fast_point.value > slow_point.value:
            state = TrendState.UP
        elif fast_point.value < slow_point.value:
            state = TrendState.DOWN
        else:
            state = TrendState.SIDEWAYS
        points.append(TrendPoint(fast_point.timestamp, state))
    return tuple(points)


def position_versus(
    bars: Sequence[Bar], average: IndicatorSeries
) -> tuple[Feature, ...]:
    """1 when close is above the average, -1 when below, 0 when equal."""
    checked = require_bars(bars)
    _same_identity(checked, average)
    if len(checked) != len(average.points):
        raise ValueError("feature series must cover the same bars")
    features: list[Feature] = []
    for bar, point in zip(checked, average.points, strict=True):
        if point.timestamp != bar.timestamp:
            raise ValueError("feature series must cover the same bars")
        value: Decimal | None
        if point.value is None:
            value = None
        elif bar.close.amount > point.value:
            value = Decimal(1)
        elif bar.close.amount < point.value:
            value = Decimal(-1)
        else:
            value = Decimal(0)
        features.append(Feature(f"versus_{average.name}", bar.timestamp, value))
    return tuple(features)


def _series(
    name: str,
    bars: Sequence[Bar],
    values: Sequence[Decimal | None],
) -> IndicatorSeries:
    first = bars[0]
    points = tuple(
        IndicatorPoint(bar.timestamp, value)
        for bar, value in zip(bars, values, strict=True)
    )
    return IndicatorSeries(name, first.asset_id, first.timeframe, points)


def _period(period: int) -> int:
    if isinstance(period, bool) or not isinstance(period, int) or period < 1:
        raise ValueError("period must be a positive integer")
    return period


def _ema(values: Sequence[Decimal], period: int) -> list[Decimal | None]:
    result: list[Decimal | None] = [None] * len(values)
    if len(values) < period:
        return result
    previous = sum(values[:period], Decimal(0)) / Decimal(period)
    result[period - 1] = previous
    weight = Decimal(2) / Decimal(period + 1)
    for index in range(period, len(values)):
        previous = (values[index] - previous) * weight + previous
        result[index] = previous
    return result


def _changes(
    closes: Sequence[Decimal], start: int, stop: int
) -> tuple[list[Decimal], list[Decimal]]:
    gains: list[Decimal] = []
    losses: list[Decimal] = []
    for index in range(start, stop):
        gain, loss = _change(closes[index] - closes[index - 1])
        gains.append(gain)
        losses.append(loss)
    return gains, losses


def _change(delta: Decimal) -> tuple[Decimal, Decimal]:
    if delta > 0:
        return delta, Decimal(0)
    if delta < 0:
        return Decimal(0), -delta
    return Decimal(0), Decimal(0)


def _rsi_value(avg_gain: Decimal, avg_loss: Decimal) -> Decimal:
    if avg_loss == 0:
        if avg_gain == 0:
            return Decimal(50)
        return Decimal(100)
    relative = avg_gain / avg_loss
    return Decimal(100) - (Decimal(100) / (Decimal(1) + relative))


def _same_bars(fast: IndicatorSeries, slow: IndicatorSeries) -> None:
    if (
        fast.asset_id != slow.asset_id
        or fast.timeframe != slow.timeframe
        or len(fast.points) != len(slow.points)
    ):
        raise ValueError("trend series must cover the same bars")
    for fast_point, slow_point in zip(fast.points, slow.points, strict=True):
        if fast_point.timestamp != slow_point.timestamp:
            raise ValueError("trend series must cover the same bars")


def _same_identity(bars: Sequence[Bar], average: IndicatorSeries) -> None:
    first = bars[0]
    if first.asset_id != average.asset_id or first.timeframe != average.timeframe:
        raise ValueError("feature series must cover the same bars")
