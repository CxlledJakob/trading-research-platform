"""Buy & Hold benchmark and the comparison with a run.

Buy & Hold runs like a strategy through the same engine: it buys with the
whole capital at the first close, which fills at the second bar's open, and
the engine sells at the last close. The caller passes the costs; for the
run's own asset these are the run's costs. An asset benchmark, for example
an index, is Buy & Hold on that asset's daily bars.

Excess values are the run minus the benchmark. Returns are fractions, so a
benchmark in another currency stays comparable.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.domain.analytics.metrics import RunMetrics, run_metrics
from app.domain.assets.asset import Asset
from app.domain.backtesting.engine import BacktestResult, run_backtest
from app.domain.execution.costs import CostProfile
from app.domain.market_data.bar import Bar
from app.domain.performance.report import PerformanceReport, build_report
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.strategy.api import Decision, StrategyContext

BUY_AND_HOLD_VERSION = "buy-and-hold"


class BuyAndHold:
    """Buy once with the whole capital at the first close."""

    version = BUY_AND_HOLD_VERSION

    def decide(self, context: StrategyContext) -> Decision:
        if len(context.daily) != 1:
            return Decision()
        return Decision(enter=Sizing(SizingMethod.ACCOUNT_PERCENT, percent=Decimal(1)))


@dataclass(frozen=True, slots=True)
class BenchmarkRun:
    result: BacktestResult
    report: PerformanceReport
    metrics: RunMetrics


@dataclass(frozen=True, slots=True)
class BenchmarkComparison:
    benchmark: RunMetrics
    excess_return: Decimal
    excess_cagr: Decimal | None


def buy_and_hold(
    asset: Asset,
    daily: Sequence[Bar],
    costs: CostProfile,
    *,
    risk_free_rate: Decimal = Decimal(0),
    run_id: str = "benchmark",
) -> BenchmarkRun:
    bars = tuple(daily)
    result = run_backtest(
        asset,
        bars,
        BuyAndHold(),
        costs,
        strategy_version=BUY_AND_HOLD_VERSION,
        run_id=run_id,
    )
    report = build_report(result, bars)
    metrics = run_metrics(
        result, report, bars, asset.asset_type, risk_free_rate=risk_free_rate
    )
    return BenchmarkRun(result, report, metrics)


def compare(run: RunMetrics, benchmark: RunMetrics) -> BenchmarkComparison:
    excess_cagr = None
    if run.cagr is not None and benchmark.cagr is not None:
        excess_cagr = run.cagr - benchmark.cagr
    return BenchmarkComparison(
        benchmark, run.total_return - benchmark.total_return, excess_cagr
    )
