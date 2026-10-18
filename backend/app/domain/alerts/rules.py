"""Price and indicator alerts on the latest daily bar.

A rule combines comparisons with AND or OR. Each comparison uses the V1
series: close, SMA 50/100/200, RSI 14, and MACD 12/26/9. A warmup value
does not match. The match is the condition on the last bar, not a strategy
signal and not an order.
"""

from __future__ import annotations

import enum
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from app.domain.analysis.conditions import Condition, Operator, evaluate
from app.domain.analysis.model import IndicatorSeries
from app.domain.ids import AssetId

FIELDS = (
    "close",
    "sma_50",
    "sma_100",
    "sma_200",
    "rsi_14",
    "macd_12_26",
    "macd_12_26_signal_9",
    "macd_12_26_histogram_9",
)
_FIELDS = frozenset(FIELDS)


class Combiner(enum.StrEnum):
    """How every condition of one rule is joined."""

    AND = "and"
    OR = "or"


@dataclass(frozen=True, slots=True)
class AlertRule:
    """One named rule for one asset."""

    rule_id: str
    name: str
    asset_id: AssetId
    combiner: Combiner
    conditions: tuple[Condition, ...]
    enabled: bool

    def __post_init__(self) -> None:
        if not isinstance(self.rule_id, str) or not self.rule_id.strip():
            raise ValueError("alert id must not be blank")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("alert name must not be blank")
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.combiner, Combiner):
            raise TypeError("alert combiner must be a Combiner")
        if not self.conditions:
            raise ValueError("alert needs a condition")
        for condition in self.conditions:
            if not isinstance(condition, Condition):
                raise TypeError("alert conditions must be Condition values")
            _known(condition.left)
            if isinstance(condition.right, str):
                _known(condition.right)
        if not isinstance(self.enabled, bool):
            raise TypeError("alert enabled must be a bool")
        object.__setattr__(self, "rule_id", self.rule_id.strip())
        object.__setattr__(self, "name", self.name.strip())


@dataclass(frozen=True, slots=True)
class AlertEvent:
    """The rule held on one stored daily bar."""

    event_id: str
    rule_id: str
    asset_id: AssetId
    bar_time: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.event_id, str) or not self.event_id.strip():
            raise ValueError("event id must not be blank")
        if not isinstance(self.rule_id, str) or not self.rule_id.strip():
            raise ValueError("alert id must not be blank")
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.bar_time, datetime):
            raise TypeError("bar time must be a datetime")
        object.__setattr__(self, "event_id", self.event_id.strip())
        object.__setattr__(self, "rule_id", self.rule_id.strip())


def triggered_at(
    rule: AlertRule,
    series: Mapping[str, IndicatorSeries],
) -> datetime | None:
    """Return the last bar time when the combined rule holds.

    A condition that is still warming up does not hold. AND needs every
    condition. OR needs one.
    """
    try:
        close = series["close"]
    except KeyError as exc:
        raise ValueError("condition series is missing: close") from exc
    if not close.points:
        raise ValueError("condition series is missing: close")
    last = close.points[-1].timestamp
    flags = [
        any(item.timestamp == last for item in evaluate(condition, series))
        for condition in rule.conditions
    ]
    matched = all(flags) if rule.combiner is Combiner.AND else any(flags)
    if not matched:
        return None
    return last


def _known(name: str) -> None:
    if name not in _FIELDS:
        raise ValueError(f"unknown alert field: {name}")


def parse_operator(value: str) -> Operator:
    """Read one comparison operator."""
    try:
        return Operator(value)
    except ValueError as exc:
        raise ValueError(f"unknown alert operator: {value}") from exc
