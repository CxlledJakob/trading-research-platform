"""Position view and trades as position cycles."""

from datetime import datetime, timezone
from decimal import Decimal

from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import Decision, run_backtest
from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.orders import OrderRole
from app.domain.performance.report import build_report
from app.domain.portfolio.account import apply_fill, open_account
from app.domain.portfolio.position import position
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.portfolio.trades import build_trades
from app.domain.quantity import Quantity

_ASSET = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="Siemens",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)


def _bar(day: int, open_: str, high: str, low: str, close: str) -> Bar:
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2024, 1, day, tzinfo=timezone.utc),
        open=Money.of(open_, "EUR"),
        high=Money.of(high, "EUR"),
        low=Money.of(low, "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="yfinance",
    )


def _flat(day: int, price: str) -> Bar:
    return _bar(day, price, price, price, price)


def _units(quantity: str = "1") -> Sizing:
    return Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of(quantity))


class _Script:
    def __init__(self, decisions: dict[int, Decision]) -> None:
        self._decisions = decisions

    def decide(self, context) -> Decision:
        return self._decisions.get(len(context.daily), Decision())


def _costs(fee: str = "0") -> CostProfile:
    zero = Money.of(0, "EUR")
    return CostProfile(
        fixed=Money.of(fee, "EUR"),
        percent=Decimal(0),
        minimum=zero,
        maximum=None,
        free_threshold=zero,
        spread=Decimal(0),
        slippage=Decimal(0),
    )


def _run(daily, decisions, fee: str = "0"):
    return run_backtest(
        _ASSET,
        daily,
        _Script(decisions),
        _costs(fee),
        strategy_version="test",
        run_id="run-test",
    )


def test_a_cycle_collects_pyramid_buys_and_partial_sells() -> None:
    daily = [
        _flat(1, "100"),
        _flat(2, "100"),
        _flat(3, "110"),
        _flat(4, "120"),
        _flat(5, "130"),
        _flat(6, "120"),
        _flat(7, "125"),
    ]
    result = _run(
        daily,
        {
            1: Decision(enter=_units()),
            2: Decision(enter=_units()),
            3: Decision(exit_quantity=Quantity.of("1")),
            4: Decision(exit_all=True),
            5: Decision(enter=_units("3")),
        },
        fee="1",
    )

    report = build_report(result, daily)
    first, second = report.trades

    assert first.trade_id == "t-1"
    assert first.entry_fill_ids == ("f-1", "f-2")
    assert first.exit_fill_ids == ("f-3", "f-4")
    assert first.quantity == Quantity.of("2")
    assert first.average_entry == Money.of("105", "EUR")
    assert first.average_exit == Money.of("125", "EUR")
    assert first.gross_pnl == Money.of("40", "EUR")
    assert first.fees == Money.of("4", "EUR")
    assert first.net_pnl == Money.of("36", "EUR")
    assert first.exit_role is OrderRole.EXIT
    assert second.exit_role is OrderRole.END
    assert second.closed
    journal_net = sum((entry.net_pnl.amount for entry in report.journal), Decimal(0))
    trade_net = sum((trade.net_pnl.amount for trade in report.trades), Decimal(0))
    assert trade_net == journal_net
    assert report.metrics.trades == len(report.journal) == 3


def test_excursions_stop_at_the_exit_price() -> None:
    daily = [
        _flat(1, "100"),
        _bar(2, "100", "110", "95", "100"),
        _bar(3, "100", "120", "90", "100"),
        _bar(4, "105", "130", "80", "105"),
        _flat(5, "105"),
    ]
    result = _run(daily, {1: Decision(enter=_units()), 3: Decision(exit_all=True)})

    (trade,) = build_trades(result.fills, daily)

    assert trade.mfe == Money.of("20", "EUR")
    assert trade.mae == Money.of("10", "EUR")
    assert trade.net_pnl == Money.of("5", "EUR")


def test_an_open_cycle_has_no_exit_and_no_result() -> None:
    daily = [_flat(1, "100"), _bar(2, "100", "104", "97", "102"), _flat(3, "102")]
    result = _run(daily, {1: Decision(enter=_units())})

    (trade,) = build_trades(result.fills[:1], daily)

    assert not trade.closed
    assert trade.duration is None
    assert trade.net_pnl is None
    assert trade.exit_fill_ids == ()
    assert trade.mfe == Money.of("4", "EUR")
    assert trade.mae == Money.of("3", "EUR")


def test_the_position_view_reads_the_open_lots() -> None:
    daily = [_flat(1, "100"), _flat(2, "100"), _flat(3, "110"), _flat(4, "110")]
    result = _run(daily, {1: Decision(enter=_units()), 2: Decision(enter=_units())})
    account = open_account("EUR", timestamp=daily[0].timestamp)
    for fill in result.fills[:2]:
        account = apply_fill(account, fill)

    held = position(account, _ASSET.asset_id, Money.of("120", "EUR"))

    assert held.is_open
    assert held.quantity == Quantity.of("2")
    assert held.average_price == Money.of("105", "EUR")
    assert held.cost == Money.of("210", "EUR")
    assert held.unrealized == Money.of("30", "EUR")
    assert held.realized == Money.of("0", "EUR")
    assert not position(result.account, _ASSET.asset_id).is_open
