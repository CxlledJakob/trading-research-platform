"""Entry size for one long buy.

Fixed units returns that quantity. Fixed amount spends that sum, including
the fee. Account percent spends that fraction of the base, but never more
cash than is available. Risk percent uses quantity = base × percent /
(entry − stop) and is refused when no stop is set or the position does not
fit in cash. Compounding uses current equity as the base. Without it, the
base is the starting capital.
"""

from __future__ import annotations

import enum
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from app.domain.decimals import to_decimal
from app.domain.execution.costs import CostProfile, commission
from app.domain.ids import AssetId
from app.domain.money import Money
from app.domain.portfolio.account import Account, equity
from app.domain.quantity import Quantity


class SizingMethod(enum.StrEnum):
    """V1 ways to turn capital into a buy quantity."""

    FIXED_UNITS = "fixed_units"
    FIXED_AMOUNT = "fixed_amount"
    ACCOUNT_PERCENT = "account_percent"
    RISK_PERCENT = "risk_percent"


@dataclass(frozen=True, slots=True)
class Sizing:
    """One sizing instruction. The fields that do not apply stay empty."""

    method: SizingMethod
    compounding: bool = True
    units: Quantity | None = None
    amount: Money | None = None
    percent: Decimal | None = None
    stop: Money | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.method, SizingMethod):
            raise TypeError("sizing method must be a SizingMethod")
        if not isinstance(self.compounding, bool):
            raise TypeError("compounding must be a bool")
        if self.method is SizingMethod.FIXED_UNITS:
            if not isinstance(self.units, Quantity) or self.units.amount <= 0:
                raise ValueError("fixed units must be positive")
        elif self.method is SizingMethod.FIXED_AMOUNT:
            if not isinstance(self.amount, Money) or self.amount.amount <= 0:
                raise ValueError("fixed amount must be positive")
        elif self.method is SizingMethod.ACCOUNT_PERCENT:
            object.__setattr__(
                self, "percent", percent_value(self.percent, capped=True)
            )
        elif self.method is SizingMethod.RISK_PERCENT:
            object.__setattr__(
                self, "percent", percent_value(self.percent, capped=False)
            )
            if self.stop is None:
                raise ValueError("risk sizing requires a stop")
            if not isinstance(self.stop, Money) or self.stop.amount <= 0:
                raise ValueError("stop must be positive")
        else:
            raise ValueError("unknown sizing method")


def order_quantity(
    account: Account,
    sizing: Sizing,
    *,
    price: Money,
    profile: CostProfile,
    marks: Mapping[AssetId, Money] | None = None,
) -> Quantity:
    """Return the buy quantity for this sizing instruction."""
    if not isinstance(price, Money) or price.amount <= 0:
        raise ValueError("entry price must be positive")
    if price.currency != account.currency or profile.fixed.currency != account.currency:
        raise ValueError("price currency differs from the account")
    if sizing.method is SizingMethod.FIXED_UNITS:
        if sizing.units is None:
            raise ValueError("fixed units must be positive")
        return sizing.units
    if sizing.method is SizingMethod.FIXED_AMOUNT:
        if sizing.amount is None:
            raise ValueError("fixed amount must be positive")
        if sizing.amount.currency != account.currency:
            raise ValueError("amount currency differs from the account")
        if sizing.amount.amount > account.cash.amount:
            raise ValueError("insufficient cash")
        return _quantity_for_spend(sizing.amount.amount, price, profile)
    base = _base(account, sizing, marks or {})
    if sizing.percent is None:
        raise ValueError("percent must be positive")
    if sizing.method is SizingMethod.ACCOUNT_PERCENT:
        budget = base.amount * sizing.percent
        spendable = budget if budget < account.cash.amount else account.cash.amount
        return _quantity_for_spend(spendable, price, profile)
    if sizing.stop is None:
        raise ValueError("risk sizing requires a stop")
    if sizing.stop.currency != account.currency:
        raise ValueError("stop currency differs from the account")
    distance = price.amount - sizing.stop.amount
    if distance <= 0:
        raise ValueError("stop must be below the entry")
    quantity = Quantity(base.amount * sizing.percent / distance)
    if _entry_cost(quantity.amount, price, profile) > account.cash.amount:
        raise ValueError("insufficient cash")
    return quantity


def _base(
    account: Account,
    sizing: Sizing,
    marks: Mapping[AssetId, Money],
) -> Money:
    if sizing.compounding:
        return equity(account, marks)
    return account.starting


def _quantity_for_spend(
    spendable: Decimal,
    price: Money,
    profile: CostProfile,
) -> Quantity:
    if spendable <= 0:
        raise ValueError("insufficient cash")
    notional = _max_notional(spendable, profile)
    fill = price.amount * (Decimal(1) + profile.spread + profile.slippage)
    return Quantity(notional / fill)


def _max_notional(spendable: Decimal, profile: CostProfile) -> Decimal:
    threshold = profile.free_threshold.amount
    if threshold > 0 and spendable >= threshold:
        return spendable
    notional = (spendable - profile.fixed.amount) / (Decimal(1) + profile.percent)
    fee = profile.fixed.amount + profile.percent * notional
    if fee < profile.minimum.amount:
        notional = spendable - profile.minimum.amount
        fee = profile.minimum.amount
    if profile.maximum is not None and fee > profile.maximum.amount:
        notional = spendable - profile.maximum.amount
    if notional <= 0:
        raise ValueError("insufficient cash")
    return notional


def _entry_cost(quantity: Decimal, price: Money, profile: CostProfile) -> Decimal:
    fill = price.amount * (Decimal(1) + profile.spread + profile.slippage)
    notional = fill * quantity
    fee = commission(profile, Money(notional, price.currency)).amount
    return notional + fee


def percent_value(value: Decimal | None, *, capped: bool) -> Decimal:
    """A positive fraction; account percent stays at or below one."""
    parsed = to_decimal(value)
    if parsed <= 0:
        raise ValueError("percent must be positive")
    if capped and parsed > 1:
        raise ValueError("account percent cannot exceed 100 percent")
    return parsed
