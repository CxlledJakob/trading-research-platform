"""Chronological single-asset backtest.

A decision at the daily close fills at the next daily open. Stop and target
are resolved inside the following bar: on its 4H bars when those exist, and
on the daily high and low when they do not. The run records which one
happened. When stop and target are both touched in one bar, the stop that
was active at the start of that bar is filled. A trail moves only after the
bar, from that bar's daily high, and protects later bars. An open position
on the last day is sold at that day's close and marked as an end fill.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import uuid4

from app.domain.assets.asset import Asset
from app.domain.backtesting.decision import Context, Decision, Protection, Strategy
from app.domain.execution.costs import CostProfile
from app.domain.execution.pricing import execute
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe, series_adjustment
from app.domain.money import Money
from app.domain.orders.model import Fill, OrderIntent, OrderRole, Side
from app.domain.portfolio.account import (
    Account,
    apply_fill,
    open_account,
    position_quantity,
)
from app.domain.portfolio.sizing import Sizing, order_quantity
from app.domain.quantity import Quantity

EXECUTION_POLICY = "next_open_stop_price_v1"
_RESOLUTIONS = frozenset({"4h", "daily", "mixed", "none"})


@dataclass(frozen=True, slots=True)
class _Pending:
    decision: Decision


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
) -> BacktestResult:
    """Run one asset from the first daily close to the last daily close."""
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
    account = open_account(asset.currency, timestamp=bars[0].timestamp)
    protection = Protection()
    pending: _Pending | None = None
    fills: list[Fill] = []
    rejections: list[str] = []
    methods: list[str] = []
    modes: list[str] = []
    closed_at_end = False

    for index, bar in enumerate(bars):
        account, protection = _gap_stop(account, asset, bar, costs, protection, fills)
        if pending is not None:
            account, protection = _apply_pending(
                account,
                asset,
                bar,
                costs,
                pending.decision,
                protection,
                fills,
                rejections,
            )
        if _protected(account, asset.asset_id, protection):
            window = _window(
                subbars,
                bar.timestamp,
                bars[index + 1].timestamp if index + 1 < len(bars) else None,
            )
            mode = "4h" if window else "daily"
            modes.append(mode)
            resolving = window if window else (bar,)
            account, protection = _resolve(
                account, asset, costs, protection, resolving, fills
            )
        if position_quantity(account, asset.asset_id).amount > 0:
            protection = _ratchet(protection, bar.high)
        decision = strategy.decide(
            Context(asset, bar.timestamp, bars[: index + 1], account, protection)
        )
        if index + 1 == len(bars):
            if position_quantity(account, asset.asset_id).amount > 0:
                account, fill = _sell(
                    account,
                    asset,
                    position_quantity(account, asset.asset_id),
                    OrderRole.END,
                    bar.close,
                    bar.timestamp,
                    costs,
                )
                fills.append(fill)
                closed_at_end = True
        else:
            if decision.enter is not None:
                methods.append(decision.enter.method.value)
            pending = _Pending(decision)

    return BacktestResult(
        run_id or f"run-{uuid4()}",
        asset.asset_id,
        bars[0].timestamp,
        bars[-1].timestamp,
        Timeframe.DAILY,
        strategy_version.strip(),
        costs,
        tuple(methods),
        EXECUTION_POLICY,
        bars[0].source,
        bars[0].adjustment,
        _resolution(modes),
        tuple(fills),
        account,
        closed_at_end,
        tuple(rejections),
    )


def _gap_stop(
    account: Account,
    asset: Asset,
    bar: Bar,
    costs: CostProfile,
    protection: Protection,
    fills: list[Fill],
) -> tuple[Account, Protection]:
    """The open is the first price. A gap through the stop fills at the stop."""
    if protection.stop is None:
        return account, protection
    if position_quantity(account, asset.asset_id).amount == 0:
        return account, protection
    if bar.open.amount > protection.stop.amount:
        return account, protection
    account, fill = _sell(
        account,
        asset,
        position_quantity(account, asset.asset_id),
        OrderRole.STOP,
        protection.stop,
        bar.timestamp,
        costs,
    )
    fills.append(fill)
    return account, Protection()


def _apply_pending(
    account: Account,
    asset: Asset,
    bar: Bar,
    costs: CostProfile,
    decision: Decision,
    protection: Protection,
    fills: list[Fill],
    rejections: list[str],
) -> tuple[Account, Protection]:
    quantity = position_quantity(account, asset.asset_id)
    if decision.exit_all or decision.exit_quantity is not None:
        selling = quantity if decision.exit_all else decision.exit_quantity
        if selling is None:
            raise ValueError("exit quantity is missing")
        if quantity.amount == 0:
            selling = Quantity(0)
        if selling.amount > quantity.amount:
            rejections.append("exit exceeds the open position")
        elif selling.amount > 0:
            role = OrderRole.EXIT if decision.exit_all else OrderRole.PARTIAL
            account, fill = _sell(
                account, asset, selling, role, bar.open, bar.timestamp, costs
            )
            fills.append(fill)
            if position_quantity(account, asset.asset_id).amount == 0:
                protection = Protection()
    if decision.enter is not None:
        try:
            account, fill, protection = _enter(
                account, asset, bar, costs, decision, protection
            )
        except ValueError as exc:
            rejections.append(str(exc))
        else:
            fills.append(fill)
    elif decision.protection is not None:
        protection = decision.protection
    return account, protection


def _enter(
    account: Account,
    asset: Asset,
    bar: Bar,
    costs: CostProfile,
    decision: Decision,
    current: Protection,
) -> tuple[Account, Fill, Protection]:
    sizing = decision.enter
    if sizing is None:
        raise ValueError("entry is missing")
    flat = position_quantity(account, asset.asset_id).amount == 0
    marks = {} if flat else {asset.asset_id: bar.open}
    quantity = order_quantity(
        account, sizing, price=bar.open, profile=costs, marks=marks
    )
    chosen = _chosen_protection(decision, sizing, current)
    armed = _arm(chosen, bar.open) if flat else chosen
    intent = OrderIntent(asset.asset_id, Side.BUY, OrderRole.ENTRY, quantity)
    fill = execute(intent, costs, open=bar.open, timestamp=bar.timestamp)
    return apply_fill(account, fill), fill, armed


def _chosen_protection(
    decision: Decision, sizing: Sizing, current: Protection
) -> Protection:
    chosen = decision.protection
    if chosen is None and sizing.stop is not None:
        chosen = Protection(stop=sizing.stop)
    if chosen is None:
        return current
    if (
        sizing.stop is not None
        and chosen.stop is not None
        and chosen.stop.amount != sizing.stop.amount
    ):
        raise ValueError("risk stop differs from the protected stop")
    return chosen


def _arm(protection: Protection, open_price: Money) -> Protection:
    stop = protection.stop
    if protection.trail is not None:
        trailed = open_price.amount - protection.trail
        if trailed <= 0:
            raise ValueError("trail leaves no positive stop")
        if stop is None or trailed > stop.amount:
            stop = Money(trailed, open_price.currency)
    if stop is not None and stop.amount >= open_price.amount:
        raise ValueError("stop must be below the entry")
    if protection.target is not None and protection.target.amount <= open_price.amount:
        raise ValueError("target must be above the entry")
    _same_currency(stop, open_price, "stop")
    _same_currency(protection.target, open_price, "target")
    return replace(protection, stop=stop)


def _resolve(
    account: Account,
    asset: Asset,
    costs: CostProfile,
    protection: Protection,
    bars: Sequence[Bar],
    fills: list[Fill],
) -> tuple[Account, Protection]:
    for bar in bars:
        if position_quantity(account, asset.asset_id).amount == 0:
            break
        if protection.stop is not None and bar.low.amount <= protection.stop.amount:
            account, fill = _sell(
                account,
                asset,
                position_quantity(account, asset.asset_id),
                OrderRole.STOP,
                protection.stop,
                bar.timestamp,
                costs,
            )
            fills.append(fill)
            protection = Protection()
            break
        if (
            protection.target is not None
            and bar.high.amount >= protection.target.amount
        ):
            available = position_quantity(account, asset.asset_id)
            selling = available
            if (
                protection.target_quantity is not None
                and protection.target_quantity.amount < available.amount
            ):
                selling = protection.target_quantity
            account, fill = _sell(
                account,
                asset,
                selling,
                OrderRole.TARGET,
                protection.target,
                bar.timestamp,
                costs,
            )
            fills.append(fill)
            protection = replace(protection, target=None, target_quantity=None)
            if position_quantity(account, asset.asset_id).amount == 0:
                protection = Protection()
                break
    return account, protection


def _sell(
    account: Account,
    asset: Asset,
    quantity: Quantity,
    role: OrderRole,
    price: Money,
    timestamp: datetime,
    costs: CostProfile,
) -> tuple[Account, Fill]:
    limit = price if role in {OrderRole.STOP, OrderRole.TARGET} else None
    intent = OrderIntent(asset.asset_id, Side.SELL, role, quantity, limit)
    if role is OrderRole.END:
        fill = execute(intent, costs, close=price, timestamp=timestamp)
    elif role in {OrderRole.EXIT, OrderRole.PARTIAL}:
        fill = execute(intent, costs, open=price, timestamp=timestamp)
    else:
        fill = execute(intent, costs, timestamp=timestamp)
    return apply_fill(account, fill), fill


def _ratchet(protection: Protection, high: Money) -> Protection:
    if protection.trail is None:
        return protection
    candidate = high.amount - protection.trail
    if candidate <= 0:
        return protection
    if protection.stop is not None and candidate <= protection.stop.amount:
        return protection
    return replace(protection, stop=Money(candidate, high.currency))


def _protected(account: Account, asset_id: AssetId, protection: Protection) -> bool:
    if position_quantity(account, asset_id).amount == 0:
        return False
    return protection.stop is not None or protection.target is not None


def _window(
    bars: Sequence[Bar],
    start: datetime,
    end: datetime | None,
) -> tuple[Bar, ...]:
    return tuple(
        bar
        for bar in bars
        if bar.timestamp >= start and (end is None or bar.timestamp < end)
    )


def _resolution(modes: list[str]) -> str:
    if not modes:
        return "none"
    if all(mode == "4h" for mode in modes):
        return "4h"
    if all(mode == "daily" for mode in modes):
        return "daily"
    return "mixed"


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


def _same_currency(price: Money | None, reference: Money, label: str) -> None:
    if price is not None and price.currency != reference.currency:
        raise ValueError(f"{label} currency differs from the asset")
