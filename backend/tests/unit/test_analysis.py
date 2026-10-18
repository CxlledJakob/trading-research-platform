"""Exact indicator, trend, and condition tests on synthetic bars."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.domain.analysis import (
    Condition,
    IndicatorSeries,
    Operator,
    TrendState,
    analyze,
    close_series,
    evaluate,
    macd,
    position_versus,
    rsi,
    sma,
    trend,
)
from app.domain.analysis.indicators import last_indicators
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Money
from app.domain.quantity import Quantity

_START = datetime(2024, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[str], *, asset: str = "asset-aapl") -> tuple[Bar, ...]:
    rows: list[Bar] = []
    for index, close in enumerate(closes):
        price = Money.of(close, "USD")
        rows.append(
            Bar(
                asset_id=AssetId.parse(asset),
                timeframe=Timeframe.DAILY,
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


def test_sma_uses_only_completed_windows() -> None:
    series = sma(_bars(["10", "20", "30", "40"]), 2)

    assert series.name == "sma_2"
    assert [point.value for point in series.points] == [
        None,
        Decimal(15),
        Decimal(25),
        Decimal(35),
    ]


def test_sma_50_of_a_flat_series_is_that_price() -> None:
    series = sma(_bars(["2"] * 50), 50)

    assert series.points[48].value is None
    assert series.points[49].value == Decimal(2)


def test_rsi_follows_wilder_smoothing() -> None:
    series = rsi(_bars(["10", "12", "11", "14", "13"]), 2)

    assert [point.value for point in series.points[:2]] == [None, None]
    assert series.points[2].value == Decimal(200) / Decimal(3)
    assert series.points[3].value == Decimal(800) / Decimal(9)
    assert series.points[4].value == Decimal(800) / Decimal(13)


def test_rsi_is_100_on_a_rise_and_50_when_flat() -> None:
    rising = rsi(_bars(["10", "11", "12"]), 2)
    flat = rsi(_bars(["10", "10", "10"]), 2)

    assert rising.points[2].value == Decimal(100)
    assert flat.points[2].value == Decimal(50)


def test_macd_line_signal_and_histogram() -> None:
    line, signal, histogram = macd(
        _bars(["10", "12", "11", "14", "13"]), fast=2, slow=3, signal=2
    )

    assert [point.value for point in line.points] == [
        None,
        None,
        Decimal(0),
        Decimal("0.5"),
        Decimal("0.25"),
    ]
    assert [point.value for point in signal.points] == [
        None,
        None,
        None,
        Decimal("0.25"),
        Decimal("0.25"),
    ]
    assert [point.value for point in histogram.points] == [
        None,
        None,
        None,
        Decimal("0.25"),
        Decimal(0),
    ]
    assert line.name == "macd_2_3"
    assert signal.name == "macd_2_3_signal_2"


def test_constant_prices_have_a_zero_macd_after_warmup() -> None:
    line, signal, histogram = macd(_bars(["10"] * 6), fast=2, slow=3, signal=2)

    assert line.points[-1].value == Decimal(0)
    assert signal.points[-1].value == Decimal(0)
    assert histogram.points[-1].value == Decimal(0)


def test_later_bars_do_not_change_earlier_indicator_values() -> None:
    short = _bars(["10", "20", "30"])
    longer = _bars(["10", "20", "30", "100"])

    assert [point.value for point in sma(short, 2).points] == [
        point.value for point in sma(longer, 2).points[:3]
    ]


def test_trend_compares_the_fast_average_with_the_slow_average() -> None:
    bars = _bars(["4", "10", "10", "10"])
    states = trend(sma(bars, 2), sma(bars, 3))

    assert [point.state for point in states] == [
        None,
        None,
        TrendState.UP,
        TrendState.SIDEWAYS,
    ]


def test_position_versus_sma_marks_above_and_below() -> None:
    bars = _bars(["10", "30", "20"])
    features = position_versus(bars, sma(bars, 2))

    assert [feature.value for feature in features] == [None, Decimal(1), Decimal(-1)]
    assert features[1].name == "versus_sma_2"


def test_condition_emits_a_signal_only_where_it_holds() -> None:
    bars = _bars(["10", "22", "16", "40"])
    named = {"close": close_series(bars), "sma_2": sma(bars, 2)}
    above = evaluate(
        Condition("close above 25", "close", Operator.GT, Decimal(25)),
        named,
    )
    crossed = evaluate(
        Condition("close above average", "close", Operator.GT, "sma_2"),
        named,
    )

    assert [item.timestamp for item in above] == [bars[3].timestamp]
    assert [item.timestamp for item in crossed] == [
        bars[1].timestamp,
        bars[3].timestamp,
    ]


def test_warmup_values_do_not_match_a_condition() -> None:
    bars = _bars(["10", "20"])
    signals = evaluate(
        Condition("average above zero", "sma_2", Operator.GT, Decimal(0)),
        {"sma_2": sma(bars, 2), "close": close_series(bars)},
    )

    assert len(signals) == 1
    assert signals[0].timestamp == bars[1].timestamp


def test_v1_analysis_names_and_warmup() -> None:
    result = analyze(_bars(["5"] * 40))

    assert set(result.series()) == {
        "close",
        "sma_50",
        "sma_100",
        "sma_200",
        "rsi_14",
        "macd_12_26",
        "macd_12_26_signal_9",
        "macd_12_26_histogram_9",
    }
    assert result.sma_50.points[-1].value is None
    assert result.trend[-1].state is None
    assert result.versus_sma_200[-1].value is None


def test_rising_series_is_an_uptrend_once_both_averages_exist() -> None:
    closes = [str(index + 1) for index in range(200)]
    result = analyze(_bars(closes))

    assert result.sma_50.points[49].value == Decimal("25.5")
    assert result.sma_200.points[199].value == Decimal("100.5")
    assert result.trend[198].state is None
    assert result.trend[199].state is TrendState.UP
    assert result.versus_sma_200[199].value == Decimal(1)
    assert result.rsi.points[14].value == Decimal(100)


def test_indicator_prefix_is_stable_on_a_longer_series() -> None:
    closes = [str(index + 10) for index in range(60)]
    short = analyze(_bars(closes[:50]))
    long = analyze(_bars(closes))

    assert [point.value for point in short.rsi.points] == [
        point.value for point in long.rsi.points[:50]
    ]
    assert [point.value for point in short.macd.points] == [
        point.value for point in long.macd.points[:50]
    ]


def test_last_indicators_match_the_full_series() -> None:
    closes = [str((index * 17 % 40) + 20) for index in range(260)]
    bars = _bars(closes)
    result = analyze(bars)
    last = last_indicators([bar.close.amount for bar in bars])

    assert last.sma_50 == result.sma_50.points[-1].value
    assert last.sma_100 == result.sma_100.points[-1].value
    assert last.sma_200 == result.sma_200.points[-1].value
    assert last.rsi == result.rsi.points[-1].value
    assert last.macd == result.macd.points[-1].value
    assert last.macd_histogram == result.macd_histogram.points[-1].value
    assert last.trend is result.trend[-1].state
    assert last.versus_sma_200 == result.versus_sma_200[-1].value


def test_empty_mixed_and_unordered_bars_are_rejected() -> None:
    bars = _bars(["10", "20", "30"])
    with pytest.raises(ValueError, match="must not be empty"):
        sma((), 2)
    with pytest.raises(ValueError, match="one series"):
        sma(bars[:1] + _bars(["10"], asset="asset-msft"), 1)
    with pytest.raises(ValueError, match="strictly increasing"):
        sma((bars[1], bars[0]), 1)


def test_period_and_macd_arguments_are_rejected() -> None:
    bars = _bars(["10", "20"])
    with pytest.raises(ValueError, match="positive integer"):
        sma(bars, 0)
    with pytest.raises(ValueError, match="positive integer"):
        rsi(bars, True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="shorter than the slow"):
        macd(bars, fast=3, slow=2, signal=2)


def test_condition_rejects_a_missing_or_shifted_series() -> None:
    bars = _bars(["10", "20", "30"])
    closes = close_series(bars)
    short = IndicatorSeries(
        "sma_2",
        closes.asset_id,
        closes.timeframe,
        closes.points[:2],
    )
    with pytest.raises(ValueError, match="missing: sma_2"):
        evaluate(
            Condition("missing", "sma_2", Operator.GT, Decimal(1)),
            {"close": closes},
        )
    with pytest.raises(ValueError, match="same bars"):
        evaluate(
            Condition("shifted", "close", Operator.GT, "sma_2"),
            {"close": closes, "sma_2": short},
        )
