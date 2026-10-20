"""Run metrics from the performance report.

Return metrics use the daily equity curve. A daily return is the change of
equity from one close to the next. Annualizing uses 252 days a year for
stocks, ETFs, and indices and 365 for crypto. The risk-free rate is an
annual rate set per run, zero by default; its daily part is rate / days.
Sharpe uses the sample standard deviation of the excess daily returns.
Sortino divides by the downside deviation: the root mean square of the
negative excess returns over all days. CAGR uses calendar time between the
first and last bar, 365.25 days a year. Calmar is CAGR over the largest
drawdown fraction. Max drawdown is that fraction.

Trade metrics use closed trades, which are position cycles. Win rate,
expectancy, average win and average loss are per trade and net of fees.
Average loss is negative. Profit factor is the sum of winning trades over
the sum of losing trades. Holding time is the mean duration in days.

Exposure is the share of daily bars at whose close a position is open. The
forced sale at the last close does not count as closing the position.

A metric without a defined value is ``None``: Sharpe with a flat curve,
profit factor without a losing trade, or any trade metric without trades.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.assets.asset import AssetType
from app.domain.backtesting.engine import BacktestResult
from app.domain.decimals import to_decimal
from app.domain.market_data.bar import Bar
from app.domain.money import Currency
from app.domain.orders.model import OrderRole, Side
from app.domain.performance.report import PerformanceReport
from app.domain.research.objective import Metric

_DAY_SECONDS = Decimal(86400)
_YEAR_DAYS = Decimal("365.25")


@dataclass(frozen=True, slots=True)
class RunMetrics:
    """Every metric of one run. Amounts are in ``currency``."""

    currency: Currency
    days_per_year: int
    risk_free_rate: Decimal
    net_profit: Decimal
    total_return: Decimal
    max_drawdown: Decimal
    cagr: Decimal | None
    sharpe: Decimal | None
    sortino: Decimal | None
    calmar: Decimal | None
    profit_factor: Decimal | None
    win_rate: Decimal | None
    expectancy: Decimal | None
    average_win: Decimal | None
    average_loss: Decimal | None
    trade_count: int
    exposure: Decimal
    holding_time: Decimal | None

    def values(self) -> Mapping[Metric, Decimal | None]:
        """Values by metric, for objectives and constraints."""
        return {
            Metric.NET_PROFIT: self.net_profit,
            Metric.RETURN: self.total_return,
            Metric.MAX_DRAWDOWN: self.max_drawdown,
            Metric.CAGR: self.cagr,
            Metric.SHARPE: self.sharpe,
            Metric.SORTINO: self.sortino,
            Metric.CALMAR: self.calmar,
            Metric.PROFIT_FACTOR: self.profit_factor,
            Metric.WIN_RATE: self.win_rate,
            Metric.EXPECTANCY: self.expectancy,
            Metric.AVERAGE_WIN: self.average_win,
            Metric.AVERAGE_LOSS: self.average_loss,
            Metric.TRADE_COUNT: Decimal(self.trade_count),
            Metric.EXPOSURE: self.exposure,
            Metric.HOLDING_TIME: self.holding_time,
        }


def days_per_year(asset_type: AssetType) -> int:
    return 365 if asset_type is AssetType.CRYPTO else 252


def run_metrics(
    result: BacktestResult,
    report: PerformanceReport,
    daily: tuple[Bar, ...] | list[Bar],
    asset_type: AssetType,
    *,
    risk_free_rate: Decimal = Decimal(0),
) -> RunMetrics:
    rate = to_decimal(risk_free_rate)
    if rate < 0 or rate >= 1:
        raise ValueError("risk-free rate must be at least 0 and below 1")
    if len(daily) != len(report.equity):
        raise ValueError("bars must match the equity curve")
    days = days_per_year(asset_type)
    summary = report.metrics
    equity = [point.equity.amount for point in report.equity]
    excess = [
        current / previous - 1 - rate / days
        for previous, current in zip(equity, equity[1:], strict=False)
    ]
    cagr = _cagr(
        summary.starting.amount,
        summary.ending.amount,
        result.period_start,
        result.period_end,
    )
    drawdown = summary.max_drawdown_fraction
    closed = [trade for trade in report.trades if trade.closed]
    nets = [trade.net_pnl.amount for trade in closed if trade.net_pnl is not None]
    wins = [value for value in nets if value > 0]
    losses = [value for value in nets if value < 0]
    durations = [
        Decimal(int(trade.duration.total_seconds())) / _DAY_SECONDS
        for trade in closed
        if trade.duration is not None
    ]
    return RunMetrics(
        currency=summary.currency,
        days_per_year=days,
        risk_free_rate=rate,
        net_profit=summary.net_profit.amount,
        total_return=summary.net_profit_fraction,
        max_drawdown=drawdown,
        cagr=cagr,
        sharpe=_sharpe(excess, days),
        sortino=_sortino(excess, days),
        calmar=None if cagr is None or drawdown == 0 else cagr / drawdown,
        profit_factor=None if not losses else sum(wins, Decimal(0)) / -sum(losses),
        win_rate=None if not nets else Decimal(len(wins)) / Decimal(len(nets)),
        expectancy=_mean(nets),
        average_win=_mean(wins),
        average_loss=_mean(losses),
        trade_count=len(closed),
        exposure=_exposure(result, tuple(daily)),
        holding_time=_mean(durations),
    )


def _cagr(
    starting: Decimal, ending: Decimal, start: datetime, end: datetime
) -> Decimal | None:
    years = Decimal(int((end - start).total_seconds())) / _DAY_SECONDS / _YEAR_DAYS
    if years <= 0:
        return None
    if ending <= 0:
        return Decimal(-1)
    return (ending / starting) ** (1 / years) - 1


def _sharpe(excess: list[Decimal], days: int) -> Decimal | None:
    if len(excess) < 2:
        return None
    mean = sum(excess, Decimal(0)) / len(excess)
    variance = sum(((value - mean) ** 2 for value in excess), Decimal(0)) / (
        len(excess) - 1
    )
    if variance == 0:
        return None
    return mean / variance.sqrt() * Decimal(days).sqrt()


def _sortino(excess: list[Decimal], days: int) -> Decimal | None:
    if len(excess) < 2:
        return None
    mean = sum(excess, Decimal(0)) / len(excess)
    downside = sum((min(value, Decimal(0)) ** 2 for value in excess), Decimal(0))
    if downside == 0:
        return None
    deviation = (downside / len(excess)).sqrt()
    return mean / deviation * Decimal(days).sqrt()


def _mean(values: list[Decimal]) -> Decimal | None:
    if not values:
        return None
    return sum(values, Decimal(0)) / len(values)


def _exposure(result: BacktestResult, daily: tuple[Bar, ...]) -> Decimal:
    held = Decimal(0)
    index = 0
    fills = result.fills
    counted = 0
    for position, bar in enumerate(daily):
        end = daily[position + 1].timestamp if position + 1 < len(daily) else None
        while index < len(fills) and (
            end is None or fills[index].order.timestamp < end
        ):
            fill = fills[index]
            index += 1
            if fill.order.timestamp < bar.timestamp:
                raise ValueError("fill falls outside the daily bars")
            if fill.order.intent.role is OrderRole.END:
                continue
            quantity = fill.order.intent.quantity.amount
            held += quantity if fill.order.intent.side is Side.BUY else -quantity
        if held > 0:
            counted += 1
    return Decimal(counted) / Decimal(len(daily))
