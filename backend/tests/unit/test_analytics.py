"""Run metrics and the Buy & Hold benchmark."""

import math
import statistics
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.domain.analytics import buy_and_hold, compare, days_per_year, run_metrics
from app.domain.analytics.metrics import _cagr, _sharpe, _sortino
from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import Decision, run_backtest
from app.domain.execution.costs import CostProfile, zero_costs
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.performance.report import build_report
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.quantity import Quantity
from app.domain.research.objective import Metric

_ASSET = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="Siemens",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)


def _flat(day: int, price: str) -> Bar:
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


def _metrics(daily, decisions, **options):
    result = run_backtest(
        _ASSET,
        daily,
        _Script(decisions),
        zero_costs("EUR"),
        strategy_version="test",
        run_id="run-test",
    )
    report = build_report(result, daily)
    return run_metrics(result, report, daily, _ASSET.asset_type, **options)


def _one() -> Sizing:
    return Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of("1"))


def test_trade_metrics_use_position_cycles_net_of_fees() -> None:
    daily = [
        _flat(1, "100"),
        _flat(2, "100"),
        _flat(3, "110"),
        _flat(4, "120"),
        _flat(5, "120"),
        _flat(6, "110"),
    ]
    metrics = _metrics(
        daily,
        {
            1: Decision(enter=_one()),
            3: Decision(exit_all=True),
            4: Decision(enter=_one()),
        },
    )

    assert metrics.trade_count == 2
    assert metrics.win_rate == Decimal("0.5")
    assert metrics.profit_factor == Decimal(2)
    assert metrics.expectancy == Decimal(5)
    assert metrics.average_win == Decimal(20)
    assert metrics.average_loss == Decimal(-10)
    assert metrics.holding_time == Decimal("1.5")
    assert metrics.exposure == Decimal(4) / Decimal(6)
    assert metrics.net_profit == Decimal(10)
    assert metrics.total_return == Decimal("0.001")
    assert metrics.values()[Metric.TRADE_COUNT] == Decimal(2)
    assert set(metrics.values()) == set(Metric)


def test_a_run_without_trades_leaves_ratio_metrics_undefined() -> None:
    metrics = _metrics([_flat(day, "100") for day in range(1, 4)], {})

    assert metrics.trade_count == 0
    assert metrics.win_rate is None
    assert metrics.profit_factor is None
    assert metrics.expectancy is None
    assert metrics.holding_time is None
    assert metrics.sharpe is None
    assert metrics.sortino is None
    assert metrics.calmar is None
    assert metrics.cagr == Decimal(0)
    assert metrics.exposure == Decimal(0)


def test_sharpe_and_sortino_follow_the_sample_definitions() -> None:
    excess = [Decimal("0.01"), Decimal("-0.01"), Decimal("0.02")]
    floats = [float(value) for value in excess]
    mean = statistics.mean(floats)
    sharpe = mean / statistics.stdev(floats) * math.sqrt(252)
    downside = math.sqrt(sum(min(value, 0) ** 2 for value in floats) / 3)

    assert float(_sharpe(excess, 252)) == pytest.approx(sharpe)
    assert float(_sortino(excess, 252)) == pytest.approx(
        mean / downside * math.sqrt(252)
    )
    assert _sortino([Decimal("0.01"), Decimal("0.02")], 252) is None


def test_cagr_uses_calendar_years() -> None:
    start = datetime(2020, 1, 1, tzinfo=timezone.utc)
    end = start + timedelta(days=730, hours=12)

    assert float(_cagr(Decimal(100), Decimal(121), start, end)) == pytest.approx(0.1)
    assert _cagr(Decimal(100), Decimal(0), start, end) == Decimal(-1)
    assert _cagr(Decimal(100), Decimal(121), start, start) is None


def test_the_risk_free_rate_lowers_sharpe_and_is_validated() -> None:
    daily = [
        _flat(1, "100"),
        _flat(2, "100"),
        _flat(3, "101"),
        _flat(4, "103"),
        _flat(5, "102"),
    ]
    decisions = {
        1: Decision(enter=Sizing(SizingMethod.ACCOUNT_PERCENT, percent=Decimal(1)))
    }

    plain = _metrics(daily, decisions)
    with_rate = _metrics(daily, decisions, risk_free_rate=Decimal("0.05"))

    assert with_rate.sharpe < plain.sharpe
    assert with_rate.risk_free_rate == Decimal("0.05")
    with pytest.raises(ValueError, match="risk-free"):
        _metrics(daily, decisions, risk_free_rate=Decimal(1))


def test_days_per_year_follow_the_asset_class() -> None:
    assert days_per_year(AssetType.CRYPTO) == 365
    assert days_per_year(AssetType.STOCK) == 252
    assert days_per_year(AssetType.ETF) == 252
    assert days_per_year(AssetType.INDEX) == 252


def test_buy_and_hold_trades_like_a_strategy_with_the_run_costs() -> None:
    daily = [_flat(1, "90"), _flat(2, "100"), _flat(3, "110"), _flat(4, "120")]
    one = Money.of("1", "EUR")
    costs = CostProfile(
        fixed=one,
        percent=Decimal(0),
        minimum=one,
        maximum=None,
        free_threshold=Money.of(0, "EUR"),
        spread=Decimal(0),
        slippage=Decimal(0),
    )

    frictionless = buy_and_hold(_ASSET, daily, zero_costs("EUR"))
    costly = buy_and_hold(_ASSET, daily, costs)

    assert frictionless.result.fills[0].price == Money.of("100", "EUR")
    assert frictionless.metrics.total_return == Decimal("0.2")
    assert costly.metrics.total_return == Decimal("0.19978")
    assert frictionless.metrics.exposure == Decimal(3) / Decimal(4)

    strategy = _metrics(daily, {1: Decision(enter=_one())})
    comparison = compare(strategy, frictionless.metrics)

    assert comparison.excess_return == strategy.total_return - Decimal("0.2")
    assert comparison.excess_cagr == strategy.cagr - frictionless.metrics.cagr
