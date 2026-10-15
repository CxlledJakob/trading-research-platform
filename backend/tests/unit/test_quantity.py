"""Tests for instrument quantity."""

import pytest

from app.domain.quantity import Quantity


def test_quantity_accepts_fractional_sizes() -> None:
    size = Quantity.of("0.125")

    assert size.add(Quantity.of("0.875")) == Quantity.of(1)
    assert size.multiply(8) == Quantity.of(1)
    assert size.subtract(Quantity.of("0.1")) == Quantity.of("0.025")


def test_quantity_cannot_become_negative() -> None:
    with pytest.raises(ValueError, match="quantity cannot be negative"):
        Quantity.of("-1")
    with pytest.raises(ValueError, match="quantity cannot be negative"):
        Quantity.of(1).subtract(Quantity.of(2))
    with pytest.raises(ValueError, match="quantity factor cannot be negative"):
        Quantity.of(1).multiply("-1")


def test_zero_quantity_is_flat() -> None:
    assert Quantity.of(0).amount == 0


def test_float_quantity_is_rejected() -> None:
    with pytest.raises(TypeError):
        Quantity.of(1.5)
