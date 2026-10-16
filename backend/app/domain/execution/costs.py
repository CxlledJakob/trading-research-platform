"""Configurable commission, spread, and slippage.

The commission is ``max(minimum, fixed + percent * notional)``. An optional
maximum caps it. When the free threshold is above zero and the notional
reaches it, the commission is zero. A threshold of zero disables that waiver.

Spread and slippage are fractions of the reference price. Both apply in full
and against the trader: a buy fills higher and a sell fills lower. Amounts
are in the instrument currency because V1 does not convert currencies.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.domain.decimals import to_decimal
from app.domain.money import Money


@dataclass(frozen=True, slots=True)
class CostProfile:
    """One reproducible cost setting for every fill of a run."""

    fixed: Money
    percent: Decimal
    minimum: Money
    maximum: Money | None
    free_threshold: Money
    spread: Decimal
    slippage: Decimal

    def __post_init__(self) -> None:
        fixed = _non_negative_money(self.fixed, "fixed fee")
        minimum = _non_negative_money(self.minimum, "minimum fee")
        threshold = _non_negative_money(self.free_threshold, "free threshold")
        percent = _rate(self.percent, "percent")
        spread = _rate(self.spread, "spread")
        slippage = _rate(self.slippage, "slippage")
        if spread + slippage >= 1:
            raise ValueError("spread and slippage must stay below 100 percent")
        currency = fixed.currency
        if minimum.currency != currency or threshold.currency != currency:
            raise ValueError("cost amounts must share one currency")
        maximum = self.maximum
        if maximum is not None:
            maximum = _non_negative_money(maximum, "maximum fee")
            if maximum.currency != currency:
                raise ValueError("cost amounts must share one currency")
            if maximum.amount < minimum.amount:
                raise ValueError("maximum fee cannot be below the minimum")
        object.__setattr__(self, "fixed", fixed)
        object.__setattr__(self, "percent", percent)
        object.__setattr__(self, "minimum", minimum)
        object.__setattr__(self, "maximum", maximum)
        object.__setattr__(self, "free_threshold", threshold)
        object.__setattr__(self, "spread", spread)
        object.__setattr__(self, "slippage", slippage)


def commission(profile: CostProfile, notional: Money) -> Money:
    """Return the commission for one fill notional."""
    if not isinstance(notional, Money) or notional.amount < 0:
        raise ValueError("notional must be zero or positive")
    if notional.currency != profile.fixed.currency:
        raise ValueError("notional currency differs from the cost profile")
    threshold = profile.free_threshold.amount
    if threshold > 0 and notional.amount >= threshold:
        return Money(Decimal(0), notional.currency)
    raw = profile.fixed.amount + notional.amount * profile.percent
    fee = raw if raw > profile.minimum.amount else profile.minimum.amount
    if profile.maximum is not None and fee > profile.maximum.amount:
        fee = profile.maximum.amount
    return Money(fee, notional.currency)


def zero_costs(currency: str) -> CostProfile:
    """No commission, spread, or slippage."""
    zero = Money.of(0, currency)
    return CostProfile(
        fixed=zero,
        percent=Decimal(0),
        minimum=zero,
        maximum=None,
        free_threshold=zero,
        spread=Decimal(0),
        slippage=Decimal(0),
    )


def trade_republic(currency: str) -> CostProfile:
    """Trade Republic stock and ETF order, automatic best-price route.

    The published charge is a flat 1.00 foreign-cost allowance and no
    percent commission. The 0.05 percent spread and 0.05 percent slippage
    are a liquid-name research cushion, not a measured exchange spread.
    Exchange-venue fees and taxes are not included. Choosing a venue
    yourself is a flat 2.00 and can be set through ``fixed``.
    """
    one = Money.of("1", currency)
    zero = Money.of(0, currency)
    return CostProfile(
        fixed=one,
        percent=Decimal(0),
        minimum=one,
        maximum=None,
        free_threshold=zero,
        spread=Decimal("0.0005"),
        slippage=Decimal("0.0005"),
    )


def ing(currency: str) -> CostProfile:
    """ING Direkt-Depot securities order.

    The published commission is 4.90 plus 0.25 percent of notional, capped
    at 69.90. Venue fees, which ING adds at some exchanges, are not included.
    Spread and slippage use the same liquid-name cushion as the other profile.
    """
    zero = Money.of(0, currency)
    return CostProfile(
        fixed=Money.of("4.90", currency),
        percent=Decimal("0.0025"),
        minimum=Money.of("4.90", currency),
        maximum=Money.of("69.90", currency),
        free_threshold=zero,
        spread=Decimal("0.0005"),
        slippage=Decimal("0.0005"),
    )


def _non_negative_money(value: Money, label: str) -> Money:
    if not isinstance(value, Money):
        raise TypeError(f"{label} must be Money")
    if value.amount < 0:
        raise ValueError(f"{label} cannot be negative")
    return value


def _rate(value: object, label: str) -> Decimal:
    parsed = to_decimal(value)
    if parsed < 0:
        raise ValueError(f"{label} cannot be negative")
    return parsed
