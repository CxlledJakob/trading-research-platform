"""Turn one order intent into one fill.

The caller decides which bar and which event apply. This module only prices
that decision. A daily entry, exit, or partial exit uses the next bar open.
A stop or trailing stop uses its stop price, including when the bar gaps
through it. A target uses its target price. The forced close on the last day
uses that bar's close. Spread and slippage are applied after that reference
price. Which of two events wins inside one bar is decided by the backtest.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from app.domain.execution.costs import CostProfile, commission
from app.domain.market_data.time import to_utc
from app.domain.money import Money
from app.domain.orders.model import Fill, Order, OrderIntent, OrderRole, Side

_NEXT_OPEN = frozenset({OrderRole.ENTRY, OrderRole.EXIT, OrderRole.PARTIAL})
_STOP = frozenset({OrderRole.STOP, OrderRole.TRAILING})


def reference_price(
    intent: OrderIntent,
    *,
    open: Money | None = None,
    close: Money | None = None,
) -> Money:
    """Return the price before spread and slippage."""
    if intent.role in _NEXT_OPEN:
        return _required(open, "next open")
    if intent.role in _STOP or intent.role is OrderRole.TARGET:
        return _order_price(intent)
    if intent.role is OrderRole.END:
        return _required(close, "end close")
    raise ValueError("unknown order role")


def execute(
    intent: OrderIntent,
    profile: CostProfile,
    *,
    open: Money | None = None,
    close: Money | None = None,
    timestamp: datetime,
    order_id: str = "",
    fill_id: str = "",
) -> Fill:
    """Fill the whole requested quantity at the worsened price."""
    reference = reference_price(intent, open=open, close=close)
    if reference.currency != profile.fixed.currency:
        raise ValueError("price currency differs from the cost profile")
    price = _adverse_price(intent.side, reference, profile)
    quantity = intent.quantity.amount
    notional = price.multiply(quantity)
    order = Order(intent, reference, to_utc(timestamp), order_id)
    return Fill(
        order,
        price,
        notional,
        commission(profile, notional),
        fill_id,
        reference.multiply(profile.spread * quantity),
        reference.multiply(profile.slippage * quantity),
    )


def _adverse_price(side: Side, reference: Money, profile: CostProfile) -> Money:
    adverse = profile.spread + profile.slippage
    if side is Side.BUY:
        return reference.multiply(Decimal(1) + adverse)
    return reference.multiply(Decimal(1) - adverse)


def _required(price: Money | None, label: str) -> Money:
    if not isinstance(price, Money) or price.amount <= 0:
        raise ValueError(f"{label} is required")
    return price


def _order_price(intent: OrderIntent) -> Money:
    if intent.price is None:
        raise ValueError("stop or target price is required")
    return intent.price
