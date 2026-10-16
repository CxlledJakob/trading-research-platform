"""Example strategies on the public decision port."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import run_backtest
from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.orders import OrderRole
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.quantity import Quantity
from app.domain.strategy import ProtectedEntry, SmaCross

_ASSET = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="Siemens",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)


def _flat(
    day: int,
    price: str,
    *,
    open_: str | None = None,
    high: str | None = None,
    low: str | None = None,
) -> Bar:
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2024, 1, day, tzinfo=timezone.utc),
        open=Money.of(open_ or price, "EUR"),
        high=Money.of(high or price, "EUR"),
        low=Money.of(low or price, "EUR"),
        close=Money.of(price, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def _costs() -> CostProfile:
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


def _units(quantity: str = "1") -> Sizing:
    return Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of(quantity))


def test_sma_cross_enters_and_exits_on_the_next_open() -> None:
    strategy = SmaCross(_units(), period=2)
    result = run_backtest(
        _ASSET,
        [
            _flat(1, "10"),
            _flat(2, "10"),
            _flat(3, "14"),
            _flat(4, "8", open_="13", high="14", low="8"),
            _flat(5, "9"),
        ],
        strategy,
        _costs(),
        strategy_version=strategy.version,
        run_id="run-sma",
    )

    assert strategy.version == "sma-cross-2"
    assert result.strategy_version == "sma-cross-2"
    assert [fill.order.intent.role for fill in result.fills] == [
        OrderRole.ENTRY,
        OrderRole.EXIT,
    ]
    assert result.fills[0].price.amount == Decimal(13)
    assert result.fills[1].price.amount == Decimal(9)
    assert result.account.realized.amount == Decimal(-4)


def test_a_longer_average_does_not_reuse_the_shorter_signal() -> None:
    result = run_backtest(
        _ASSET,
        [
            _flat(1, "10"),
            _flat(2, "10"),
            _flat(3, "14"),
            _flat(4, "8"),
            _flat(5, "9"),
        ],
        SmaCross(_units(), period=3),
        _costs(),
        strategy_version="sma-cross-3",
        run_id="run-sma-3",
    )

    assert result.fills == ()


def test_protected_entry_sells_the_target_quantity_and_keeps_the_rest() -> None:
    strategy = ProtectedEntry(
        _units("2"),
        stop=Money.of("90", "EUR"),
        target=Money.of("120", "EUR"),
        target_quantity=Quantity.of("1"),
    )
    result = run_backtest(
        _ASSET,
        [
            _flat(1, "100"),
            _flat(2, "125", open_="100", high="130", low="100"),
        ],
        strategy,
        _costs(),
        strategy_version=strategy.version,
        run_id="run-protected",
    )

    assert [fill.order.intent.role for fill in result.fills] == [
        OrderRole.ENTRY,
        OrderRole.TARGET,
        OrderRole.END,
    ]
    assert result.fills[1].order.intent.quantity.amount == Decimal(1)
    assert result.fills[1].price.amount == Decimal(120)
    assert result.account.realized.amount == Decimal(45)
    assert result.closed_at_end is True


def test_strategy_parameters_reject_a_bad_period() -> None:
    with pytest.raises(ValueError, match="positive integer"):
        SmaCross(_units(), period=0)
