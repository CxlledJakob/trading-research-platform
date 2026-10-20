"""Objective and hard constraints of an optimization.

The optimizer maximizes an objective subject to constraints. An objective is
a list of metrics, each with an explicit direction and a positive weight, so
the score is transparent and can be stored with the result. How the terms
are combined into one score is defined with the scoring in WP11. A
constraint is a hard bound on one metric. A metric without a value, for
example a profit factor without losing trades, is reported as undefined and
never silently counted as satisfied. The metric values come from the
analytics layer.
"""

from __future__ import annotations

import enum
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from app.domain.decimals import to_decimal


class Metric(enum.StrEnum):
    """Metrics an objective or constraint may name."""

    NET_PROFIT = "net_profit"
    RETURN = "return"
    MAX_DRAWDOWN = "max_drawdown"
    CAGR = "cagr"
    SHARPE = "sharpe"
    SORTINO = "sortino"
    CALMAR = "calmar"
    PROFIT_FACTOR = "profit_factor"
    WIN_RATE = "win_rate"
    EXPECTANCY = "expectancy"
    AVERAGE_WIN = "average_win"
    AVERAGE_LOSS = "average_loss"
    TRADE_COUNT = "trade_count"
    EXPOSURE = "exposure"
    HOLDING_TIME = "holding_time"


class Direction(enum.StrEnum):
    MAXIMIZE = "maximize"
    MINIMIZE = "minimize"


@dataclass(frozen=True, slots=True)
class ObjectiveTerm:
    metric: Metric
    direction: Direction
    weight: Decimal = Decimal(1)

    def __post_init__(self) -> None:
        if not isinstance(self.metric, Metric):
            raise TypeError("metric must be a Metric")
        if not isinstance(self.direction, Direction):
            raise TypeError("direction must be a Direction")
        weight = to_decimal(self.weight)
        if weight <= 0:
            raise ValueError("objective weight must be positive")
        object.__setattr__(self, "weight", weight)


@dataclass(frozen=True, slots=True)
class Objective:
    """Weighted metrics. Each metric appears once."""

    terms: tuple[ObjectiveTerm, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.terms, tuple) or not self.terms:
            raise ValueError("an objective needs at least one term")
        for term in self.terms:
            if not isinstance(term, ObjectiveTerm):
                raise TypeError("terms must be ObjectiveTerm values")
        metrics = [term.metric for term in self.terms]
        if len(set(metrics)) != len(metrics):
            raise ValueError("each metric may appear once in an objective")

    def metrics(self) -> tuple[Metric, ...]:
        return tuple(term.metric for term in self.terms)


class Bound(enum.StrEnum):
    AT_LEAST = ">="
    AT_MOST = "<="


class ConstraintStatus(enum.StrEnum):
    SATISFIED = "satisfied"
    VIOLATED = "violated"
    UNDEFINED = "undefined"


@dataclass(frozen=True, slots=True)
class Constraint:
    """A hard bound, for example max drawdown at most 0.25."""

    metric: Metric
    bound: Bound
    limit: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.metric, Metric):
            raise TypeError("metric must be a Metric")
        if not isinstance(self.bound, Bound):
            raise TypeError("bound must be a Bound")
        object.__setattr__(self, "limit", to_decimal(self.limit))

    def check(self, value: Decimal | None) -> ConstraintStatus:
        if value is None:
            return ConstraintStatus.UNDEFINED
        number = to_decimal(value)
        if self.bound is Bound.AT_LEAST:
            held = number >= self.limit
        else:
            held = number <= self.limit
        return ConstraintStatus.SATISFIED if held else ConstraintStatus.VIOLATED


def check_constraints(
    constraints: tuple[Constraint, ...],
    metrics: Mapping[Metric, Decimal | None],
) -> tuple[ConstraintStatus, ...]:
    """Status of each constraint, in order. A missing metric is undefined."""
    return tuple(
        constraint.check(metrics.get(constraint.metric)) for constraint in constraints
    )


def unique_constraints(constraints: tuple[Constraint, ...]) -> None:
    """A metric may have one lower and one upper bound, not two of the same."""
    keys = [(constraint.metric, constraint.bound) for constraint in constraints]
    if len(set(keys)) != len(keys):
        raise ValueError("a metric may have at most one bound of each kind")
