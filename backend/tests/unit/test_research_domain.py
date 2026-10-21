"""V2 WP02 research domain: spaces, objective, constraints, experiments."""

from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.execution.costs import zero_costs
from app.domain.ids import AssetId, ExperimentId, StrategyId
from app.domain.market_data.bar import Adjustment, Timeframe
from app.domain.money import Currency, Money
from app.domain.portfolio.sizer import Sizer
from app.domain.portfolio.sizing import SizingMethod
from app.domain.quantity import Quantity
from app.domain.research import (
    Algorithm,
    Benchmark,
    BenchmarkKind,
    Bound,
    Constraint,
    ConstraintStatus,
    DataContext,
    Direction,
    Experiment,
    Metric,
    Objective,
    ObjectiveTerm,
    OptimizerConfig,
    Parameter,
    ParameterKind,
    ParameterSet,
    ParameterSpace,
    StrategyKind,
    StrategyRef,
    StrategyVersion,
    check_constraints,
)

_NOW = datetime(2026, 10, 20, tzinfo=timezone.utc)
_ASSET = AssetId.parse("asset-sie")


def _space() -> ParameterSpace:
    return ParameterSpace(
        (
            Parameter.integer("period", 40, 20, 60, 20),
            Parameter.decimal("trail", "0.05", "0.05", "0.15", "0.05"),
            Parameter.choice("trend", "sma", ("sma", "ema")),
            Parameter.boolean("use_target", False, optimizer_enabled=False),
        )
    )


def _data(**overrides) -> DataContext:
    values = {
        "asset_id": _ASSET,
        "currency": Currency.parse("EUR"),
        "source": "yfinance",
        "adjustment": Adjustment.SPLIT,
        "start": datetime(2016, 1, 1, tzinfo=timezone.utc),
        "end": datetime(2026, 1, 1, tzinfo=timezone.utc),
    }
    values.update(overrides)
    return DataContext(**values)


def _experiment(**overrides) -> Experiment:
    values = {
        "experiment_id": ExperimentId.parse("exp-1"),
        "name": "SMA auf SIE",
        "strategy": StrategyRef(StrategyId.parse("sma_cross"), 1),
        "space": _space(),
        "data": _data(),
        "costs": zero_costs("EUR"),
        "sizing": Sizer(SizingMethod.FIXED_UNITS, units=Quantity(1)),
        "created_at": _NOW,
    }
    values.update(overrides)
    return Experiment(**values)


def _optimized(**overrides) -> Experiment:
    values = {
        "optimizer": OptimizerConfig(Algorithm.GRID, seed=7),
        "objective": Objective(
            (ObjectiveTerm(Metric.CAGR, Direction.MAXIMIZE, Decimal(2)),)
        ),
        "constraints": (
            Constraint(Metric.MAX_DRAWDOWN, Bound.AT_MOST, Decimal("0.25")),
            Constraint(Metric.TRADE_COUNT, Bound.AT_LEAST, Decimal(30)),
        ),
    }
    values.update(overrides)
    return _experiment(**values)


def test_a_numeric_grid_includes_both_bounds() -> None:
    period = Parameter.integer("period", 40, 20, 60, 20)
    trail = Parameter.decimal("trail", "0.05", "0.05", "0.15", "0.05")

    assert period.all_values() == (20, 40, 60)
    assert trail.all_values() == (Decimal("0.05"), Decimal("0.10"), Decimal("0.15"))


@pytest.mark.parametrize(
    "build",
    [
        lambda: Parameter.integer("period", 50, 20, 70, 20),
        lambda: Parameter.integer("period", 30, 20, 60, 20),
        lambda: Parameter.integer("period", 80, 20, 60, 20),
        lambda: Parameter.integer("period", 20, 20, 60, 0),
        lambda: Parameter.integer("period", 60, 60, 20, 20),
        lambda: Parameter.decimal("trail", "0.07", "0.05", "0.15", "0.05"),
        lambda: Parameter.choice("trend", "wma", ("sma", "ema")),
        lambda: Parameter.choice("trend", "sma", ("sma", "sma")),
        lambda: Parameter.choice("trend", "sma", ()),
        lambda: Parameter.integer("Period", 20, 20, 60, 20),
    ],
)
def test_invalid_parameter_definitions_are_rejected(build) -> None:
    with pytest.raises(ValueError):
        build()


def test_parameter_types_are_not_mixed() -> None:
    with pytest.raises(TypeError):
        Parameter.integer("period", True, 0, 1, 1)
    with pytest.raises(TypeError):
        Parameter("trail", ParameterKind.INTEGER, Decimal(1), 1, 1, 1)
    with pytest.raises(TypeError):
        Parameter.decimal("trail", 0.1, "0", "1", "0.1")


def test_a_boolean_is_the_choice_false_true() -> None:
    flag = Parameter.boolean("use_target", True)

    assert flag.all_values() == (False, True)
    assert flag.allows(True)
    assert not flag.allows(1)


def test_the_space_counts_only_optimizer_enabled_values() -> None:
    space = _space()

    assert space.size() == 3 * 3 * 2 * 1
    assert len(list(space.candidates())) == space.size()


def test_candidates_come_in_a_fixed_order() -> None:
    first = list(_space().candidates())
    second = list(_space().candidates())

    assert first == second
    assert first[0].as_dict() == {
        "period": 20,
        "trail": Decimal("0.05"),
        "trend": "sma",
        "use_target": False,
    }
    assert first[1]["trend"] == "ema"
    assert first[-1]["period"] == 60


def test_a_fixed_parameter_keeps_its_default() -> None:
    space = _space()
    flipped = ParameterSet.of({**space.defaults().as_dict(), "use_target": True})

    with pytest.raises(ValueError, match="outside the search space"):
        space.validate(flipped)
    space.validate(space.defaults())


def test_a_candidate_must_set_exactly_the_space_parameters() -> None:
    space = _space()

    with pytest.raises(ValueError, match="exactly"):
        space.validate(ParameterSet.of({"period": 20}))
    with pytest.raises(ValueError, match="outside"):
        space.validate(ParameterSet.of({**space.defaults().as_dict(), "period": 30}))


def test_a_narrowed_space_lies_within_its_base() -> None:
    base = _space()
    narrow = ParameterSpace(
        (
            Parameter.integer("period", 40, 40, 60, 20),
            *base.parameters[1:],
        )
    )
    wider = ParameterSpace(
        (
            Parameter.integer("period", 40, 40, 80, 20),
            *base.parameters[1:],
        )
    )

    assert narrow.is_within(base)
    assert not wider.is_within(base)


def test_parameter_names_are_unique() -> None:
    with pytest.raises(ValueError, match="unique"):
        ParameterSpace(
            (
                Parameter.integer("period", 20, 20, 60, 20),
                Parameter.integer("period", 20, 20, 60, 20),
            )
        )


def test_an_objective_names_each_metric_once_with_a_positive_weight() -> None:
    with pytest.raises(ValueError, match="once"):
        Objective(
            (
                ObjectiveTerm(Metric.CAGR, Direction.MAXIMIZE),
                ObjectiveTerm(Metric.CAGR, Direction.MINIMIZE),
            )
        )
    with pytest.raises(ValueError, match="positive"):
        ObjectiveTerm(Metric.SHARPE, Direction.MAXIMIZE, Decimal(0))
    with pytest.raises(ValueError, match="at least one"):
        Objective(())


def test_constraints_report_satisfied_violated_and_undefined() -> None:
    drawdown = Constraint(Metric.MAX_DRAWDOWN, Bound.AT_MOST, Decimal("0.25"))
    factor = Constraint(Metric.PROFIT_FACTOR, Bound.AT_LEAST, Decimal("1.2"))

    statuses = check_constraints(
        (drawdown, factor),
        {Metric.MAX_DRAWDOWN: Decimal("0.25"), Metric.PROFIT_FACTOR: None},
    )

    assert statuses == (ConstraintStatus.SATISFIED, ConstraintStatus.UNDEFINED)
    assert drawdown.check(Decimal("0.30")) is ConstraintStatus.VIOLATED


def test_a_benchmark_is_buy_and_hold_or_another_asset() -> None:
    assert Benchmark().kind is BenchmarkKind.BUY_AND_HOLD
    with pytest.raises(ValueError):
        Benchmark(BenchmarkKind.ASSET)
    with pytest.raises(ValueError):
        Benchmark(BenchmarkKind.BUY_AND_HOLD, AssetId.parse("asset-spx"))


def test_a_strategy_version_is_frozen_and_labelled() -> None:
    version = StrategyVersion(
        StrategyId.parse("sma_cross"),
        2,
        " SMA Cross ",
        StrategyKind.PYTHON,
        "sma_cross",
        _space(),
        _NOW,
    )

    assert version.label == "SMA Cross v2"
    assert version.ref == StrategyRef(StrategyId.parse("sma_cross"), 2)
    with pytest.raises(AttributeError):
        version.version = 3
    with pytest.raises(ValueError, match="start at 1"):
        StrategyRef(StrategyId.parse("sma_cross"), 0)


def test_an_experiment_pins_policies_and_one_daily_series() -> None:
    experiment = _experiment(tags=("SMA", " SMA ", "Welle 2"))

    assert experiment.asset_id == _ASSET
    assert experiment.execution_policy == "next_open_stop_price_v1"
    assert experiment.split_policy == "chronological_60_20_20"
    assert _experiment(split_policy="full_period").split_policy == "full_period"
    assert experiment.data.intrabar is Timeframe.H4
    assert experiment.tags == ("SMA", "Welle 2")
    with pytest.raises(ValueError, match="unknown split policy"):
        _experiment(split_policy="random")
    with pytest.raises(ValueError, match="execution policy"):
        _experiment(execution_policy="gap_at_open")
    with pytest.raises(ValueError, match="daily"):
        _data(timeframe=Timeframe.H4)
    with pytest.raises(ValueError, match="after it starts"):
        _data(end=datetime(2016, 1, 1, tzinfo=timezone.utc))


def test_an_experiment_keeps_a_risk_free_rate_below_one() -> None:
    assert _experiment().risk_free_rate == 0
    assert _experiment(risk_free_rate="0.03").risk_free_rate == Decimal("0.03")
    with pytest.raises(ValueError, match="risk-free"):
        _experiment(risk_free_rate=Decimal("-0.01"))


def test_an_experiment_rejects_mixed_currencies() -> None:
    with pytest.raises(ValueError, match="cost currency"):
        _experiment(costs=zero_costs("USD"))
    with pytest.raises(ValueError, match="sizing currency"):
        _experiment(
            sizing=Sizer(SizingMethod.FIXED_AMOUNT, amount=Money.of("500", "USD"))
        )


def test_an_optimization_needs_an_objective_and_a_real_space() -> None:
    experiment = _optimized()

    assert experiment.optimizer is not None
    with pytest.raises(ValueError, match="objective"):
        _optimized(objective=None)
    with pytest.raises(ValueError, match="need an optimizer"):
        _experiment(objective=experiment.objective)
    single = ParameterSpace((Parameter.integer("period", 50, 50, 50, 10),))
    with pytest.raises(ValueError, match="two candidates"):
        _optimized(space=single)
    with pytest.raises(ValueError, match="one bound of each kind"):
        _optimized(
            constraints=(
                Constraint(Metric.TRADE_COUNT, Bound.AT_LEAST, Decimal(10)),
                Constraint(Metric.TRADE_COUNT, Bound.AT_LEAST, Decimal(20)),
            )
        )


def test_tpe_needs_a_budget_and_grid_may_run_the_whole_grid() -> None:
    assert OptimizerConfig(Algorithm.GRID).max_candidates is None
    assert OptimizerConfig(Algorithm.TPE, max_candidates=200).seed == 0
    with pytest.raises(ValueError, match="budget"):
        OptimizerConfig(Algorithm.TPE)
    with pytest.raises(ValueError, match="negative"):
        OptimizerConfig(Algorithm.GRID, seed=-1)


def test_an_asset_benchmark_must_be_another_asset() -> None:
    with pytest.raises(ValueError, match="buy and hold"):
        _experiment(benchmark=Benchmark(BenchmarkKind.ASSET, _ASSET))
    other = _experiment(
        benchmark=Benchmark(BenchmarkKind.ASSET, AssetId.parse("asset-dax"))
    )
    assert replace(other, notes="Index").notes == "Index"
