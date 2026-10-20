"""Trades as position cycles.

A trade runs from the first buy on a flat position to the sell that makes it
flat again. Further buys and partial sells inside belong to the same trade.
The lot journal of the performance report stays as the detail view.

Gross result is the sold amount minus the bought amount at fill prices,
which already contain spread and slippage. Fees are the sum of the fees of
every fill in the cycle. The result of all closed trades equals the result
of the lot journal.

Excursions are per unit against the average entry price, from daily bars.
The entry bar counts in full, because the entry fills at its open. Later
bars count in full up to the bar before the exit bar. The exit bar adds
only the exit price, because the ranges after the exit are not part of the
trade. MFE and MAE are therefore lower bounds when an exit falls inside a
bar.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from app.domain.ids import AssetId
from app.domain.market_data.bar import Bar
from app.domain.money import Currency, Money
from app.domain.orders.model import Fill, OrderRole, Side
from app.domain.quantity import Quantity


@dataclass(frozen=True, slots=True)
class Trade:
    trade_id: str
    asset_id: AssetId
    entry_fill_ids: tuple[str, ...]
    exit_fill_ids: tuple[str, ...]
    opened_at: datetime
    closed_at: datetime | None
    quantity: Quantity
    average_entry: Money
    average_exit: Money | None
    gross_pnl: Money | None
    fees: Money
    net_pnl: Money | None
    exit_role: OrderRole | None
    mfe: Money | None
    mae: Money | None

    @property
    def closed(self) -> bool:
        return self.closed_at is not None

    @property
    def duration(self) -> timedelta | None:
        if self.closed_at is None:
            return None
        return self.closed_at - self.opened_at


@dataclass
class _Cycle:
    entries: list[Fill]
    exits: list[Fill]
    held: Decimal


def build_trades(fills: Sequence[Fill], daily: Sequence[Bar] = ()) -> tuple[Trade, ...]:
    """Group fills of one asset into position cycles, in time order."""
    cycles: list[_Cycle] = []
    current: _Cycle | None = None
    asset_id: AssetId | None = None
    for fill in fills:
        intent = fill.order.intent
        if asset_id is None:
            asset_id = intent.asset_id
        elif intent.asset_id != asset_id:
            raise ValueError("trades are built for one asset")
        quantity = intent.quantity.amount
        if intent.side is Side.BUY:
            if current is None:
                current = _Cycle([], [], Decimal(0))
                cycles.append(current)
            current.entries.append(fill)
            current.held += quantity
            continue
        if current is None or quantity > current.held:
            raise ValueError("sell exceeds the open position")
        current.exits.append(fill)
        current.held -= quantity
        if current.held == 0:
            current = None
    bars = tuple(daily)
    return tuple(
        _trade(f"t-{index + 1}", cycle, bars) for index, cycle in enumerate(cycles)
    )


def _trade(trade_id: str, cycle: _Cycle, bars: tuple[Bar, ...]) -> Trade:
    first = cycle.entries[0]
    currency = first.price.currency
    bought = _amount(cycle.entries)
    units = sum(
        (fill.order.intent.quantity.amount for fill in cycle.entries), Decimal(0)
    )
    average_entry = bought / units
    fees = sum((fill.fee.amount for fill in cycle.entries + cycle.exits), Decimal(0))
    closed = cycle.held == 0
    last_exit = cycle.exits[-1] if closed else None
    average_exit = gross = net = None
    if closed:
        sold = _amount(cycle.exits)
        average_exit = Money(sold / units, currency)
        gross = Money(sold - bought, currency)
        net = Money(sold - bought - fees, currency)
    mfe, mae = _excursions(
        bars, first.order.timestamp, last_exit, average_entry, currency
    )
    return Trade(
        trade_id,
        first.order.intent.asset_id,
        tuple(fill.fill_id for fill in cycle.entries),
        tuple(fill.fill_id for fill in cycle.exits),
        first.order.timestamp,
        None if last_exit is None else last_exit.order.timestamp,
        Quantity(units),
        Money(average_entry, currency),
        average_exit,
        gross,
        Money(fees, currency),
        net,
        None if last_exit is None else last_exit.order.intent.role,
        mfe,
        mae,
    )


def _excursions(
    bars: tuple[Bar, ...],
    opened_at: datetime,
    exit_fill: Fill | None,
    entry: Decimal,
    currency: Currency,
) -> tuple[Money | None, Money | None]:
    if not bars:
        return None, None
    start = _bar_index(bars, opened_at)
    if exit_fill is None:
        stop = len(bars)
        prices: list[Decimal] = []
    else:
        stop = _bar_index(bars, exit_fill.order.timestamp)
        prices = [exit_fill.price.amount]
    highs = [bar.high.amount for bar in bars[start:stop]] + prices
    lows = [bar.low.amount for bar in bars[start:stop]] + prices
    if not highs:
        return None, None
    favorable = max(max(highs) - entry, Decimal(0))
    adverse = max(entry - min(lows), Decimal(0))
    return Money(favorable, currency), Money(adverse, currency)


def _bar_index(bars: tuple[Bar, ...], moment: datetime) -> int:
    found = None
    for index, bar in enumerate(bars):
        if bar.timestamp <= moment:
            found = index
        else:
            break
    if found is None:
        raise ValueError("fill lies before the first bar")
    return found


def _amount(fills: list[Fill]) -> Decimal:
    return sum(
        (fill.price.amount * fill.order.intent.quantity.amount for fill in fills),
        Decimal(0),
    )
