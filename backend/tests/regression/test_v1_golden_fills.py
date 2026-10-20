"""Fill-by-fill record of the frozen V1 engine (tag v1.0.0).

Each scenario pins every fill: role, time, reference price, fill price,
quantity, and fee, plus the closing account and report. The V2 execution
refactor must reproduce these values exactly. A change here is a change in
execution semantics and needs an explicit decision.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import Decision, Protection, run_backtest
from app.domain.backtesting.engine import BacktestResult
from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.performance import build_report
from app.domain.portfolio.account import position_quantity
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.quantity import Quantity
from app.domain.strategy.examples import SmaCross

_ASSET = Asset(
    asset_id=AssetId.parse("asset-gold"),
    symbol="GOLD",
    name="Golden-Serie",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)
_START = datetime(2024, 1, 1, tzinfo=timezone.utc)
_CENT = Decimal("0.01")
_DAYS = 160
_FIRST_4H_DAY = 80
_GOLDEN = Path(__file__).parent / "golden" / "v1_fills.json"


def _walk() -> list[list[tuple[Decimal, Decimal, Decimal, Decimal]]]:
    """Six 4H bars per day from an integer generator, no floats involved."""
    state = 20241001
    price = Decimal(100)
    days = []
    for _ in range(_DAYS):
        bars = []
        for _ in range(6):
            state = (state * 1103515245 + 12345) % 2**31
            step = Decimal(state % 401 - 196) / Decimal(10000)
            open_ = price
            close = (open_ * (1 + step)).quantize(_CENT, ROUND_HALF_UP)
            state = (state * 1103515245 + 12345) % 2**31
            wick = Decimal(state % 120) / Decimal(10000)
            high = (max(open_, close) * (1 + wick)).quantize(_CENT, ROUND_HALF_UP)
            low = (min(open_, close) * (1 - wick)).quantize(_CENT, ROUND_HALF_UP)
            bars.append((open_, high, low, close))
            price = close
        days.append(bars)
    return days


def _bar(timestamp: datetime, timeframe: Timeframe, ohlc) -> Bar:
    open_, high, low, close = ohlc
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=timeframe,
        timestamp=timestamp,
        open=Money.of(open_, "EUR"),
        high=Money.of(high, "EUR"),
        low=Money.of(low, "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def _series() -> tuple[tuple[Bar, ...], tuple[Bar, ...]]:
    daily: list[Bar] = []
    intraday: list[Bar] = []
    for day, bars in enumerate(_walk()):
        midnight = _START + timedelta(days=day)
        daily.append(
            _bar(
                midnight,
                Timeframe.DAILY,
                (
                    bars[0][0],
                    max(bar[1] for bar in bars),
                    min(bar[2] for bar in bars),
                    bars[-1][3],
                ),
            )
        )
        if day >= _FIRST_4H_DAY:
            for slot, ohlc in enumerate(bars):
                intraday.append(
                    _bar(midnight + timedelta(hours=4 * slot), Timeframe.H4, ohlc)
                )
    return tuple(daily), tuple(intraday)


def _costs() -> CostProfile:
    return CostProfile(
        fixed=Money.of("1", "EUR"),
        percent=Decimal("0.001"),
        minimum=Money.of("2", "EUR"),
        maximum=Money.of("20", "EUR"),
        free_threshold=Money.of("0", "EUR"),
        spread=Decimal("0.0005"),
        slippage=Decimal("0.0005"),
    )


class _Swing:
    """Rising closes enter with risk sizing, stop, target, and trail.

    Only the protection closes the position.
    """

    def decide(self, context) -> Decision:
        closes = [bar.close.amount for bar in context.daily]
        if position_quantity(context.account, _ASSET.asset_id).amount > 0:
            return Decision()
        if len(closes) < 4 or not closes[-4] < closes[-3] < closes[-2] < closes[-1]:
            return Decision()
        close = closes[-1]
        stop = Money.of((close * Decimal("0.96")).quantize(_CENT), "EUR")
        return Decision(
            enter=Sizing(
                SizingMethod.RISK_PERCENT,
                percent=Decimal("0.01"),
                stop=stop,
            ),
            protection=Protection(
                stop=stop,
                target=Money.of((close * Decimal("1.06")).quantize(_CENT), "EUR"),
                trail=(close * Decimal("0.03")).quantize(_CENT),
            ),
        )


class _Ladder:
    """Pyramids fixed units, sells part at a target, and trims one lot."""

    def decide(self, context) -> Decision:
        count = len(context.daily)
        close = context.daily[-1].close.amount
        if count in (5, 9):
            return Decision(enter=Sizing(SizingMethod.FIXED_UNITS, units=Quantity(3)))
        if count == 10:
            return Decision(
                protection=Protection(
                    stop=Money.of((close * Decimal("0.6")).quantize(_CENT), "EUR"),
                    target=Money.of((close * Decimal("1.02")).quantize(_CENT), "EUR"),
                    target_quantity=Quantity(2),
                )
            )
        if count == 120:
            return Decision(exit_quantity=Quantity(1))
        if count == 125:
            return Decision(
                enter=Sizing(SizingMethod.FIXED_AMOUNT, amount=Money.of("1000", "EUR"))
            )
        return Decision()


def _run(strategy, version: str) -> tuple[BacktestResult, tuple[Bar, ...]]:
    daily, intraday = _series()
    result = run_backtest(
        _ASSET,
        daily,
        strategy,
        _costs(),
        intraday=intraday,
        strategy_version=version,
        run_id=f"run-{version}",
    )
    return result, daily


def _fills(result: BacktestResult) -> list[list[str]]:
    return [
        [
            fill.order.intent.role.value,
            fill.order.timestamp.isoformat(),
            str(fill.order.reference_price.amount),
            str(fill.price.amount),
            str(fill.order.intent.quantity.amount),
            str(fill.fee.amount),
        ]
        for fill in result.fills
    ]


def _closing(result: BacktestResult, daily: tuple[Bar, ...]) -> dict[str, object]:
    metrics = build_report(result, daily).metrics
    return {
        "cash": str(result.account.cash.amount),
        "realized": str(result.account.realized.amount),
        "fees": str(result.account.fees.amount),
        "ending": str(metrics.ending.amount),
        "trades": metrics.trades,
        "max_drawdown": str(metrics.max_drawdown.amount),
        "resolution": result.intrabar_resolution,
        "closed_at_end": result.closed_at_end,
        "rejections": list(result.rejections),
    }


SCENARIOS = {
    "sma_cross_account_percent": lambda: SmaCross(
        Sizing(SizingMethod.ACCOUNT_PERCENT, percent=Decimal("0.5")), period=10
    ),
    "swing_risk_stop_target_trail": _Swing,
    "ladder_pyramid_partial_target": _Ladder,
}


@pytest.fixture(scope="module")
def golden() -> dict[str, dict[str, object]]:
    return json.loads(_GOLDEN.read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_fills_match_the_frozen_v1_engine(name: str, golden) -> None:
    result, daily = _run(SCENARIOS[name](), name)

    assert _fills(result) == golden[name]["fills"]
    assert _closing(result, daily) == golden[name]["closing"]


def test_the_scenarios_cover_every_fill_path(golden) -> None:
    roles = {fill[0] for case in golden.values() for fill in case["fills"]}
    resolutions = {case["closing"]["resolution"] for case in golden.values()}

    assert roles == {"entry", "exit", "partial", "stop", "target", "end"}
    assert "mixed" in resolutions or {"4h", "daily"} <= resolutions
