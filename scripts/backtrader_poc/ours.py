"""Run one case through the V1 engine."""

from __future__ import annotations

from decimal import Decimal

from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import Decision, Protection, run_backtest
from app.domain.backtesting.engine import BacktestResult
from app.domain.execution.costs import CostProfile, zero_costs
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.quantity import Quantity
from scripts.backtrader_poc.cases import (
    UNITS,
    Case,
    Ohlc,
    Step,
    daily_bar,
    day_start,
    four_hour_start,
)
from scripts.backtrader_poc.compare import PocFill

ASSET = Asset(
    asset_id=AssetId.parse("asset-poc"),
    symbol="POC",
    name="Backtrader-Vergleich",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)


class _Script:
    def __init__(self, steps: dict[int, Step]) -> None:
        self._steps = steps

    def decide(self, context) -> Decision:
        step = self._steps.get(len(context.daily) - 1)
        if step is None:
            return Decision()
        if step.exit:
            return Decision(exit_all=True)
        if not step.enter:
            return Decision()
        protection = None
        if step.stop or step.target or step.trail:
            protection = Protection(
                stop=_money(step.stop),
                target=_money(step.target),
                trail=None if step.trail is None else Decimal(step.trail),
            )
        sizing = Sizing(SizingMethod.FIXED_UNITS, units=Quantity(UNITS))
        return Decision(enter=sizing, protection=protection)


def run_ours(case: Case) -> tuple[tuple[PocFill, ...], BacktestResult]:
    daily = tuple(
        _bar(day_start(index), Timeframe.DAILY, daily_bar(day))
        for index, day in enumerate(case.days)
    )
    intraday: tuple[Bar, ...] = ()
    if case.use_4h:
        intraday = tuple(
            _bar(four_hour_start(index, slot), Timeframe.H4, ohlc)
            for index, day in enumerate(case.days)
            for slot, ohlc in enumerate(day)
        )
    result = run_backtest(
        ASSET,
        daily,
        _Script(case.steps),
        _profile(case),
        intraday=intraday,
        strategy_version=f"poc-{case.key}",
        run_id=f"run-poc-{case.key}",
    )
    fills = tuple(
        PocFill(
            timestamp=fill.order.timestamp,
            side=fill.order.intent.side.value,
            kind=_kind(fill.order.intent.role.value),
            price=float(fill.price.amount),
            quantity=float(fill.order.intent.quantity.amount),
            fee=float(fill.fee.amount),
        )
        for fill in result.fills
    )
    return fills, result


def _kind(role: str) -> str:
    return "stop" if role == "trailing" else role


def _profile(case: Case) -> CostProfile:
    if case.costs is None:
        return zero_costs("EUR")
    costs = case.costs
    return CostProfile(
        fixed=Money.of(costs.fixed, "EUR"),
        percent=Decimal(costs.percent),
        minimum=Money.of(costs.minimum, "EUR"),
        maximum=_money(costs.maximum),
        free_threshold=Money.of(0, "EUR"),
        spread=Decimal(costs.spread),
        slippage=Decimal(costs.slippage),
    )


def _money(value: str | None) -> Money | None:
    return None if value is None else Money.of(value, "EUR")


def _bar(timestamp, timeframe: Timeframe, ohlc: Ohlc) -> Bar:
    open_, high, low, close = ohlc
    return Bar(
        asset_id=ASSET.asset_id,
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
