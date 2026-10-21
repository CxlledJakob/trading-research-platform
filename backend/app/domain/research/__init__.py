"""V2 research domain: experiments, strategy versions, search spaces.

These types describe research. They do not run it. Storage arrives with
WP08 and WP17, scoring with WP11. The 60/20/20 split lives in ``split``.
The walk-forward windows live in ``walkforward``. The trade bootstrap
lives in ``montecarlo``. The sign-randomization null lives in ``edge``.
"""

from app.domain.research.benchmark import Benchmark, BenchmarkKind
from app.domain.research.experiment import (
    SPLIT_POLICY,
    TEST_FRACTION,
    TOP_CANDIDATES,
    TRAIN_FRACTION,
    VALIDATION_FRACTION,
    Algorithm,
    DataContext,
    Experiment,
    OptimizerConfig,
)
from app.domain.research.objective import (
    Bound,
    Constraint,
    ConstraintStatus,
    Direction,
    Metric,
    Objective,
    ObjectiveTerm,
    check_constraints,
)
from app.domain.research.parameters import (
    Parameter,
    ParameterKind,
    ParameterSet,
    ParameterSpace,
    ParameterValue,
)
from app.domain.research.strategy_version import (
    StrategyKind,
    StrategyRef,
    StrategyVersion,
)

__all__ = [
    "SPLIT_POLICY",
    "TEST_FRACTION",
    "TOP_CANDIDATES",
    "TRAIN_FRACTION",
    "VALIDATION_FRACTION",
    "Algorithm",
    "Benchmark",
    "BenchmarkKind",
    "Bound",
    "Constraint",
    "ConstraintStatus",
    "DataContext",
    "Direction",
    "Experiment",
    "Metric",
    "Objective",
    "ObjectiveTerm",
    "OptimizerConfig",
    "Parameter",
    "ParameterKind",
    "ParameterSet",
    "ParameterSpace",
    "ParameterValue",
    "StrategyKind",
    "StrategyRef",
    "StrategyVersion",
    "check_constraints",
]
