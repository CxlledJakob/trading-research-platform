"""Checks for one fetched bar series.

OHLC consistency is enforced when a bar is built. This module checks the
series around those bars: one asset, one timeframe, one adjustment, one
response source, and strictly increasing UTC timestamps.

A close-to-close jump threshold is not defined. Large price moves are kept.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.domain.market_data.bar import Bar
from app.infrastructure.providers.errors import ProviderError


def validate_series(bars: Sequence[Bar]) -> None:
    """Reject a series that is unordered, duplicated, or internally mixed."""
    if not bars:
        return
    first = bars[0]
    previous = first.timestamp
    for index, bar in enumerate(bars):
        if (
            bar.asset_id != first.asset_id
            or bar.timeframe != first.timeframe
            or bar.adjustment != first.adjustment
            or bar.source != first.source
        ):
            raise ProviderError("bars must belong to one series")
        if bar.open.currency != first.open.currency:
            raise ProviderError("ohlc prices must share one currency")
        if index > 0 and bar.timestamp <= previous:
            raise ProviderError("bar timestamps must be strictly increasing")
        previous = bar.timestamp
