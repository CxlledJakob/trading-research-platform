"""Chronological single-asset backtest.

A decision at the daily close fills at the next daily open. Stop and target
are resolved inside the following bar: on its 4H bars when those exist, and
on the daily high and low when they do not. The run records which one
happened. When stop and target are both touched in one bar, the stop that
was active at the start of that bar is filled. A trail moves only after the
bar, from that bar's daily high, and protects later bars. An open position
on the last day is sold at that day's close and marked as an end fill.

The bar-by-bar rules live in ``ExecutionCore``. This module drives it with a
strategy and returns the record of the run.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from app.domain.assets.asset import Asset
from app.domain.backtesting.core import ExecutionCore
from app.domain.backtesting.decision import Context, Strategy
from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe, series_adjustment
from app.domain.market_data.time import to_utc
from app.domain.orders.model import Fill, OrderTicket
from app.domain.portfolio.account import Account
from app.domain.portfolio.sizer import Sizer

EXECUTION_POLICY = "next_open_stop_price_v1"
_RESOLUTIONS = frozenset({"4h", "daily", "mixed", "none"})


@dataclass(frozen=True, slots=True)
class BacktestResult:
    """Reproducible record of one single-asset run."""

    run_id: str
    asset_id: AssetId
    period_start: datetime
    period_end: datetime
    timeframe: Timeframe
    strategy_version: str
    costs: CostProfile
    sizing_methods: tuple[str, ...]
    execution_policy: str
    source: str
    adjustment: Adjustment
    intrabar_resolution: str
    fills: tuple[Fill, ...]
    account: Account
    closed_at_end: bool
    rejections: tuple[str, ...]
    orders: tuple[OrderTicket, ...] = ()

    def __post_init__(self) -> None:
        if self.timeframe is not Timeframe.DAILY:
            raise ValueError("backtest signals use the daily timeframe")
        if self.execution_policy != EXECUTION_POLICY:
            raise ValueError("unknown execution policy")
        if self.intrabar_resolution not in _RESOLUTIONS:
            raise ValueError("unknown intrabar resolution")
        if not self.strategy_version.strip():
            raise ValueError("strategy version must not be blank")


def run_backtest(
    asset: Asset,
    daily: Sequence[Bar],
    strategy: Strategy,
    costs: CostProfile,
    *,
    intraday: Sequence[Bar] = (),
    strategy_version: str,
    run_id: str | None = None,
    sizer: Sizer | None = None,
    trade_from: datetime | None = None,
) -> BacktestResult:
    """Run one asset from the first daily close to the last daily close.

    ``sizer`` sizes buy decisions that carry no size of their own. ``trade_from``
    keeps earlier bars as warmup: the strategy sees them, and orders start at
    the first bar at or after that time. The recorded period starts there.
    """
    if not strategy_version.strip():
        raise ValueError("strategy version must not be blank")
    if costs.fixed.currency != asset.currency:
        raise ValueError("cost currency differs from the asset")
    bars = _series(daily, asset, Timeframe.DAILY)
    subbars = _series(intraday, asset, Timeframe.H4) if intraday else ()
    if subbars and (
        subbars[0].source != bars[0].source
        or subbars[0].adjustment != bars[0].adjustment
    ):
        raise ValueError("bars must belong to one series")
    if sizer is not None and sizer.amount is not None:
        if sizer.amount.currency != asset.currency:
            raise ValueError("sizing currency differs from the asset")
    opened = _trade_start(bars, trade_from)
    core = ExecutionCore(
        asset, costs, opened_at=bars[0].timestamp, intraday=subbars, sizer=sizer
    )
    closed_at_end = False

    for index, bar in enumerate(bars):
        following = bars[index + 1].timestamp if index + 1 < len(bars) else None
        core.open_bar(bar, following)
        decision = strategy.decide(
            Context(
                asset, bar.timestamp, bars[: index + 1], core.account, core.protection
            )
        )
        if following is None:
            closed_at_end = core.close_at_end(bar)
        elif index >= opened:
            core.submit(decision, bar.timestamp)

    return BacktestResult(
        run_id or f"run-{uuid4()}",
        asset.asset_id,
        bars[opened].timestamp,
        bars[-1].timestamp,
        Timeframe.DAILY,
        strategy_version.strip(),
        costs,
        tuple(core.methods),
        EXECUTION_POLICY,
        bars[0].source,
        bars[0].adjustment,
        core.resolution(),
        tuple(core.fills),
        core.account,
        closed_at_end,
        tuple(core.rejections),
        core.tickets(),
    )


def _trade_start(bars: Sequence[Bar], trade_from: datetime | None) -> int:
    if trade_from is None:
        return 0
    moment = to_utc(trade_from)
    for index, bar in enumerate(bars):
        if bar.timestamp >= moment:
            return index
    raise ValueError("trade start lies after the bars")


def _series(bars: Sequence[Bar], asset: Asset, timeframe: Timeframe) -> tuple[Bar, ...]:
    if timeframe is Timeframe.DAILY and not bars:
        raise ValueError("bars must not be empty")
    expected = series_adjustment(asset.asset_type)
    previous: datetime | None = None
    prepared: list[Bar] = []
    for bar in bars:
        if not isinstance(bar, Bar):
            raise TypeError("bars must be Bar values")
        if (
            bar.asset_id != asset.asset_id
            or bar.timeframe is not timeframe
            or bar.close.currency != asset.currency
            or bar.adjustment is not expected
        ):
            raise ValueError("bars must belong to one series")
        if previous is not None and (
            bar.timestamp <= previous or bar.source != prepared[0].source
        ):
            raise ValueError("bars must belong to one series")
        previous = bar.timestamp
        prepared.append(bar)
    return tuple(prepared)
