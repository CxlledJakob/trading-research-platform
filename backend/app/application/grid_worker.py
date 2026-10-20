"""Evaluate grid candidates, in this process or in worker processes.

A plan holds everything one candidate needs: the bars, the program text,
the parameter space of the strategy version, the sizer, and the costs. Each
worker process receives the plan once and runs at low priority so the
machine stays usable. A candidate result is one compact row: its values and
its metrics with twelve significant digits.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from decimal import Context, Decimal

from app.application.builder import values_json
from app.domain.analytics.metrics import run_metrics
from app.domain.assets.asset import Asset
from app.domain.backtesting.engine import run_backtest
from app.domain.execution.costs import CostProfile
from app.domain.market_data.bar import Bar
from app.domain.performance import build_report
from app.domain.portfolio.sizer import Sizer
from app.domain.research.parameters import ParameterSet, ParameterSpace
from app.domain.strategy.ir import IrStrategy, loads
from app.infrastructure.storage.optimizations import StoredCandidate

_DIGITS = Context(prec=12)
_BELOW_NORMAL = 0x4000


@dataclass(frozen=True, slots=True)
class Plan:
    asset: Asset
    daily: tuple[Bar, ...]
    intraday: tuple[Bar, ...]
    program: str
    space: ParameterSpace
    sizer: Sizer
    costs: CostProfile
    section: int = 0


_plan: Plan | None = None


def start_worker(plan: Plan) -> None:
    """Process initializer: keep the plan and lower the priority."""
    global _plan
    _plan = plan
    _lower_priority()


def evaluate_in_worker(candidate: int, values: ParameterSet) -> StoredCandidate:
    if _plan is None:
        raise RuntimeError("the worker has no plan")
    return evaluate(_plan, candidate, values)


def evaluate(plan: Plan, candidate: int, values: ParameterSet) -> StoredCandidate:
    parameters = json.dumps(values_json(values), sort_keys=True)
    try:
        strategy = IrStrategy(loads(plan.program), plan.space, values)
        measured = plan.daily[plan.section :]
        result = run_backtest(
            plan.asset,
            plan.daily,
            strategy,
            plan.costs,
            intraday=plan.intraday,
            strategy_version=strategy.version,
            sizer=plan.sizer,
            trade_from=None if plan.section == 0 else measured[0].timestamp,
        )
        report = build_report(result, measured)
        metrics = run_metrics(result, report, measured, plan.asset.asset_type)
    except Exception as exc:
        message = str(exc) or type(exc).__name__
        return StoredCandidate(candidate, parameters, None, message)
    compact = {
        metric.value: None if value is None else _compact(value)
        for metric, value in metrics.values().items()
    }
    return StoredCandidate(
        candidate, parameters, json.dumps(compact, sort_keys=True), None
    )


def _compact(value: Decimal) -> str:
    rounded = _DIGITS.plus(value)
    if rounded.is_zero():
        return "0"
    return format(rounded.normalize(_DIGITS), "f")


def _lower_priority() -> None:
    try:
        if sys.platform == "win32":
            import ctypes

            kernel = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel.SetPriorityClass(kernel.GetCurrentProcess(), _BELOW_NORMAL)
        else:
            os.nice(10)
    except (AttributeError, OSError):
        pass
