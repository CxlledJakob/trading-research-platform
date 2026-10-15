"""V1 indicator set for one bar series."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.domain.analysis.indicators import (
    MACD_FAST,
    MACD_SIGNAL,
    MACD_SLOW,
    RSI_PERIOD,
    close_series,
    macd,
    position_versus,
    rsi,
    sma,
    trend,
)
from app.domain.analysis.model import Feature, IndicatorSeries, TrendPoint
from app.domain.market_data.bar import Bar


@dataclass(frozen=True, slots=True)
class Analysis:
    """SMA 50/100/200, RSI 14, MACD 12/26/9, trend, and SMA-200 side."""

    close: IndicatorSeries
    sma_50: IndicatorSeries
    sma_100: IndicatorSeries
    sma_200: IndicatorSeries
    rsi: IndicatorSeries
    macd: IndicatorSeries
    macd_signal: IndicatorSeries
    macd_histogram: IndicatorSeries
    trend: tuple[TrendPoint, ...]
    versus_sma_200: tuple[Feature, ...]

    def series(self) -> Mapping[str, IndicatorSeries]:
        """Numeric series a condition can compare."""
        return {
            self.close.name: self.close,
            self.sma_50.name: self.sma_50,
            self.sma_100.name: self.sma_100,
            self.sma_200.name: self.sma_200,
            self.rsi.name: self.rsi,
            self.macd.name: self.macd,
            self.macd_signal.name: self.macd_signal,
            self.macd_histogram.name: self.macd_histogram,
        }


def analyze(bars: Sequence[Bar]) -> Analysis:
    """Calculate the V1 analysis set. Later bars do not change earlier values."""
    closes = close_series(bars)
    sma_50 = sma(bars, 50)
    sma_100 = sma(bars, 100)
    sma_200 = sma(bars, 200)
    rsi_series = rsi(bars, RSI_PERIOD)
    macd_line, macd_signal, macd_histogram = macd(
        bars, fast=MACD_FAST, slow=MACD_SLOW, signal=MACD_SIGNAL
    )
    return Analysis(
        close=closes,
        sma_50=sma_50,
        sma_100=sma_100,
        sma_200=sma_200,
        rsi=rsi_series,
        macd=macd_line,
        macd_signal=macd_signal,
        macd_histogram=macd_histogram,
        trend=trend(sma_50, sma_200),
        versus_sma_200=position_versus(bars, sma_200),
    )
