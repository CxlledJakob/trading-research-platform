"""One research experiment on one asset.

The experiment pins everything a result depends on: strategy version,
parameter space, data context, costs, sizing, execution policy, split
policy, optimizer, objective, constraints, and benchmark. The data context
names one source, so the provider cannot change during the run. The window
is either the fixed 60/20/20 split or the whole period. The fractions are
not configurable. Results stay on the stored experiment, not on this type.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.backtesting.engine import EXECUTION_POLICY
from app.domain.decimals import to_decimal
from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId, ExperimentId
from app.domain.market_data.bar import Adjustment, Timeframe
from app.domain.market_data.time import to_utc
from app.domain.money import Currency
from app.domain.portfolio.sizer import Sizer
from app.domain.research.benchmark import Benchmark, BenchmarkKind
from app.domain.research.objective import Constraint, Objective, unique_constraints
from app.domain.research.parameters import ParameterSpace
from app.domain.research.strategy_version import StrategyRef

SPLIT_POLICY = "chronological_60_20_20"
FULL_POLICY = "full_period"
TRAIN_FRACTION = Decimal("0.6")
VALIDATION_FRACTION = Decimal("0.2")
TEST_FRACTION = Decimal("0.2")
TOP_CANDIDATES = 5


class Algorithm(enum.StrEnum):
    GRID = "grid"
    TPE = "tpe"


@dataclass(frozen=True, slots=True)
class OptimizerConfig:
    """Search algorithm, seed, and candidate budget.

    Grid search may run the whole grid. TPE always needs a budget.
    """

    algorithm: Algorithm
    seed: int = 0
    max_candidates: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.algorithm, Algorithm):
            raise TypeError("algorithm must be an Algorithm")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise TypeError("seed must be an int")
        if self.seed < 0:
            raise ValueError("seed must not be negative")
        budget = self.max_candidates
        if budget is not None:
            if isinstance(budget, bool) or not isinstance(budget, int):
                raise TypeError("max_candidates must be an int")
            if budget < 1:
                raise ValueError("max_candidates must be positive")
        elif self.algorithm is Algorithm.TPE:
            raise ValueError("tpe needs a candidate budget")


@dataclass(frozen=True, slots=True)
class DataContext:
    """The one series an experiment reads, with its period."""

    asset_id: AssetId
    currency: Currency
    source: str
    adjustment: Adjustment
    start: datetime
    end: datetime
    timeframe: Timeframe = Timeframe.DAILY
    intrabar: Timeframe | None = Timeframe.H4

    def __post_init__(self) -> None:
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.currency, Currency):
            raise TypeError("currency must be a Currency")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("data source must not be blank")
        if not isinstance(self.adjustment, Adjustment):
            raise TypeError("adjustment must be an Adjustment")
        if self.timeframe is not Timeframe.DAILY:
            raise ValueError("V2 backtests signal on the daily timeframe")
        if self.intrabar not in (None, Timeframe.H4):
            raise ValueError("intrabar resolution is 4h or none")
        start, end = to_utc(self.start), to_utc(self.end)
        if start >= end:
            raise ValueError("data period must end after it starts")
        object.__setattr__(self, "source", self.source.strip())
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)


@dataclass(frozen=True, slots=True)
class Experiment:
    experiment_id: ExperimentId
    name: str
    strategy: StrategyRef
    space: ParameterSpace
    data: DataContext
    costs: CostProfile
    sizing: Sizer
    created_at: datetime
    benchmark: Benchmark = Benchmark()
    optimizer: OptimizerConfig | None = None
    objective: Objective | None = None
    constraints: tuple[Constraint, ...] = ()
    execution_policy: str = EXECUTION_POLICY
    split_policy: str = SPLIT_POLICY
    notes: str = ""
    tags: tuple[str, ...] = ()
    risk_free_rate: Decimal = Decimal(0)

    def __post_init__(self) -> None:
        if not isinstance(self.experiment_id, ExperimentId):
            raise TypeError("experiment_id must be an ExperimentId")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("experiment name must not be blank")
        for label, value, kind in (
            ("strategy", self.strategy, StrategyRef),
            ("space", self.space, ParameterSpace),
            ("data", self.data, DataContext),
            ("costs", self.costs, CostProfile),
            ("sizing", self.sizing, Sizer),
            ("benchmark", self.benchmark, Benchmark),
        ):
            if not isinstance(value, kind):
                raise TypeError(f"{label} must be a {kind.__name__}")
        if self.costs.fixed.currency != self.data.currency:
            raise ValueError("cost currency differs from the asset")
        amount = self.sizing.amount
        if amount is not None and amount.currency != self.data.currency:
            raise ValueError("sizing currency differs from the asset")
        if (
            self.benchmark.kind is BenchmarkKind.ASSET
            and self.benchmark.asset_id == self.data.asset_id
        ):
            raise ValueError("benchmark the own asset with buy and hold")
        self._check_optimization()
        if self.execution_policy != EXECUTION_POLICY:
            raise ValueError("unknown execution policy")
        if self.split_policy not in (SPLIT_POLICY, FULL_POLICY):
            raise ValueError("unknown split policy")
        if not isinstance(self.notes, str):
            raise TypeError("notes must be text")
        rate = to_decimal(self.risk_free_rate)
        if rate < 0 or rate >= 1:
            raise ValueError("risk-free rate must be at least 0 and below 1")
        object.__setattr__(self, "risk_free_rate", rate)
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "created_at", to_utc(self.created_at))
        object.__setattr__(self, "tags", _tags(self.tags))

    @property
    def asset_id(self) -> AssetId:
        return self.data.asset_id

    def _check_optimization(self) -> None:
        if self.optimizer is None:
            if self.objective is not None or self.constraints:
                raise ValueError("objective and constraints need an optimizer")
            return
        if not isinstance(self.optimizer, OptimizerConfig):
            raise TypeError("optimizer must be an OptimizerConfig")
        if not isinstance(self.objective, Objective):
            raise ValueError("an optimization needs an objective")
        if not isinstance(self.constraints, tuple):
            raise TypeError("constraints must be a tuple")
        for constraint in self.constraints:
            if not isinstance(constraint, Constraint):
                raise TypeError("constraints must be Constraint values")
        unique_constraints(self.constraints)
        if self.space.size() < 2:
            raise ValueError("an optimization needs at least two candidates")


def _tags(tags: tuple[str, ...]) -> tuple[str, ...]:
    if not isinstance(tags, tuple):
        raise TypeError("tags must be a tuple")
    cleaned: list[str] = []
    for tag in tags:
        if not isinstance(tag, str) or not tag.strip():
            raise ValueError("tags must not be blank")
        if tag.strip() not in cleaned:
            cleaned.append(tag.strip())
    return tuple(cleaned)
