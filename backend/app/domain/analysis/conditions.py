"""Comparisons over indicator series.

A match becomes a signal. A signal records that the condition held on that
bar. It is not an order and it is not a fill. Warmup values do not match.
"""

from __future__ import annotations

import enum
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.analysis.model import IndicatorSeries
from app.domain.market_data.time import to_utc


class Operator(enum.StrEnum):
    """Comparison applied to two values from the same bar."""

    GT = ">"
    GTE = ">="
    LT = "<"
    LTE = "<="
    EQ = "="


@dataclass(frozen=True, slots=True)
class Condition:
    """Compare one series with a threshold or with another series."""

    name: str
    left: str
    operator: Operator
    right: Decimal | str

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("condition name must not be blank")
        if not isinstance(self.left, str) or not self.left.strip():
            raise ValueError("condition series must not be blank")
        if not isinstance(self.operator, Operator):
            raise TypeError("condition operator must be an Operator")
        if isinstance(self.right, str):
            if not self.right.strip():
                raise ValueError("condition series must not be blank")
            object.__setattr__(self, "right", self.right.strip())
        elif not isinstance(self.right, Decimal):
            raise TypeError("condition threshold must be a Decimal or a series name")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "left", self.left.strip())


@dataclass(frozen=True, slots=True)
class Signal:
    """A condition held on one bar. A signal is not an order."""

    name: str
    timestamp: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("signal name must not be blank")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "timestamp", to_utc(self.timestamp))


def evaluate(
    condition: Condition,
    series: Mapping[str, IndicatorSeries],
) -> tuple[Signal, ...]:
    """Return one signal for each bar where the condition holds."""
    left = _named(series, condition.left)
    timestamps = [point.timestamp for point in left.points]
    left_values = [point.value for point in left.points]
    if isinstance(condition.right, str):
        right = _named(series, condition.right)
        _align(left, right)
        right_values: list[Decimal | None] = [point.value for point in right.points]
    else:
        right_values = [condition.right] * len(left_values)
    matches: list[Signal] = []
    for timestamp, left_value, right_value in zip(
        timestamps, left_values, right_values, strict=True
    ):
        if left_value is None or right_value is None:
            continue
        if _holds(condition.operator, left_value, right_value):
            matches.append(Signal(condition.name, timestamp))
    return tuple(matches)


def _named(series: Mapping[str, IndicatorSeries], name: str) -> IndicatorSeries:
    try:
        found = series[name]
    except KeyError as exc:
        raise ValueError(f"condition series is missing: {name}") from exc
    if found.name != name:
        raise ValueError(f"condition series is missing: {name}")
    return found


def _align(left: IndicatorSeries, right: IndicatorSeries) -> None:
    if (
        left.asset_id != right.asset_id
        or left.timeframe != right.timeframe
        or len(left.points) != len(right.points)
    ):
        raise ValueError("condition series must cover the same bars")
    for left_point, right_point in zip(left.points, right.points, strict=True):
        if left_point.timestamp != right_point.timestamp:
            raise ValueError("condition series must cover the same bars")


def _holds(operator: Operator, left: Decimal, right: Decimal) -> bool:
    if operator is Operator.GT:
        return left > right
    if operator is Operator.GTE:
        return left >= right
    if operator is Operator.LT:
        return left < right
    if operator is Operator.LTE:
        return left <= right
    return left == right
