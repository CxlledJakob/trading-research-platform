"""Manual euro books and a fixed euro rate."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.ids import AssetId
from app.domain.money import Money
from app.domain.orders.model import Side
from app.domain.portfolio.fx import to_eur
from app.domain.portfolio.manual import apply_trade, mark_position, open_book
from app.domain.quantity import Quantity

_WHEN = datetime(2026, 10, 17, tzinfo=timezone.utc)
_EUR = AssetId.parse("asset-demo")
_USD = AssetId.parse("asset-usd")


def test_euro_buy_and_sell_keep_fifo_profit_in_euro() -> None:
    book = open_book("portfolio")
    bought = apply_trade(
        book,
        trade_id="trade-1",
        asset_id=_EUR,
        side=Side.BUY,
        quantity=Quantity.of("2"),
        price=Money.of("100", "EUR"),
        fee=Money.of("1", "EUR"),
        rate=Decimal(1),
        traded_at=_WHEN,
    )
    sold = apply_trade(
        bought,
        trade_id="trade-2",
        asset_id=_EUR,
        side=Side.SELL,
        quantity=Quantity.of("1"),
        price=Money.of("110", "EUR"),
        fee=Money.of("1", "EUR"),
        rate=Decimal(1),
        traded_at=_WHEN,
    )

    assert bought.cash == Money.of("9799", "EUR")
    assert sold.cash == Money.of("9908", "EUR")
    assert sold.trades[1].realized == Money.of("9", "EUR")
    assert sold.lots[0].quantity == Quantity.of("1")
    assert sold.lots[0].price == Money.of("100", "EUR")


def test_foreign_buy_converts_at_the_current_rate() -> None:
    book = apply_trade(
        open_book("paper"),
        trade_id="trade-1",
        asset_id=_USD,
        side=Side.BUY,
        quantity=Quantity.of("2"),
        price=Money.of("100", "USD"),
        fee=Money.of("0", "EUR"),
        rate=Decimal("0.5"),
        traded_at=_WHEN,
    )
    marked = mark_position(book.lots, _USD, Money.of("110", "USD"), Decimal("0.8"))

    assert book.cash == Money.of("9900", "EUR")
    assert marked.value == Money.of("220", "USD")
    assert marked.value_eur == Money.of("176", "EUR")
    assert marked.unrealized_eur == Money.of("16", "EUR")


def test_missing_rate_and_euro_rate_are_explicit() -> None:
    with pytest.raises(ValueError, match="missing euro rate"):
        to_eur(Money.of("10", "USD"), {})
    assert to_eur(Money.of("10", "EUR"), {}) == Money.of("10", "EUR")


def test_sell_cannot_exceed_the_position_or_the_cash() -> None:
    book = open_book("portfolio")
    with pytest.raises(ValueError, match="open position"):
        apply_trade(
            book,
            trade_id="trade-1",
            asset_id=_EUR,
            side=Side.SELL,
            quantity=Quantity.of("1"),
            price=Money.of("10", "EUR"),
            fee=Money.of("0", "EUR"),
            rate=Decimal(1),
            traded_at=_WHEN,
        )
    spent = apply_trade(
        book,
        trade_id="trade-1",
        asset_id=_EUR,
        side=Side.BUY,
        quantity=Quantity.of("1"),
        price=Money.of("10000", "EUR"),
        fee=Money.of("0", "EUR"),
        rate=Decimal(1),
        traded_at=_WHEN,
    )
    with pytest.raises(ValueError, match="insufficient cash"):
        apply_trade(
            spent,
            trade_id="trade-2",
            asset_id=_EUR,
            side=Side.SELL,
            quantity=Quantity.of("1"),
            price=Money.of("1", "EUR"),
            fee=Money.of("2", "EUR"),
            rate=Decimal(1),
            traded_at=_WHEN,
        )


def test_books_do_not_share_cash() -> None:
    portfolio = apply_trade(
        open_book("portfolio"),
        trade_id="trade-1",
        asset_id=_EUR,
        side=Side.BUY,
        quantity=Quantity.of("1"),
        price=Money.of("100", "EUR"),
        fee=Money.of("0", "EUR"),
        rate=Decimal(1),
        traded_at=_WHEN,
    )

    assert portfolio.cash == Money.of("9900", "EUR")
    assert open_book("paper").cash == Money.of("10000", "EUR")
