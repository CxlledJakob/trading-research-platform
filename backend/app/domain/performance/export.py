"""CSV export of one performance report.

Three files are written: summary, journal, and equity. This function does
not write SQLite. The research use case stores the same run and calls this
export. The summary repeats the identity fields needed to reproduce the run.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from app.domain.backtesting.engine import BacktestResult
from app.domain.performance.report import PerformanceReport

_RUN_ID = re.compile(r"^[A-Za-z0-9._-]+$")


@dataclass(frozen=True, slots=True)
class ExportedResults:
    """Paths of the three CSV files."""

    summary: Path
    journal: Path
    equity: Path


def write_csvs(
    result: BacktestResult,
    report: PerformanceReport,
    directory: Path,
) -> ExportedResults:
    """Write the report into ``directory`` using the run id as the file stem."""
    if _RUN_ID.fullmatch(result.run_id) is None:
        raise ValueError("run id cannot be used as a file name")
    directory.mkdir(parents=True, exist_ok=True)
    stem = result.run_id
    summary = directory / f"{stem}_summary.csv"
    journal = directory / f"{stem}_journal.csv"
    equity = directory / f"{stem}_equity.csv"
    _write(summary, _summary_rows(result, report))
    _write(journal, _journal_rows(report))
    _write(equity, _equity_rows(report))
    return ExportedResults(summary, journal, equity)


def _write(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(rows)


def _summary_rows(result: BacktestResult, report: PerformanceReport) -> list[list[str]]:
    metrics = report.metrics
    costs = result.costs
    maximum = "" if costs.maximum is None else _decimal(costs.maximum.amount)
    values = {
        "run_id": result.run_id,
        "asset_id": result.asset_id.value,
        "period_start": result.period_start.isoformat(),
        "period_end": result.period_end.isoformat(),
        "timeframe": result.timeframe.value,
        "strategy_version": result.strategy_version,
        "execution_policy": result.execution_policy,
        "source": result.source,
        "adjustment": result.adjustment.value,
        "intrabar_resolution": result.intrabar_resolution,
        "sizing_methods": "|".join(result.sizing_methods),
        "closed_at_end": "true" if result.closed_at_end else "false",
        "currency": metrics.currency.code,
        "starting": _decimal(metrics.starting.amount),
        "ending": _decimal(metrics.ending.amount),
        "net_profit": _decimal(metrics.net_profit.amount),
        "net_profit_fraction": _decimal(metrics.net_profit_fraction),
        "realized": _decimal(metrics.realized.amount),
        "fees": _decimal(metrics.fees.amount),
        "trades": str(metrics.trades),
        "wins": str(metrics.wins),
        "losses": str(metrics.losses),
        "win_fraction": _optional(metrics.win_fraction),
        "profit_factor": _optional(metrics.profit_factor),
        "max_drawdown": _decimal(metrics.max_drawdown.amount),
        "max_drawdown_fraction": _decimal(metrics.max_drawdown_fraction),
        "cost_fixed": _decimal(costs.fixed.amount),
        "cost_percent": _decimal(costs.percent),
        "cost_minimum": _decimal(costs.minimum.amount),
        "cost_maximum": maximum,
        "cost_free_threshold": _decimal(costs.free_threshold.amount),
        "cost_spread": _decimal(costs.spread),
        "cost_slippage": _decimal(costs.slippage),
    }
    return [list(values), list(values.values())]


def _journal_rows(report: PerformanceReport) -> list[list[str]]:
    header = [
        "entry_time",
        "entry_price",
        "exit_time",
        "exit_price",
        "quantity",
        "exit_role",
        "gross_pnl",
        "fees",
        "net_pnl",
        "currency",
    ]
    rows = [header]
    for entry in report.journal:
        rows.append(
            [
                entry.entry_time.isoformat(),
                _decimal(entry.entry_price.amount),
                entry.exit_time.isoformat(),
                _decimal(entry.exit_price.amount),
                _decimal(entry.quantity.amount),
                entry.exit_role.value,
                _decimal(entry.gross_pnl.amount),
                _decimal(entry.fees.amount),
                _decimal(entry.net_pnl.amount),
                entry.net_pnl.currency.code,
            ]
        )
    return rows


def _equity_rows(report: PerformanceReport) -> list[list[str]]:
    rows = [["timestamp", "equity", "drawdown", "drawdown_fraction"]]
    for point in report.equity:
        rows.append(
            [
                point.timestamp.isoformat(),
                _decimal(point.equity.amount),
                _decimal(point.drawdown.amount),
                _decimal(point.drawdown_fraction),
            ]
        )
    return rows


def _decimal(value: Decimal) -> str:
    return format(value, "f")


def _optional(value: Decimal | None) -> str:
    if value is None:
        return ""
    return format(value, "f")
