"""Run sizer, cost split per fill, and the cost summary."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import Decision, Protection, run_backtest
from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.orders import OrderStatus
from app.domain.performance.report import build_report
from app.domain.portfolio.sizer import Sizer
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.quantity import Quantity

_ASSET = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="Siemens",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)


def _flat(day: int, price: str = "100") -> Bar:
    value = Money.of(price, "EUR")
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2024, 1, day, tzinfo=timezone.utc),
        open=value,
        high=value,
        low=value,
        close=value,
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="yfinance",
    )


class _Script:
    def __init__(self, decisions: dict[int, Decision]) -> None:
        self._decisions = decisions

    def decide(self, context) -> Decision:
        return self._decisions.get(len(context.daily), Decision())


def _costs(fee: str = "0", spread: str = "0", slippage: str = "0") -> CostProfile:
    zero = Money.of(0, "EUR")
    return CostProfile(
        fixed=Money.of(fee, "EUR"),
        percent=Decimal(0),
        minimum=zero,
        maximum=None,
        free_threshold=zero,
        spread=Decimal(spread),
        slippage=Decimal(slippage),
    )


def _run(decisions, *, sizer=None, costs=None, days=3):
    return run_backtest(
        _ASSET,
        [_flat(day) for day in range(1, days + 1)],
        _Script(decisions),
        costs if costs is not None else _costs(),
        strategy_version="test",
        run_id="run-test",
        sizer=sizer,
    )


def _risk() -> Sizer:
    return Sizer(SizingMethod.RISK_PERCENT, compounding=False, percent=Decimal("0.01"))


def test_a_buy_without_size_uses_the_run_sizer() -> None:
    sizer = Sizer(SizingMethod.FIXED_UNITS, units=Quantity.of("3"))
    result = _run({1: Decision(buy=True)}, sizer=sizer)

    assert result.fills[0].order.intent.quantity == Quantity.of("3")
    assert result.orders[0].quantity == Quantity.of("3")
    assert result.sizing_methods == ("fixed_units",)


def test_a_size_from_the_strategy_takes_precedence() -> None:
    sizer = Sizer(SizingMethod.FIXED_UNITS, units=Quantity.of("3"))
    own = Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of("2"))
    result = _run({1: Decision(enter=own, buy=True)}, sizer=sizer)

    assert result.fills[0].order.intent.quantity == Quantity.of("2")


def test_risk_percent_takes_the_stop_of_the_buy_protection() -> None:
    stop = Protection(stop=Money.of("95", "EUR"))
    result = _run({1: Decision(buy=True, protection=stop)}, sizer=_risk())

    assert result.fills[0].order.intent.quantity == Quantity.of("20")


def test_risk_percent_with_only_a_trail_uses_the_trail_stop_at_the_open() -> None:
    trail = Protection(trail=Decimal("4"))
    result = _run({1: Decision(buy=True, protection=trail)}, sizer=_risk())

    assert result.fills[0].order.intent.quantity == Quantity.of("25")


def test_risk_percent_with_a_waiting_protection_uses_its_stop() -> None:
    result = _run(
        {
            1: Decision(protection=Protection(stop=Money.of("90", "EUR"))),
            2: Decision(buy=True),
        },
        sizer=_risk(),
        days=4,
    )

    assert result.fills[0].order.intent.quantity == Quantity.of("10")


def test_risk_percent_without_a_stop_rejects_the_buy() -> None:
    result = _run({1: Decision(buy=True)}, sizer=_risk())

    assert result.fills == ()
    assert result.orders[0].status is OrderStatus.REJECTED
    assert result.orders[0].reason == "risk sizing requires a stop"


def test_a_buy_without_size_and_without_sizer_is_rejected() -> None:
    result = _run({1: Decision(buy=True)})

    assert result.fills == ()
    assert result.rejections == ("buy without a size needs a run sizer",)
    assert result.sizing_methods == ()


def test_a_sizer_validates_like_v1_sizing_without_a_stop() -> None:
    with pytest.raises(ValueError, match="fixed units"):
        Sizer(SizingMethod.FIXED_UNITS)
    with pytest.raises(ValueError, match="100 percent"):
        Sizer(SizingMethod.ACCOUNT_PERCENT, percent=Decimal("1.5"))
    with pytest.raises(ValueError, match="positive"):
        Sizer(SizingMethod.RISK_PERCENT, percent=Decimal(0))
    assert _risk().instruction(Money.of("90", "EUR")).stop == Money.of("90", "EUR")


def test_each_fill_splits_its_costs_and_the_report_sums_them() -> None:
    costs = _costs(fee="1", spread="0.002", slippage="0.001")
    units = Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of("10"))
    result = _run({1: Decision(enter=units)}, costs=costs)
    buy, end = result.fills

    assert buy.price == Money.of("100.3", "EUR")
    assert buy.spread == Money.of("2", "EUR")
    assert buy.slippage == Money.of("1", "EUR")
    assert buy.fee == Money.of("1", "EUR")
    assert end.price == Money.of("99.7", "EUR")
    assert end.spread == Money.of("2", "EUR")

    report = build_report(result, [_flat(day) for day in range(1, 4)])

    assert report.costs is not None
    assert report.costs.commission == Money.of("2", "EUR")
    assert report.costs.spread == Money.of("4", "EUR")
    assert report.costs.slippage == Money.of("2", "EUR")
    assert report.costs.total == Money.of("8", "EUR")
    assert report.metrics.net_profit == Money.of("-8", "EUR")
