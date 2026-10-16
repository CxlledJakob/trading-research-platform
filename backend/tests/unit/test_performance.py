"""Equity, drawdown, journal, and CSV export from a finished run."""

import csv
from datetime import datetime, timezone
from decimal import Decimal

from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import Decision, run_backtest
from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.performance import build_report, write_csvs
from app.domain.portfolio.sizing import Sizing, SizingMethod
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
        source="synthetic",
    )


def _costs(fixed: str = "0") -> CostProfile:
    fee = Money.of(fixed, "EUR")
    zero = Money.of(0, "EUR")
    return CostProfile(
        fixed=fee,
        percent=Decimal(0),
        minimum=fee,
        maximum=None,
        free_threshold=zero,
        spread=Decimal(0),
        slippage=Decimal(0),
    )


class _Script:
    def __init__(self, decisions: dict[int, Decision]) -> None:
        self._decisions = decisions

    def decide(self, context) -> Decision:
        return self._decisions.get(len(context.daily), Decision())


def _units(quantity: str) -> Sizing:
    return Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of(quantity))


def test_drawdown_uses_the_running_peak() -> None:
    daily = [
        _bar(1, "100", "100", "100", "100"),
        _bar(2, "100", "200", "100", "200"),
        _bar(3, "50", "50", "50", "50"),
    ]
    result = run_backtest(
        _ASSET,
        daily,
        _Script({1: Decision(enter=_units("1")), 2: Decision(exit_all=True)}),
        _costs(),
        strategy_version="drawdown",
        run_id="run-drawdown",
    )
    report = build_report(result, daily)

    assert [point.equity.amount for point in report.equity] == [
        Decimal(10000),
        Decimal(10100),
        Decimal(9950),
    ]
    assert report.metrics.max_drawdown.amount == Decimal(150)
    assert report.metrics.max_drawdown_fraction == Decimal(150) / Decimal(10100)
    assert report.metrics.net_profit.amount == Decimal(-50)
    assert report.metrics.trades == 1
    assert report.metrics.losses == 1
    assert report.metrics.profit_factor == Decimal(0)
    assert report.journal[0].gross_pnl.amount == Decimal(-50)


def test_journal_splits_fees_across_fifo_lots_and_csv_keeps_them(tmp_path) -> None:
    daily = [
        _bar(1, "100", "100", "100", "100"),
        _bar(2, "100", "100", "100", "100"),
        _bar(3, "110", "110", "110", "110"),
        _bar(4, "90", "90", "90", "90"),
    ]
    result = run_backtest(
        _ASSET,
        daily,
        _Script(
            {
                1: Decision(enter=_units("2")),
                2: Decision(exit_quantity=Quantity.of("1")),
                3: Decision(exit_all=True),
            }
        ),
        _costs("1"),
        strategy_version="fees",
        run_id="run-fees",
    )
    report = build_report(result, daily)
    exported = write_csvs(result, report, tmp_path)

    assert [entry.net_pnl.amount for entry in report.journal] == [
        Decimal("8.5"),
        Decimal("-11.5"),
    ]
    assert report.metrics.wins == 1
    assert report.metrics.losses == 1
    assert report.metrics.profit_factor == Decimal("8.5") / Decimal("11.5")
    assert report.metrics.ending.amount == Decimal(9997)
    with exported.summary.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    values = dict(zip(header, rows[1], strict=True))
    assert values["net_profit"] == "-3"
    assert values["strategy_version"] == "fees"
    assert values["source"] == "synthetic"
    with exported.journal.open(encoding="utf-8", newline="") as handle:
        journal = list(csv.reader(handle))
    assert journal[1][5] == "partial"
    assert journal[2][5] == "exit"
    assert len(list(exported.equity.open(encoding="utf-8"))) == 5
