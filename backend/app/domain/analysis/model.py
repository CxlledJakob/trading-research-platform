"""Analysis values aligned to one bar series.

A missing value means the indicator is still warming up. It is never filled
from a later bar.
"""

from __future__ import annotations

import enum
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.ids import AssetId
from app.domain.market_data.bar import Bar, Timeframe
from app.domain.market_data.time import to_utc


class TrendState(enum.StrEnum):
    """Direction of the slow average relative to the fast average."""

    UP = "up"
    DOWN = "down"
    SIDEWAYS = "sideways"


@dataclass(frozen=True, slots=True)
class IndicatorPoint:
    """One indicator value at one bar."""

    timestamp: datetime
    value: Decimal | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "timestamp", to_utc(self.timestamp))
        if self.value is not None and not isinstance(self.value, Decimal):
            raise TypeError("indicator value must be a Decimal")


@dataclass(frozen=True, slots=True)
class IndicatorSeries:
    """Indicator values for one asset and one timeframe."""

    name: str
    asset_id: AssetId
    timeframe: Timeframe
    points: tuple[IndicatorPoint, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("indicator name must not be blank")
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.timeframe, Timeframe):
            raise TypeError("timeframe must be a Timeframe")
        previous: datetime | None = None
        for point in self.points:
            if not isinstance(point, IndicatorPoint):
                raise TypeError("indicator points must be IndicatorPoint values")
            if previous is not None and point.timestamp <= previous:
                raise ValueError("indicator timestamps must be strictly increasing")
            previous = point.timestamp
        object.__setattr__(self, "name", self.name.strip())


@dataclass(frozen=True, slots=True)
class Feature:
    """Named derived observation at one bar. It is not an order."""

    name: str
    timestamp: datetime
    value: Decimal | None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("feature name must not be blank")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "timestamp", to_utc(self.timestamp))
        if self.value is not None and not isinstance(self.value, Decimal):
            raise TypeError("feature value must be a Decimal")


@dataclass(frozen=True, slots=True)
class TrendPoint:
    """Trend state at one bar. None means an average is still warming up."""

    timestamp: datetime
    state: TrendState | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "timestamp", to_utc(self.timestamp))
        if self.state is not None and not isinstance(self.state, TrendState):
            raise TypeError("trend state must be a TrendState")


def require_bars(bars: Sequence[Bar]) -> tuple[Bar, ...]:
    """Return one ordered bar series, or reject a mixed or empty input."""
    if not bars:
        raise ValueError("bars must not be empty")
    first = bars[0]
    previous = first.timestamp
    for index, bar in enumerate(bars):
        if not isinstance(bar, Bar):
            raise TypeError("bars must be Bar values")
        if (
            bar.asset_id != first.asset_id
            or bar.timeframe != first.timeframe
            or bar.adjustment != first.adjustment
            or bar.close.currency != first.close.currency
        ):
            raise ValueError("bars must belong to one series")
        if index > 0 and bar.timestamp <= previous:
            raise ValueError("bar timestamps must be strictly increasing")
        previous = bar.timestamp
    return tuple(bars)
