"""Non-negative instrument quantity.

V1 has no short positions. A quantity is a size, not a signed position.
Buy and sell are order sides and arrive with the order model.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.domain.decimals import to_decimal


@dataclass(frozen=True, slots=True)
class Quantity:
    """Exact size of an instrument, including fractional crypto sizes."""

    amount: Decimal

    def __post_init__(self) -> None:
        parsed = to_decimal(self.amount)
        if parsed < 0:
            raise ValueError("quantity cannot be negative")
        object.__setattr__(self, "amount", parsed)

    @classmethod
    def of(cls, amount: Decimal | int | str) -> Quantity:
        return cls(to_decimal(amount))

    def add(self, other: Quantity) -> Quantity:
        return Quantity(self.amount + other.amount)

    def subtract(self, other: Quantity) -> Quantity:
        return Quantity(self.amount - other.amount)

    def multiply(self, factor: Decimal | int | str) -> Quantity:
        parsed = to_decimal(factor)
        if parsed < 0:
            raise ValueError("quantity factor cannot be negative")
        return Quantity(self.amount * parsed)
