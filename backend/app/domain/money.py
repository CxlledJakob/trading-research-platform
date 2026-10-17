"""Money in a single currency.

An amount does not convert itself, and two amounts of different currencies
cannot be added. The manual portfolio converts into euro before it changes
cash. A backtest stays in the instrument currency.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from app.domain.decimals import to_decimal

_CURRENCY = re.compile(r"^[A-Z]{3}$")
DEFAULT_SINGLE_ASSET_CAPITAL = Decimal("10000")


@dataclass(frozen=True, slots=True)
class Currency:
    """Three-letter currency code of one instrument."""

    code: str

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or _CURRENCY.fullmatch(self.code) is None:
            raise ValueError("currency must be a three-letter code")

    @classmethod
    def parse(cls, value: str) -> Currency:
        return cls(value.strip().upper())


@dataclass(frozen=True, slots=True)
class Money:
    """An exact amount in one currency."""

    amount: Decimal
    currency: Currency

    def __post_init__(self) -> None:
        if not isinstance(self.currency, Currency):
            raise TypeError("currency must be a Currency")
        object.__setattr__(self, "amount", to_decimal(self.amount))

    @classmethod
    def of(cls, amount: Decimal | int | str, currency: Currency | str) -> Money:
        parsed = (
            currency if isinstance(currency, Currency) else Currency.parse(currency)
        )
        return cls(to_decimal(amount), parsed)

    def add(self, other: Money) -> Money:
        self._require_same_currency(other)
        return Money(self.amount + other.amount, self.currency)

    def subtract(self, other: Money) -> Money:
        self._require_same_currency(other)
        return Money(self.amount - other.amount, self.currency)

    def multiply(self, factor: Decimal | int | str) -> Money:
        return Money(self.amount * to_decimal(factor), self.currency)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        self._require_same_currency(other)
        return self.amount < other.amount

    def __le__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        self._require_same_currency(other)
        return self.amount <= other.amount

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        self._require_same_currency(other)
        return self.amount > other.amount

    def __ge__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        self._require_same_currency(other)
        return self.amount >= other.amount

    def _require_same_currency(self, other: Money) -> None:
        if self.currency != other.currency:
            raise ValueError(
                f"cannot combine {self.currency.code} with {other.currency.code}"
            )


def starting_capital(currency: Currency) -> Money:
    """Return 10000 in the instrument currency.

    A US stock starts at 10000 USD and a German stock at 10000 EUR. The
    amount is not converted.
    """
    return Money(DEFAULT_SINGLE_ASSET_CAPITAL, currency)
