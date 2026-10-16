"""FIFO lots, cash, and the four V1 sizing methods."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.execution import execute, trade_republic, zero_costs
from app.domain.ids import AssetId
from app.domain.money import Money
from app.domain.orders import OrderIntent, OrderRole, Side
from app.domain.portfolio import (
    Sizing,
    SizingMethod,
    apply_fill,
    equity,
    open_account,
    order_quantity,
    position_quantity,
    unrealized,
)
from app.domain.quantity import Quantity

_WHEN = datetime(2026, 10, 16, 13, 30, tzinfo=timezone.utc)
_APPLE = AssetId.parse("asset-aapl")
_SIEMENS = AssetId.parse("asset-sie")


def _account(capital: str = "10000"):
    return open_account(
        "EUR",
        timestamp=_WHEN,
        capital=Money.of(capital, "EUR"),
    )


def _fill(
    asset: AssetId,
    side: Side,
    quantity: str,
    price: str,
    role: OrderRole = OrderRole.ENTRY,
    *,
    day: int = 16,
):
    profile = zero_costs("EUR")
    moment = datetime(2026, 10, day, 13, 30, tzinfo=timezone.utc)
    intent = OrderIntent(
        asset,
        side,
        role,
        Quantity.of(quantity),
        None
        if role in {OrderRole.ENTRY, OrderRole.EXIT, OrderRole.PARTIAL}
        else Money.of(price, "EUR"),
    )
    if role in {OrderRole.STOP, OrderRole.TRAILING, OrderRole.TARGET}:
        return execute(intent, profile, timestamp=moment)
    if role is OrderRole.END:
        return execute(intent, profile, close=Money.of(price, "EUR"), timestamp=moment)
    return execute(intent, profile, open=Money.of(price, "EUR"), timestamp=moment)


def test_buy_and_sell_realize_the_price_difference_and_keep_fees_in_cash() -> None:
    bought = apply_fill(
        _account(),
        _fill(_SIEMENS, Side.BUY, "10", "100"),
    )
    sold = apply_fill(
        bought,
        _fill(_SIEMENS, Side.SELL, "10", "110", OrderRole.EXIT, day=17),
    )

    assert bought.cash.amount == Decimal(9000)
    assert sold.realized.amount == Decimal(100)
    assert sold.fees.amount == Decimal(0)
    assert sold.cash.amount == Decimal(10100)
    assert position_quantity(sold, _SIEMENS).amount == Decimal(0)
    assert equity(sold, {}) == sold.cash
    assert [entry.label for entry in sold.ledger] == ["opening", "entry", "exit"]


def test_fifo_closes_the_oldest_lot_and_keeps_the_remainder() -> None:
    account = apply_fill(_account(), _fill(_SIEMENS, Side.BUY, "10", "100"))
    account = apply_fill(account, _fill(_SIEMENS, Side.BUY, "5", "120", day=17))
    sold = apply_fill(
        account,
        _fill(_SIEMENS, Side.SELL, "12", "130", OrderRole.PARTIAL, day=18),
    )

    assert sold.realized.amount == Decimal(320)
    assert position_quantity(sold, _SIEMENS).amount == Decimal(3)
    assert sold.lots[0].price.amount == Decimal(120)
    assert unrealized(sold, {_SIEMENS: Money.of("130", "EUR")}).amount == Decimal(30)
    assert equity(sold, {_SIEMENS: Money.of("130", "EUR")}).amount == Decimal(10350)


def test_each_asset_has_its_own_fifo_queue() -> None:
    account = apply_fill(_account(), _fill(_SIEMENS, Side.BUY, "1", "10"))
    account = apply_fill(account, _fill(_APPLE, Side.BUY, "1", "20", day=17))
    account = apply_fill(account, _fill(_SIEMENS, Side.BUY, "1", "30", day=18))
    sold = apply_fill(
        account,
        _fill(_SIEMENS, Side.SELL, "1", "40", OrderRole.EXIT, day=19),
    )

    assert sold.realized.amount == Decimal(30)
    assert sold.lots[0].asset_id == _APPLE
    assert sold.lots[1].price.amount == Decimal(30)


def test_a_fee_reduces_cash_without_changing_the_lot_price() -> None:
    profile = trade_republic("EUR")
    intent = OrderIntent(_SIEMENS, Side.BUY, OrderRole.ENTRY, Quantity.of("10"))
    fill = execute(intent, profile, open=Money.of("100", "EUR"), timestamp=_WHEN)
    bought = apply_fill(_account(), fill)

    assert fill.price.amount == Decimal("100.1")
    assert bought.lots[0].price.amount == Decimal("100.1")
    assert bought.fees.amount == Decimal(1)
    assert bought.cash.amount == Decimal("8998")
    assert bought.realized.amount == Decimal(0)


def test_sell_beyond_the_position_and_an_unaffordable_buy_do_nothing() -> None:
    account = apply_fill(_account(), _fill(_SIEMENS, Side.BUY, "1", "10"))
    with pytest.raises(ValueError, match="exceeds the open position"):
        apply_fill(account, _fill(_SIEMENS, Side.SELL, "2", "11", OrderRole.EXIT))
    with pytest.raises(ValueError, match="insufficient cash"):
        apply_fill(account, _fill(_SIEMENS, Side.BUY, "1000", "100"))
    with pytest.raises(ValueError, match="currency"):
        apply_fill(account, _fill_usd())

    assert account.cash.amount == Decimal(9990)
    assert len(account.lots) == 1


def test_fixed_units_amount_and_account_percent() -> None:
    account = _account()
    price = Money.of("100", "EUR")
    profile = zero_costs("EUR")

    units = order_quantity(
        account,
        Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of("4")),
        price=price,
        profile=profile,
    )
    amount = order_quantity(
        account,
        Sizing(SizingMethod.FIXED_AMOUNT, amount=Money.of("250", "EUR")),
        price=price,
        profile=profile,
    )
    percent = order_quantity(
        account,
        Sizing(SizingMethod.ACCOUNT_PERCENT, percent=Decimal("0.10")),
        price=price,
        profile=profile,
    )

    assert units.amount == Decimal(4)
    assert amount.amount == Decimal("2.5")
    assert percent.amount == Decimal(10)


def test_account_percent_reserves_the_fee_and_caps_at_cash() -> None:
    account = _account()
    quantity = order_quantity(
        account,
        Sizing(SizingMethod.ACCOUNT_PERCENT, percent=Decimal("0.10")),
        price=Money.of("100", "EUR"),
        profile=trade_republic("EUR"),
    )
    fill_price = Decimal("100.1")
    notional = quantity.amount * fill_price

    assert notional + Decimal(1) == Decimal(1000)


def test_compounding_uses_equity_and_can_be_turned_off() -> None:
    account = apply_fill(_account(), _fill(_SIEMENS, Side.BUY, "10", "100"))
    account = apply_fill(
        account, _fill(_SIEMENS, Side.SELL, "10", "150", OrderRole.EXIT, day=17)
    )
    marks = {}
    off = order_quantity(
        account,
        Sizing(
            SizingMethod.ACCOUNT_PERCENT,
            compounding=False,
            percent=Decimal("0.10"),
        ),
        price=Money.of("100", "EUR"),
        profile=zero_costs("EUR"),
        marks=marks,
    )
    on = order_quantity(
        account,
        Sizing(SizingMethod.ACCOUNT_PERCENT, percent=Decimal("0.10")),
        price=Money.of("100", "EUR"),
        profile=zero_costs("EUR"),
        marks=marks,
    )

    assert account.cash.amount == Decimal(10500)
    assert off.amount == Decimal(10)
    assert on.amount == Decimal("10.5")


def test_risk_percent_uses_the_stop_distance_and_refuses_without_one() -> None:
    account = _account()
    quantity = order_quantity(
        account,
        Sizing(
            SizingMethod.RISK_PERCENT,
            percent=Decimal("0.01"),
            stop=Money.of("90", "EUR"),
        ),
        price=Money.of("100", "EUR"),
        profile=zero_costs("EUR"),
    )

    assert quantity.amount == Decimal(10)
    with pytest.raises(ValueError, match="requires a stop"):
        Sizing(SizingMethod.RISK_PERCENT, percent=Decimal("0.01"))
    with pytest.raises(ValueError, match="below the entry"):
        order_quantity(
            account,
            Sizing(
                SizingMethod.RISK_PERCENT,
                percent=Decimal("0.01"),
                stop=Money.of("100", "EUR"),
            ),
            price=Money.of("100", "EUR"),
            profile=zero_costs("EUR"),
        )


def test_risk_percent_refuses_a_position_the_cash_cannot_pay() -> None:
    account = _account("1000")
    with pytest.raises(ValueError, match="insufficient cash"):
        order_quantity(
            account,
            Sizing(
                SizingMethod.RISK_PERCENT,
                percent=Decimal("0.50"),
                stop=Money.of("99", "EUR"),
            ),
            price=Money.of("100", "EUR"),
            profile=zero_costs("EUR"),
        )


def _fill_usd():
    intent = OrderIntent(_APPLE, Side.BUY, OrderRole.ENTRY, Quantity.of("1"))
    return execute(
        intent,
        zero_costs("USD"),
        open=Money.of("100", "USD"),
        timestamp=_WHEN,
    )
