"""A single euro rate per currency.

The rate is how many euro one unit of the currency buys. It has no date.
EUR is always one. A missing rate is an error. The backtest account does
not use this conversion.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from app.domain.money import Currency, Money

EUR = Currency.parse("EUR")


def euro_rate(currency: Currency, rates: Mapping[str, Decimal]) -> Decimal:
    """Return the stored euro rate. EUR is one even when it is not stored."""
    if currency.code == "EUR":
        return Decimal(1)
    try:
        rate = rates[currency.code]
    except KeyError as exc:
        raise ValueError(f"missing euro rate for {currency.code}") from exc
    if not isinstance(rate, Decimal) or isinstance(rate, bool) or rate <= 0:
        raise ValueError("euro rate must be positive")
    return rate


def to_eur(amount: Money, rates: Mapping[str, Decimal]) -> Money:
    """Convert an amount with the stored rate."""
    if not isinstance(amount, Money):
        raise TypeError("amount must be Money")
    return Money((amount.amount * euro_rate(amount.currency, rates)).normalize(), EUR)
