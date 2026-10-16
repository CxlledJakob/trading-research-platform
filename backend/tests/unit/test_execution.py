"""Orders, commissions, and fill prices on exact decimals."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.execution import (
    CostProfile,
    commission,
    execute,
    ing,
    reference_price,
    trade_republic,
    zero_costs,
)
from app.domain.ids import AssetId
from app.domain.money import Money
from app.domain.orders import OrderIntent, OrderRole, Side
from app.domain.quantity import Quantity

_WHEN = datetime(2026, 10, 16, 13, 30, tzinfo=timezone.utc)


def _intent(
    role: OrderRole = OrderRole.ENTRY,
    side: Side = Side.BUY,
    quantity: str = "10",
    price: str | None = None,
) -> OrderIntent:
    return OrderIntent(
        asset_id=AssetId.parse("asset-sie"),
        side=side,
        role=role,
        quantity=Quantity.of(quantity),
        price=None if price is None else Money.of(price, "EUR"),
    )


def _profile(**overrides: object) -> CostProfile:
    zero = Money.of(0, "EUR")
    values: dict[str, object] = {
        "fixed": Money.of("1", "EUR"),
        "percent": Decimal("0.01"),
        "minimum": Money.of("1", "EUR"),
        "maximum": None,
        "free_threshold": zero,
        "spread": Decimal(0),
        "slippage": Decimal(0),
    }
    values.update(overrides)
    return CostProfile(**values)  # type: ignore[arg-type]


def test_commission_uses_minimum_percent_and_cap() -> None:
    profile = ing("EUR")

    assert commission(profile, Money.of("500", "EUR")).amount == Decimal("6.15")
    assert commission(profile, Money.of("10", "EUR")).amount == Decimal("4.925")
    assert commission(profile, Money.of("50000", "EUR")).amount == Decimal("69.90")


def test_large_notional_waives_the_commission() -> None:
    profile = _profile(free_threshold=Money.of("1000", "EUR"))

    assert commission(profile, Money.of("1000", "EUR")).amount == Decimal(0)
    assert commission(profile, Money.of("999", "EUR")).amount == Decimal("10.99")


def test_zero_threshold_does_not_waive_the_commission() -> None:
    assert commission(_profile(), Money.of("1", "EUR")).amount == Decimal("1.01")


def test_buy_and_sell_move_the_price_against_the_trader() -> None:
    profile = trade_republic("EUR")
    buy = execute(_intent(), profile, open=Money.of("100", "EUR"), timestamp=_WHEN)
    sell = execute(
        _intent(OrderRole.EXIT, Side.SELL),
        profile,
        open=Money.of("100", "EUR"),
        timestamp=_WHEN,
    )

    assert buy.price.amount == Decimal("100.1")
    assert buy.notional.amount == Decimal("1001")
    assert buy.fee.amount == Decimal(1)
    assert buy.cash_delta().amount == Decimal("-1002")
    assert sell.price.amount == Decimal("99.9")
    assert sell.cash_delta().amount == Decimal("998")
    assert buy.order.reference_price.amount == Decimal(100)


def test_stop_fills_at_the_stop_when_the_open_gaps_through() -> None:
    intent = _intent(OrderRole.STOP, Side.SELL, price="90")

    assert reference_price(intent, open=Money.of("80", "EUR")).amount == Decimal(90)
    fill = execute(
        intent,
        zero_costs("EUR"),
        open=Money.of("80", "EUR"),
        timestamp=_WHEN,
    )
    assert fill.price.amount == Decimal(90)
    assert fill.fee.amount == Decimal(0)
    assert fill.order.intent.quantity.amount == Decimal(10)


def test_end_close_and_target_use_their_own_prices() -> None:
    end = execute(
        _intent(OrderRole.END, Side.SELL),
        zero_costs("EUR"),
        close=Money.of("105", "EUR"),
        timestamp=_WHEN,
    )
    target = execute(
        _intent(OrderRole.TARGET, Side.SELL, price="110"),
        zero_costs("EUR"),
        open=Money.of("130", "EUR"),
        timestamp=_WHEN,
    )

    assert end.order.reference_price.amount == Decimal(105)
    assert target.price.amount == Decimal(110)


def test_percent_fee_uses_the_worsened_notional() -> None:
    profile = _profile(percent=Decimal("0.10"), slippage=Decimal("0.10"))
    fill = execute(
        _intent(quantity="1"),
        profile,
        open=Money.of("100", "EUR"),
        timestamp=_WHEN,
    )

    assert fill.price.amount == Decimal(110)
    assert fill.fee.amount == Decimal(12)


def test_order_price_rules_are_rejected() -> None:
    with pytest.raises(ValueError, match="from the bar"):
        _intent(price="10")
    with pytest.raises(ValueError, match="positive"):
        _intent(quantity="0")
    with pytest.raises(ValueError, match="stop or target"):
        _intent(OrderRole.STOP, Side.SELL)
    with pytest.raises(ValueError, match="next open"):
        execute(_intent(), zero_costs("EUR"), timestamp=_WHEN)
    with pytest.raises(ValueError, match="currency"):
        execute(
            _intent(), zero_costs("USD"), open=Money.of("100", "EUR"), timestamp=_WHEN
        )


def test_cost_profile_rejects_inconsistent_settings() -> None:
    with pytest.raises(ValueError, match="below 100 percent"):
        _profile(spread=Decimal("0.6"), slippage=Decimal("0.5"))
    with pytest.raises(ValueError, match="cannot be below"):
        _profile(maximum=Money.of("0.50", "EUR"))
    with pytest.raises(ValueError, match="one currency"):
        _profile(minimum=Money.of("1", "USD"))
