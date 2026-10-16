"""Order intent, the priced order, and the fill.

A strategy emits an intent. Execution prices it and returns a fill. The
signal, the order, and the fill stay separate. V1 has no short sales and no
limit or stop entries.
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

    def __post_init__(self) -> None:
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
    """Executed order. The fill price already includes spread and slippage."""

    order: Order
    price: Money
    notional: Money
    fee: Money

    def __post_init__(self) -> None:
        if not isinstance(self.order, Order):
            raise TypeError("order must be an Order")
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
        if currency != self.order.reference_price.currency:
            raise ValueError("fill currency differs from the order")

    def cash_delta(self) -> Money:
        """Cash change in the instrument currency. A buy is negative."""
        spent = self.notional.amount + self.fee.amount
        if self.order.intent.side is Side.BUY:
            return Money(-spent, self.notional.currency)
        return Money(self.notional.amount - self.fee.amount, self.notional.currency)
