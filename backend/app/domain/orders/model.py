"""Order intent, the priced order, the fill, and the order lifecycle.

A strategy emits an intent. Execution prices it and returns a fill. The
signal, the order, and the fill stay separate. V1 has no short sales and no
limit or stop entries.

An ``OrderTicket`` records one order from creation to its end: filled,
rejected, or cancelled. All orders of one position cycle share a group; its
stop and target cancel each other. Identifiers are numbered per run, so the
same run always yields the same identifiers.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime

from app.domain.ids import AssetId
from app.domain.market_data.time import to_utc
from app.domain.money import Money
from app.domain.quantity import Quantity


class Side(enum.StrEnum):
    """Buy spends cash. Sell receives cash. Sell is not a short sale."""

    BUY = "buy"
    SELL = "sell"


class OrderRole(enum.StrEnum):
    """Why the order exists. The role selects the reference price."""

    ENTRY = "entry"
    EXIT = "exit"
    STOP = "stop"
    TRAILING = "trailing"
    TARGET = "target"
    PARTIAL = "partial"
    END = "end"


_NEXT_OPEN = frozenset({OrderRole.ENTRY, OrderRole.EXIT, OrderRole.PARTIAL})
_STOP = frozenset({OrderRole.STOP, OrderRole.TRAILING})


@dataclass(frozen=True, slots=True)
class OrderIntent:
    """What the strategy wants, before a bar supplies the fill price."""

    asset_id: AssetId
    side: Side
    role: OrderRole
    quantity: Quantity
    price: Money | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.side, Side):
            raise TypeError("side must be a Side")
        if not isinstance(self.role, OrderRole):
            raise TypeError("role must be an OrderRole")
        if not isinstance(self.quantity, Quantity) or self.quantity.amount <= 0:
            raise ValueError("order quantity must be positive")
        if self.role in _NEXT_OPEN or self.role is OrderRole.END:
            if self.price is not None:
                raise ValueError("this order takes its price from the bar")
        elif self.role in _STOP or self.role is OrderRole.TARGET:
            if not isinstance(self.price, Money) or self.price.amount <= 0:
                raise ValueError("stop or target price must be positive")
        else:
            raise ValueError("unknown order role")


@dataclass(frozen=True, slots=True)
class Order:
    """An intent plus the reference price of the bar that fills it."""

    intent: OrderIntent
    reference_price: Money
    timestamp: datetime
    order_id: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.order_id, str):
            raise TypeError("order_id must be text")
        if not isinstance(self.intent, OrderIntent):
            raise TypeError("intent must be an OrderIntent")
        if (
            not isinstance(self.reference_price, Money)
            or self.reference_price.amount <= 0
        ):
            raise ValueError("reference price must be positive")
        if (
            self.intent.price is not None
            and self.reference_price.currency != self.intent.price.currency
        ):
            raise ValueError("reference price currency differs from the order")
        object.__setattr__(self, "timestamp", to_utc(self.timestamp))


@dataclass(frozen=True, slots=True)
class Fill:
    """Executed order. The fill price already includes spread and slippage.

    ``fee`` is the commission. ``spread`` and ``slippage`` are the parts of
    the price difference to the reference price, times the quantity. They
    are already inside the notional and change no cash.
    """

    order: Order
    price: Money
    notional: Money
    fee: Money
    fill_id: str = ""
    spread: Money | None = None
    slippage: Money | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.order, Order):
            raise TypeError("order must be an Order")
        if not isinstance(self.fill_id, str):
            raise TypeError("fill_id must be text")
        for label, amount in (
            ("fill price", self.price),
            ("notional", self.notional),
            ("fee", self.fee),
        ):
            if not isinstance(amount, Money):
                raise TypeError(f"{label} must be Money")
        if self.price.amount <= 0 or self.notional.amount < 0 or self.fee.amount < 0:
            raise ValueError("fill amounts must be consistent")
        currency = self.price.currency
        if self.notional.currency != currency or self.fee.currency != currency:
            raise ValueError("fill amounts must share one currency")
        for label, part in (("spread", self.spread), ("slippage", self.slippage)):
            if part is None:
                continue
            if not isinstance(part, Money):
                raise TypeError(f"{label} must be Money")
            if part.amount < 0:
                raise ValueError("fill amounts must be consistent")
            if part.currency != currency:
                raise ValueError("fill amounts must share one currency")
        if currency != self.order.reference_price.currency:
            raise ValueError("fill currency differs from the order")

    def cash_delta(self) -> Money:
        """Cash change in the instrument currency. A buy is negative."""
        spent = self.notional.amount + self.fee.amount
        if self.order.intent.side is Side.BUY:
            return Money(-spent, self.notional.currency)
        return Money(self.notional.amount - self.fee.amount, self.notional.currency)


class OrderStatus(enum.StrEnum):
    """Working orders wait for a bar. The other states are final."""

    WORKING = "working"
    FILLED = "filled"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class OrderTicket:
    """One order across its life.

    ``price`` is the current stop or target price; a trail or a new
    protection amends it and counts ``amendments``. ``quantity`` is the
    requested quantity when known in advance, otherwise the filled one. An
    entry's size is only known at the open that fills it.
    """

    order_id: str
    group_id: str
    asset_id: AssetId
    side: Side
    role: OrderRole
    created_at: datetime
    status: OrderStatus = OrderStatus.WORKING
    price: Money | None = None
    quantity: Quantity | None = None
    closed_at: datetime | None = None
    fill_ids: tuple[str, ...] = ()
    reason: str | None = None
    amendments: int = 0

    def __post_init__(self) -> None:
        for label, value in (("order_id", self.order_id), ("group_id", self.group_id)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{label} must not be blank")
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.side, Side) or not isinstance(self.role, OrderRole):
            raise TypeError("side and role must be enum values")
        if not isinstance(self.status, OrderStatus):
            raise TypeError("status must be an OrderStatus")
        object.__setattr__(self, "created_at", to_utc(self.created_at))
        if self.status is OrderStatus.WORKING:
            if self.closed_at is not None or self.reason is not None:
                raise ValueError("a working order is not closed")
        else:
            if self.closed_at is None:
                raise ValueError("a final order has a close time")
            object.__setattr__(self, "closed_at", to_utc(self.closed_at))
            if self.closed_at < self.created_at:
                raise ValueError("an order cannot close before it exists")
        if self.status is OrderStatus.FILLED and not self.fill_ids:
            raise ValueError("a filled order names its fills")
        if self.status in (OrderStatus.REJECTED, OrderStatus.CANCELLED) and (
            not self.reason
        ):
            raise ValueError("a rejected or cancelled order states a reason")
        if self.amendments < 0:
            raise ValueError("amendments cannot be negative")

    @property
    def is_working(self) -> bool:
        return self.status is OrderStatus.WORKING
