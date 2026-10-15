"""Tests for single-currency money."""

import pytest

from app.domain.money import Currency, Money, starting_capital


def test_starting_capital_uses_the_instrument_currency() -> None:
    usd = starting_capital(Currency.parse("usd"))
    eur = starting_capital(Currency.parse("EUR"))

    assert usd == Money.of(10000, "USD")
    assert eur == Money.of("10000", "EUR")
    assert usd.currency.code == "USD"
    assert eur.currency.code == "EUR"


def test_same_currency_arithmetic_keeps_the_currency() -> None:
    price = Money.of("192.50", "USD")
    fee = Money.of("1.25", "USD")

    assert price.add(fee) == Money.of("193.75", "USD")
    assert price.subtract(fee) == Money.of("191.25", "USD")
    assert price.multiply("2") == Money.of("385.00", "USD")
    assert price > fee


def test_different_currencies_cannot_be_combined() -> None:
    usd = Money.of(10000, "USD")
    eur = Money.of(10000, "EUR")

    with pytest.raises(ValueError, match="cannot combine USD with EUR"):
        usd.add(eur)
    with pytest.raises(ValueError, match="cannot combine USD with EUR"):
        usd < eur


def test_float_amounts_are_rejected() -> None:
    with pytest.raises(TypeError):
        Money.of(10.5, "USD")


def test_currency_must_be_three_letters() -> None:
    with pytest.raises(ValueError):
        Currency.parse("USDT")
    with pytest.raises(ValueError):
        Currency.parse("€")
