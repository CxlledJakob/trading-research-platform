"""Execution core for one asset, shared by every driver.

The core holds the account, the active protection, the decision waiting for
the next open, and the order book. A driver feeds daily bars in order and
hands over the decision taken at each close. The backtest is one driver;
Historical Replay is meant to be another.

The rules are ``next_open_stop_price_v1``. Each bar first checks a gap
through the stop at the open, then applies the waiting decision at the open,
then resolves stop and target inside the bar: on its 4H bars when they
exist, otherwise on the daily range. When stop and target are both touched
in one bar, the stop that was active at the start of the bar fills. After
the bar a trail moves from the daily high. Spread and slippage worsen every
fill.

Protective orders exist only while a position is open. A protection set
while flat waits for the next entry. Identifiers are numbered per run.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime

from app.domain.assets.asset import Asset
from app.domain.execution.costs import CostProfile
from app.domain.execution.pricing import execute
from app.domain.market_data.bar import Bar
from app.domain.money import Money
from app.domain.orders.model import (
    Fill,
    OrderIntent,
    OrderRole,
    OrderStatus,
    OrderTicket,
    Side,
)
from app.domain.portfolio.account import (
    Account,
    apply_fill,
    open_account,
    position_quantity,
)
from app.domain.portfolio.sizer import Sizer
from app.domain.portfolio.sizing import Sizing, order_quantity
from app.domain.quantity import Quantity
from app.domain.strategy.api import Decision, Protection

OCO = "one cancels other"
POSITION_CLOSED = "position closed"
RUN_ENDED = "run ended"
REPLACED = "protection replaced"
NO_POSITION = "no open position"


class ExecutionCore:
    """Mutable state of one single-asset simulation."""

    def __init__(
        self,
        asset: Asset,
        costs: CostProfile,
        *,
        opened_at: datetime,
        intraday: Sequence[Bar] = (),
        sizer: Sizer | None = None,
    ) -> None:
        self.asset = asset
        self.costs = costs
        self.sizer = sizer
        self.account: Account = open_account(asset.currency, timestamp=opened_at)
        self.protection = Protection()
        self.fills: list[Fill] = []
        self.rejections: list[str] = []
        self.methods: list[str] = []
        self._intraday = tuple(intraday)
        self._modes: list[str] = []
        self._tickets: dict[str, OrderTicket] = {}
        self._pending: Decision | None = None
        self._pending_exit: str | None = None
        self._pending_entry: str | None = None
        self._stop_id: str | None = None
        self._target_id: str | None = None
        self._group: str | None = None
        self._closed_groups: set[str] = set()
        self._counters = {"o": 0, "f": 0, "g": 0}

    def held(self) -> Quantity:
        return position_quantity(self.account, self.asset.asset_id)

    def tickets(self) -> tuple[OrderTicket, ...]:
        return tuple(self._tickets.values())

    def resolution(self) -> str:
        if not self._modes:
            return "none"
        if all(mode == "4h" for mode in self._modes):
            return "4h"
        if all(mode == "daily" for mode in self._modes):
            return "daily"
        return "mixed"

    def open_bar(self, bar: Bar, next_start: datetime | None) -> None:
        """Run the bar from its open to its close."""
        self._gap_stop(bar)
        if self._pending is not None:
            decision, self._pending = self._pending, None
            self._apply_pending(bar, decision)
        if self._protected():
            window = _window(self._intraday, bar.timestamp, next_start)
            self._modes.append("4h" if window else "daily")
            self._resolve(window if window else (bar,))
        if self.held().amount > 0:
            self._set_protection(_ratchet(self.protection, bar.high), bar.timestamp)

    def submit(self, decision: Decision, at: datetime) -> None:
        """Queue a decision taken at a close for the next open."""
        if decision.enter is not None:
            self.methods.append(decision.enter.method.value)
        elif decision.buy and self.sizer is not None:
            self.methods.append(self.sizer.method.value)
        self._pending = decision
        self._pending_exit = None
        self._pending_entry = None
        reserved: str | None = None
        exits = decision.exit_all or decision.exit_quantity is not None
        if exits:
            role = OrderRole.EXIT if decision.exit_all else OrderRole.PARTIAL
            reserved = self._group or self._next("g")
            self._pending_exit = self._open(
                Side.SELL, role, at, reserved, quantity=decision.exit_quantity
            )
        if _enters(decision):
            if self._group is not None and not decision.exit_all:
                group = self._group
            elif reserved is not None and reserved != self._group:
                group = reserved
            else:
                group = self._next("g")
            units = decision.enter.units if decision.enter is not None else None
            if decision.enter is None and self.sizer is not None:
                units = self.sizer.units
            self._pending_entry = self._open(
                Side.BUY, OrderRole.ENTRY, at, group, quantity=units
            )

    def close_at_end(self, bar: Bar) -> bool:
        """Sell an open position at the last close and mark it as the end."""
        held = self.held()
        if held.amount == 0:
            return False
        group = self._group or self._next("g")
        order_id = self._open(Side.SELL, OrderRole.END, bar.timestamp, group)
        fill = self._sell(held, OrderRole.END, bar.close, bar.timestamp, order_id)
        self._filled(order_id, fill)
        self._set_protection(Protection(), bar.timestamp, RUN_ENDED)
        return True

    def _gap_stop(self, bar: Bar) -> None:
        """The open is the first price. A gap through the stop fills at the stop."""
        if self.protection.stop is None or self.held().amount == 0:
            return
        if bar.open.amount > self.protection.stop.amount:
            return
        self._stop_out(self.protection.stop, bar.timestamp)

    def _apply_pending(self, bar: Bar, decision: Decision) -> None:
        quantity = self.held()
        if decision.exit_all or decision.exit_quantity is not None:
            selling = quantity if decision.exit_all else decision.exit_quantity
            if selling is None:
                raise ValueError("exit quantity is missing")
            if quantity.amount == 0:
                selling = Quantity(0)
            order_id = self._pending_exit
            if order_id is None:
                raise ValueError("exit order is missing")
            if selling.amount > quantity.amount:
                message = "exit exceeds the open position"
                self.rejections.append(message)
                self._finish(order_id, OrderStatus.REJECTED, bar.timestamp, message)
            elif selling.amount > 0:
                role = OrderRole.EXIT if decision.exit_all else OrderRole.PARTIAL
                fill = self._sell(selling, role, bar.open, bar.timestamp, order_id)
                self._filled(order_id, fill)
                if self.held().amount == 0:
                    self._set_protection(Protection(), bar.timestamp, POSITION_CLOSED)
            else:
                self._finish(
                    order_id, OrderStatus.CANCELLED, bar.timestamp, NO_POSITION
                )
        if _enters(decision):
            order_id = self._pending_entry
            if order_id is None:
                raise ValueError("entry order is missing")
            try:
                fill, protection = self._enter(bar, decision, order_id)
            except ValueError as exc:
                self.rejections.append(str(exc))
                self._finish(order_id, OrderStatus.REJECTED, bar.timestamp, str(exc))
            else:
                self._filled(order_id, fill)
                self._set_protection(protection, bar.timestamp, REPLACED)
        elif decision.protection is not None:
            self._set_protection(decision.protection, bar.timestamp, REPLACED)

    def _enter(
        self, bar: Bar, decision: Decision, order_id: str
    ) -> tuple[Fill, Protection]:
        flat = self.held().amount == 0
        marks = {} if flat else {self.asset.asset_id: bar.open}
        sizing = decision.enter
        if sizing is not None:
            quantity = order_quantity(
                self.account, sizing, price=bar.open, profile=self.costs, marks=marks
            )
            chosen = _chosen_protection(decision, sizing, self.protection)
            armed = _arm(chosen, bar.open) if flat else chosen
        else:
            if self.sizer is None:
                raise ValueError("buy without a size needs a run sizer")
            chosen = decision.protection or self.protection
            armed = _arm(chosen, bar.open) if flat else chosen
            quantity = order_quantity(
                self.account,
                self.sizer.instruction(armed.stop),
                price=bar.open,
                profile=self.costs,
                marks=marks,
            )
        intent = OrderIntent(self.asset.asset_id, Side.BUY, OrderRole.ENTRY, quantity)
        fill = execute(
            intent,
            self.costs,
            open=bar.open,
            timestamp=bar.timestamp,
            order_id=order_id,
            fill_id=self._next("f"),
        )
        self.account = apply_fill(self.account, fill)
        self.fills.append(fill)
        if flat:
            self._start_cycle(order_id)
        return fill, armed

    def _resolve(self, bars: Sequence[Bar]) -> None:
        for bar in bars:
            if self.held().amount == 0:
                break
            stop = self.protection.stop
            if stop is not None and bar.low.amount <= stop.amount:
                self._stop_out(stop, bar.timestamp)
                break
            target = self.protection.target
            if target is not None and bar.high.amount >= target.amount:
                available = self.held()
                selling = available
                wanted = self.protection.target_quantity
                if wanted is not None and wanted.amount < available.amount:
                    selling = wanted
                order_id = self._target_id
                if order_id is None:
                    raise ValueError("target order is missing")
                fill = self._sell(
                    selling, OrderRole.TARGET, target, bar.timestamp, order_id
                )
                self._filled(order_id, fill)
                self._target_id = None
                remaining = replace(self.protection, target=None, target_quantity=None)
                if self.held().amount == 0:
                    self._set_protection(Protection(), bar.timestamp, OCO)
                    break
                self._set_protection(remaining, bar.timestamp)

    def _stop_out(self, stop: Money, timestamp: datetime) -> None:
        order_id = self._stop_id
        if order_id is None:
            raise ValueError("stop order is missing")
        fill = self._sell(self.held(), OrderRole.STOP, stop, timestamp, order_id)
        self._filled(order_id, fill)
        self._stop_id = None
        self._set_protection(Protection(), timestamp, OCO)

    def _sell(
        self,
        quantity: Quantity,
        role: OrderRole,
        price: Money,
        timestamp: datetime,
        order_id: str,
    ) -> Fill:
        limit = price if role in {OrderRole.STOP, OrderRole.TARGET} else None
        intent = OrderIntent(self.asset.asset_id, Side.SELL, role, quantity, limit)
        ids = {"order_id": order_id, "fill_id": self._next("f")}
        if role is OrderRole.END:
            fill = execute(intent, self.costs, close=price, timestamp=timestamp, **ids)
        elif role in {OrderRole.EXIT, OrderRole.PARTIAL}:
            fill = execute(intent, self.costs, open=price, timestamp=timestamp, **ids)
        else:
            fill = execute(intent, self.costs, timestamp=timestamp, **ids)
        self.account = apply_fill(self.account, fill)
        self.fills.append(fill)
        return fill

    def _protected(self) -> bool:
        if self.held().amount == 0:
            return False
        return self.protection.stop is not None or self.protection.target is not None

    def _set_protection(
        self, protection: Protection, at: datetime, reason: str = REPLACED
    ) -> None:
        self.protection = protection
        if self.held().amount == 0:
            for order_id in (self._stop_id, self._target_id):
                if order_id is not None:
                    self._finish(order_id, OrderStatus.CANCELLED, at, reason)
            self._stop_id = None
            self._target_id = None
            if self._group is not None:
                self._closed_groups.add(self._group)
            self._group = None
            return
        self._stop_id = self._sync(
            self._stop_id, OrderRole.STOP, protection.stop, None, at, reason
        )
        self._target_id = self._sync(
            self._target_id,
            OrderRole.TARGET,
            protection.target,
            protection.target_quantity,
            at,
            reason,
        )

    def _sync(
        self,
        order_id: str | None,
        role: OrderRole,
        price: Money | None,
        quantity: Quantity | None,
        at: datetime,
        reason: str,
    ) -> str | None:
        if price is None:
            if order_id is not None:
                self._finish(order_id, OrderStatus.CANCELLED, at, reason)
            return None
        if order_id is None:
            group = self._group or self._next("g")
            return self._open(
                Side.SELL, role, at, group, price=price, quantity=quantity
            )
        ticket = self._tickets[order_id]
        if ticket.price != price or ticket.quantity != quantity:
            self._tickets[order_id] = replace(
                ticket,
                price=price,
                quantity=quantity,
                amendments=ticket.amendments + 1,
            )
        return order_id

    def _start_cycle(self, order_id: str) -> None:
        ticket = self._tickets[order_id]
        group = ticket.group_id
        if group in self._closed_groups or group == self._group:
            group = self._next("g")
            self._tickets[order_id] = replace(ticket, group_id=group)
        self._group = group

    def _open(
        self,
        side: Side,
        role: OrderRole,
        at: datetime,
        group: str,
        *,
        price: Money | None = None,
        quantity: Quantity | None = None,
    ) -> str:
        order_id = self._next("o")
        self._tickets[order_id] = OrderTicket(
            order_id,
            group,
            self.asset.asset_id,
            side,
            role,
            at,
            price=price,
            quantity=quantity,
        )
        return order_id

    def _filled(self, order_id: str, fill: Fill) -> None:
        ticket = self._tickets[order_id]
        self._tickets[order_id] = replace(
            ticket,
            status=OrderStatus.FILLED,
            closed_at=fill.order.timestamp,
            fill_ids=ticket.fill_ids + (fill.fill_id,),
            quantity=ticket.quantity or fill.order.intent.quantity,
        )

    def _finish(
        self, order_id: str, status: OrderStatus, at: datetime, reason: str
    ) -> None:
        ticket = self._tickets[order_id]
        self._tickets[order_id] = replace(
            ticket, status=status, closed_at=at, reason=reason
        )

    def _next(self, prefix: str) -> str:
        self._counters[prefix] += 1
        return f"{prefix}-{self._counters[prefix]}"


def _enters(decision: Decision) -> bool:
    return decision.enter is not None or decision.buy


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


def _ratchet(protection: Protection, high: Money) -> Protection:
    if protection.trail is None:
        return protection
    candidate = high.amount - protection.trail
    if candidate <= 0:
        return protection
    if protection.stop is not None and candidate <= protection.stop.amount:
        return protection
    return replace(protection, stop=Money(candidate, high.currency))


def _window(
    bars: Sequence[Bar], start: datetime, end: datetime | None
) -> tuple[Bar, ...]:
    return tuple(
        bar
        for bar in bars
        if bar.timestamp >= start and (end is None or bar.timestamp < end)
    )


def _same_currency(price: Money | None, reference: Money, label: str) -> None:
    if price is not None and price.currency != reference.currency:
        raise ValueError(f"{label} currency differs from the asset")
