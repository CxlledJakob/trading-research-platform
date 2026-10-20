"""Order tickets recorded by the execution core."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import Decision, Protection, run_backtest
from app.domain.backtesting.core import NO_POSITION, OCO, RUN_ENDED
from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.orders import OrderRole, OrderStatus, OrderTicket, Side
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.quantity import Quantity

_ASSET = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="Siemens",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)


def _day(day: int) -> datetime:
    return datetime(2024, 1, day, tzinfo=timezone.utc)


def _bar(day: int, open_: str, high: str, low: str, close: str) -> Bar:
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=_day(day),
        open=Money.of(open_, "EUR"),
        high=Money.of(high, "EUR"),
        low=Money.of(low, "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="yfinance",
    )


def _flat(day: int, price: str = "100") -> Bar:
    return _bar(day, price, price, price, price)


def _units(quantity: str = "1") -> Sizing:
    return Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of(quantity))


class _Script:
    def __init__(self, decisions: dict[int, Decision]) -> None:
        self._decisions = decisions

    def decide(self, context) -> Decision:
        return self._decisions.get(len(context.daily), Decision())


def _zero() -> CostProfile:
    zero = Money.of(0, "EUR")
    return CostProfile(
        fixed=zero,
        percent=Decimal(0),
        minimum=zero,
        maximum=None,
        free_threshold=zero,
        spread=Decimal(0),
        slippage=Decimal(0),
    )


def _run(daily, decisions):
    return run_backtest(
        _ASSET,
        daily,
        _Script(decisions),
        _zero(),
        strategy_version="test",
        run_id="run-test",
    )


def _roles(result):
    return [(ticket.role, ticket.status) for ticket in result.orders]


def test_a_target_fill_cancels_the_stop_of_the_same_group() -> None:
    protected = Protection(stop=Money.of("90", "EUR"), target=Money.of("110", "EUR"))
    result = _run(
        [
            _flat(1),
            _bar(2, "100", "105", "99", "100"),
            _bar(3, "100", "111", "99", "110"),
            _flat(4, "110"),
        ],
        {1: Decision(enter=_units(), protection=protected)},
    )

    assert _roles(result) == [
        (OrderRole.ENTRY, OrderStatus.FILLED),
        (OrderRole.STOP, OrderStatus.CANCELLED),
        (OrderRole.TARGET, OrderStatus.FILLED),
    ]
    entry, stop, target = result.orders
    assert {ticket.group_id for ticket in result.orders} == {"g-1"}
    assert stop.reason == OCO
    assert stop.closed_at == _day(3)
    assert target.fill_ids == (result.fills[1].fill_id,)
    assert entry.fill_ids == (result.fills[0].fill_id,)
    assert entry.created_at == _day(1)
    assert entry.closed_at == _day(2)
    assert all(fill.order.order_id for fill in result.fills)
    assert result.closed_at_end is False


def test_a_trail_amends_the_working_stop_until_it_fills() -> None:
    result = _run(
        [
            _flat(1),
            _bar(2, "100", "104", "98", "103"),
            _bar(3, "103", "108", "100", "106"),
            _bar(4, "102", "102", "101", "101"),
            _flat(5, "101"),
        ],
        {1: Decision(enter=_units(), protection=Protection(trail=Decimal("5")))},
    )

    stop = result.orders[1]
    assert stop.role is OrderRole.STOP
    assert stop.status is OrderStatus.FILLED
    assert stop.amendments == 2
    assert stop.price == Money.of("103", "EUR")
    assert result.fills[1].price.amount == Decimal("103")


def test_a_rejected_entry_keeps_its_reason_and_opens_no_protection() -> None:
    result = _run(
        [_flat(1), _flat(2), _flat(3)],
        {
            1: Decision(
                enter=_units("1000000000"),
                protection=Protection(stop=Money.of("90", "EUR")),
            )
        },
    )

    assert _roles(result) == [(OrderRole.ENTRY, OrderStatus.REJECTED)]
    assert result.orders[0].reason == result.rejections[0]
    assert result.fills == ()


def test_an_exit_without_a_position_is_cancelled() -> None:
    result = _run([_flat(1), _flat(2), _flat(3)], {1: Decision(exit_all=True)})

    assert _roles(result) == [(OrderRole.EXIT, OrderStatus.CANCELLED)]
    assert result.orders[0].reason == NO_POSITION
    assert result.rejections == ()


def test_each_position_cycle_gets_its_own_group() -> None:
    result = _run(
        [_flat(day) for day in range(1, 6)],
        {
            1: Decision(enter=_units()),
            2: Decision(exit_all=True),
            3: Decision(enter=_units()),
        },
    )

    assert [(ticket.role, ticket.group_id) for ticket in result.orders] == [
        (OrderRole.ENTRY, "g-1"),
        (OrderRole.EXIT, "g-1"),
        (OrderRole.ENTRY, "g-2"),
        (OrderRole.END, "g-2"),
    ]
    assert all(ticket.status is OrderStatus.FILLED for ticket in result.orders)


def test_the_end_of_the_run_cancels_the_working_protection() -> None:
    result = _run(
        [_flat(1), _flat(2), _flat(3)],
        {
            1: Decision(
                enter=_units(), protection=Protection(stop=Money.of("90", "EUR"))
            )
        },
    )

    assert _roles(result) == [
        (OrderRole.ENTRY, OrderStatus.FILLED),
        (OrderRole.STOP, OrderStatus.CANCELLED),
        (OrderRole.END, OrderStatus.FILLED),
    ]
    assert result.orders[1].reason == RUN_ENDED
    assert result.orders[2].side is Side.SELL
    assert not any(ticket.is_working for ticket in result.orders)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"reason": "early"}, "working"),
        ({"status": OrderStatus.FILLED, "closed_at": _day(2)}, "fill"),
        ({"status": OrderStatus.CANCELLED, "closed_at": _day(2)}, "reason"),
        (
            {"status": OrderStatus.REJECTED, "closed_at": _day(1), "reason": "x"},
            "before",
        ),
    ],
)
def test_a_ticket_keeps_its_status_consistent(changes, message) -> None:
    base = {
        "order_id": "o-1",
        "group_id": "g-1",
        "asset_id": _ASSET.asset_id,
        "side": Side.BUY,
        "role": OrderRole.ENTRY,
        "created_at": _day(2),
    }

    with pytest.raises(ValueError, match=message):
        OrderTicket(**(base | changes))


def test_identifiers_repeat_for_the_same_inputs() -> None:
    daily = [_flat(day) for day in range(1, 6)]
    decisions = {
        1: Decision(enter=_units()),
        2: Decision(exit_all=True),
        3: Decision(enter=_units()),
    }

    first = _run(daily, decisions)
    second = _run(daily, decisions)

    assert first.orders == second.orders
    assert [fill.fill_id for fill in first.fills] == ["f-1", "f-2", "f-3", "f-4"]
    assert [fill.fill_id for fill in first.fills] == [
        fill.fill_id for fill in second.fills
    ]
