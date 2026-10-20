"""Equity, drawdown, trade journal, and summary metrics.

The journal closes buys in the same order as the account: oldest first.
Gross profit is the price difference. Fees on a fill are split across the
lots that fill closes. A win is a trade whose net result is positive.
Profit factor is omitted when there is no losing trade. The largest
drawdown amount and the largest drawdown fraction can come from different
days.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.backtesting.engine import BacktestResult
from app.domain.ids import AssetId
from app.domain.market_data.bar import Bar
from app.domain.money import Currency, Money
from app.domain.orders.model import Fill, OrderRole, Side
from app.domain.portfolio.account import apply_fill, open_account
from app.domain.portfolio.trades import Trade, build_trades
from app.domain.quantity import Quantity


@dataclass(frozen=True, slots=True)
class EquityPoint:
    """Marked equity after the fills of one daily bar."""

    timestamp: datetime
    equity: Money
    drawdown: Money
    drawdown_fraction: Decimal


@dataclass(frozen=True, slots=True)
class JournalEntry:
    """One closed quantity of a single buy."""

    asset_id: AssetId
    quantity: Quantity
    entry_time: datetime
    entry_price: Money
    exit_time: datetime
    exit_price: Money
    exit_role: OrderRole
    gross_pnl: Money
    fees: Money
    net_pnl: Money


@dataclass(frozen=True, slots=True)
class TradeMetrics:
    """Summary of one finished run, in the instrument currency."""

    currency: Currency
    starting: Money
    ending: Money
    net_profit: Money
    net_profit_fraction: Decimal
    realized: Money
    fees: Money
    trades: int
    wins: int
    losses: int
    win_fraction: Decimal | None
    profit_factor: Decimal | None
    max_drawdown: Money
    max_drawdown_fraction: Decimal


@dataclass(frozen=True, slots=True)
class CostSummary:
    """Costs of all fills. Commission is cash; spread and slippage are in the prices."""

    commission: Money
    spread: Money
    slippage: Money

    @property
    def total(self) -> Money:
        return self.commission.add(self.spread).add(self.slippage)


@dataclass(frozen=True, slots=True)
class PerformanceReport:
    """Metrics, the daily equity curve, the lot journal, and the trades.

    The metrics count journal entries, as in V1. Trades are position cycles.
    """

    metrics: TradeMetrics
    equity: tuple[EquityPoint, ...]
    journal: tuple[JournalEntry, ...]
    trades: tuple[Trade, ...] = ()
    costs: CostSummary | None = None


@dataclass
class _OpenLot:
    quantity: Decimal
    price: Decimal
    opened_at: datetime
    fee_per_unit: Decimal


def build_report(result: BacktestResult, daily: Sequence[Bar]) -> PerformanceReport:
    """Rebuild the daily curve and the journal from the run's fills."""
    bars = _daily(result, daily)
    account = open_account(
        result.account.currency,
        timestamp=bars[0].timestamp,
        capital=result.account.starting,
    )
    lots: list[_OpenLot] = []
    journal: list[JournalEntry] = []
    points: list[EquityPoint] = []
    peak = result.account.starting.amount
    max_drawdown = Decimal(0)
    max_fraction = Decimal(0)
    fill_index = 0
    for index, bar in enumerate(bars):
        end = bars[index + 1].timestamp if index + 1 < len(bars) else None
        while fill_index < len(result.fills) and _in_bar(
            result.fills[fill_index].order.timestamp, bar.timestamp, end
        ):
            fill = result.fills[fill_index]
            _apply_journal(journal, lots, fill)
            account = apply_fill(account, fill)
            fill_index += 1
        equity = _marked(account, bar.close)
        if equity.amount > peak:
            peak = equity.amount
        drawdown = peak - equity.amount
        fraction = drawdown / peak
        if drawdown > max_drawdown:
            max_drawdown = drawdown
        if fraction > max_fraction:
            max_fraction = fraction
        points.append(
            EquityPoint(
                bar.timestamp,
                equity,
                Money(drawdown, account.currency),
                fraction,
            )
        )
    if fill_index != len(result.fills):
        raise ValueError("fill falls outside the daily bars")
    if account.cash.amount != result.account.cash.amount:
        raise ValueError("replayed cash differs from the backtest")
    if account.realized.amount != result.account.realized.amount:
        raise ValueError("replayed result differs from the backtest")
    return PerformanceReport(
        _metrics(result, points, journal, max_drawdown, max_fraction),
        tuple(points),
        tuple(journal),
        build_trades(result.fills, bars),
        cost_summary(result.fills, result.account.currency),
    )


def cost_summary(fills: Sequence[Fill], currency: Currency) -> CostSummary:
    """Sum commission, spread, and slippage. A fill without a split counts zero."""
    commission = spread = slippage = Decimal(0)
    for fill in fills:
        if fill.fee.currency != currency:
            raise ValueError("fill currency differs from the account")
        commission += fill.fee.amount
        if fill.spread is not None:
            spread += fill.spread.amount
        if fill.slippage is not None:
            slippage += fill.slippage.amount
    return CostSummary(
        Money(commission, currency), Money(spread, currency), Money(slippage, currency)
    )


def _metrics(
    result: BacktestResult,
    points: list[EquityPoint],
    journal: list[JournalEntry],
    max_drawdown: Decimal,
    max_fraction: Decimal,
) -> TradeMetrics:
    currency = result.account.currency
    starting = result.account.starting
    ending = points[-1].equity
    net = ending.amount - starting.amount
    wins = [entry for entry in journal if entry.net_pnl.amount > 0]
    losses = [entry for entry in journal if entry.net_pnl.amount < 0]
    win_fraction = None if not journal else Decimal(len(wins)) / Decimal(len(journal))
    loss_total = sum((entry.net_pnl.amount for entry in losses), Decimal(0))
    if loss_total == 0:
        profit_factor = None
    else:
        win_total = sum((entry.net_pnl.amount for entry in wins), Decimal(0))
        profit_factor = win_total / -loss_total
    return TradeMetrics(
        currency,
        starting,
        ending,
        Money(net, currency),
        net / starting.amount,
        result.account.realized,
        result.account.fees,
        len(journal),
        len(wins),
        len(losses),
        win_fraction,
        profit_factor,
        Money(max_drawdown, currency),
        max_fraction,
    )


def _apply_journal(
    journal: list[JournalEntry], lots: list[_OpenLot], fill: Fill
) -> None:
    quantity = fill.order.intent.quantity.amount
    if quantity == 0:
        raise ValueError("fill quantity must be positive")
    fee_per_unit = fill.fee.amount / quantity
    if fill.order.intent.side is Side.BUY:
        lots.append(
            _OpenLot(quantity, fill.price.amount, fill.order.timestamp, fee_per_unit)
        )
        return
    remaining = quantity
    while remaining > 0:
        if not lots:
            raise ValueError("sell exceeds the open position")
        lot = lots[0]
        closing = lot.quantity if lot.quantity <= remaining else remaining
        gross = (fill.price.amount - lot.price) * closing
        fees = (lot.fee_per_unit + fee_per_unit) * closing
        journal.append(
            JournalEntry(
                fill.order.intent.asset_id,
                Quantity(closing),
                lot.opened_at,
                Money(lot.price, fill.price.currency),
                fill.order.timestamp,
                fill.price,
                fill.order.intent.role,
                Money(gross, fill.price.currency),
                Money(fees, fill.price.currency),
                Money(gross - fees, fill.price.currency),
            )
        )
        leftover = lot.quantity - closing
        if leftover == 0:
            lots.pop(0)
        else:
            lot.quantity = leftover
        remaining -= closing


def _marked(account, close: Money) -> Money:
    value = account.cash
    for lot in account.lots:
        value = value.add(close.multiply(lot.quantity.amount))
    return value


def _daily(result: BacktestResult, daily: Sequence[Bar]) -> tuple[Bar, ...]:
    if not daily:
        raise ValueError("bars must not be empty")
    previous: datetime | None = None
    for bar in daily:
        if (
            bar.asset_id != result.asset_id
            or bar.close.currency != result.account.currency
        ):
            raise ValueError("bars must belong to the backtest")
        if previous is not None and bar.timestamp <= previous:
            raise ValueError("bar timestamps must be strictly increasing")
        previous = bar.timestamp
    bars = tuple(daily)
    if (
        bars[0].timestamp != result.period_start
        or bars[-1].timestamp != result.period_end
    ):
        raise ValueError("bars must cover the backtest period")
    return bars


def _in_bar(timestamp: datetime, start: datetime, end: datetime | None) -> bool:
    return timestamp >= start and (end is None or timestamp < end)
