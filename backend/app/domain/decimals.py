"""Exact decimal parsing for monetary amounts and quantities."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation


def to_decimal(value: object) -> Decimal:
    """Parse an exact decimal.

    ``float`` is rejected so binary fractions cannot enter money or quantity.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError("amount must be Decimal, int, or str")
    if isinstance(value, Decimal):
        parsed = value
    elif isinstance(value, int):
        parsed = Decimal(value)
    elif isinstance(value, str):
        try:
            parsed = Decimal(value.strip())
        except InvalidOperation as exc:
            raise ValueError("amount must be a decimal number") from exc
    else:
        raise TypeError("amount must be Decimal, int, or str")
    if not parsed.is_finite():
        raise ValueError("amount must be finite")
    return parsed
