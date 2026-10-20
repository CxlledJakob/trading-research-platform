"""SQLite store for finished backtests.

The row keeps the run identity, the cost profile, the sizing, the metrics,
the journal, and the equity curve. CSV paths point at the export files.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Timeframe
from app.domain.market_data.time import to_utc
from app.domain.money import Currency, Money
from app.domain.orders.model import OrderRole
from app.domain.performance.report import EquityPoint, JournalEntry, TradeMetrics
from app.domain.portfolio.sizing import SizingMethod
from app.domain.quantity import Quantity
from app.infrastructure.storage.errors import StorageError

_INSERT = """
INSERT INTO backtest_runs (
    run_id, asset_id, period_start, period_end, timeframe,
    strategy_name, strategy_version, strategy_period,
    protection_stop, protection_target, protection_trail,
    protection_target_quantity, execution_policy, source, adjustment,
    intrabar_resolution, sizing_method, sizing_compounding, sizing_units,
    sizing_amount, sizing_percent, sizing_stop, sizing_methods, closed_at_end,
    currency, starting, ending, net_profit, net_profit_fraction, realized, fees,
    trades, wins, losses, win_fraction, profit_factor, max_drawdown,
    max_drawdown_fraction, cost_fixed, cost_percent, cost_minimum, cost_maximum,
    cost_free_threshold, cost_spread, cost_slippage, csv_summary, csv_journal,
    csv_equity, created_at, strategy_source, library_strategy_id, library_version
) VALUES (
    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
)
"""


@dataclass(frozen=True, slots=True)
class RunSummary:
    """One finished run without its journal and equity curve.

    ``strategy_source`` holds the canonical program and parameter values of
    a builder run. Registered Python strategies leave it empty. A run of a
    saved library version also names that version.
    """

    run_id: str
    asset_id: AssetId
    period_start: datetime
    period_end: datetime
    timeframe: Timeframe
    strategy_name: str
    strategy_version: str
    strategy_period: int | None
    protection_stop: Money | None
    protection_target: Money | None
    protection_trail: Decimal | None
    protection_target_quantity: Quantity | None
    execution_policy: str
    source: str
    adjustment: Adjustment
    intrabar_resolution: str
    sizing_method: SizingMethod
    sizing_compounding: bool
    sizing_units: Quantity | None
    sizing_amount: Money | None
    sizing_percent: Decimal | None
    sizing_stop: Money | None
    sizing_methods: tuple[str, ...]
    closed_at_end: bool
    metrics: TradeMetrics
    costs: CostProfile
    csv_summary: str
    csv_journal: str
    csv_equity: str
    created_at: datetime
    strategy_source: str | None = None
    library_strategy_id: str | None = None
    library_version: int | None = None


@dataclass(frozen=True, slots=True)
class StoredRun:
    """A finished run with the journal, the equity curve, and rejections."""

    summary: RunSummary
    journal: tuple[JournalEntry, ...]
    equity: tuple[EquityPoint, ...]
    rejections: tuple[str, ...]


class SqliteRunRepository:
    """Stores and reads finished backtests."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def insert(self, run: StoredRun) -> None:
        summary = run.summary
        try:
            self._connection.execute(_INSERT, _parameters(summary))
            self._connection.executemany(
                """
                INSERT INTO backtest_journal (
                    run_id, position, entry_time, entry_price, exit_time,
                    exit_price, quantity, exit_role, gross_pnl, fees, net_pnl
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                _journal_rows(summary.run_id, run.journal),
            )
            self._connection.executemany(
                """
                INSERT INTO backtest_equity (
                    run_id, position, timestamp, equity, drawdown, drawdown_fraction
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                _equity_rows(summary.run_id, run.equity),
            )
            self._connection.executemany(
                """
                INSERT INTO backtest_rejections (run_id, position, message)
                VALUES (?, ?, ?)
                """,
                [
                    (summary.run_id, index, message)
                    for index, message in enumerate(run.rejections)
                ],
            )
            self._connection.commit()
        except sqlite3.IntegrityError as exc:
            self._connection.rollback()
            raise StorageError("backtest run already exists") from exc

    def get(self, run_id: str) -> StoredRun | None:
        row = self._connection.execute(
            "SELECT * FROM backtest_runs WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        if row is None:
            return None
        summary = _summary(row)
        return StoredRun(
            summary=summary,
            journal=_journal(self._connection, summary),
            equity=_equity(self._connection, summary),
            rejections=_rejections(self._connection, summary.run_id),
        )

    def list_runs(self) -> tuple[RunSummary, ...]:
        rows = self._connection.execute(
            "SELECT * FROM backtest_runs ORDER BY created_at DESC, run_id"
        ).fetchall()
        return tuple(_summary(row) for row in rows)


def _parameters(summary: RunSummary) -> tuple[object, ...]:
    metrics = summary.metrics
    costs = summary.costs
    return (
        summary.run_id,
        summary.asset_id.value,
        _time(summary.period_start),
        _time(summary.period_end),
        summary.timeframe.value,
        summary.strategy_name,
        summary.strategy_version,
        summary.strategy_period,
        _money(summary.protection_stop),
        _money(summary.protection_target),
        _decimal(summary.protection_trail),
        _quantity(summary.protection_target_quantity),
        summary.execution_policy,
        summary.source,
        summary.adjustment.value,
        summary.intrabar_resolution,
        summary.sizing_method.value,
        int(summary.sizing_compounding),
        _quantity(summary.sizing_units),
        _money(summary.sizing_amount),
        _decimal(summary.sizing_percent),
        _money(summary.sizing_stop),
        "|".join(summary.sizing_methods),
        int(summary.closed_at_end),
        metrics.currency.code,
        _money(metrics.starting),
        _money(metrics.ending),
        _money(metrics.net_profit),
        _decimal(metrics.net_profit_fraction),
        _money(metrics.realized),
        _money(metrics.fees),
        metrics.trades,
        metrics.wins,
        metrics.losses,
        _decimal(metrics.win_fraction),
        _decimal(metrics.profit_factor),
        _money(metrics.max_drawdown),
        _decimal(metrics.max_drawdown_fraction),
        _money(costs.fixed),
        _decimal(costs.percent),
        _money(costs.minimum),
        _money(costs.maximum),
        _money(costs.free_threshold),
        _decimal(costs.spread),
        _decimal(costs.slippage),
        summary.csv_summary,
        summary.csv_journal,
        summary.csv_equity,
        _time(summary.created_at),
        summary.strategy_source,
        summary.library_strategy_id,
        summary.library_version,
    )


def _summary(row: sqlite3.Row) -> RunSummary:
    currency = Currency.parse(row["currency"])
    methods = tuple(part for part in row["sizing_methods"].split("|") if part)
    return RunSummary(
        run_id=row["run_id"],
        asset_id=AssetId.parse(row["asset_id"]),
        period_start=_parsed_time(row["period_start"]),
        period_end=_parsed_time(row["period_end"]),
        timeframe=Timeframe.parse(row["timeframe"]),
        strategy_name=row["strategy_name"],
        strategy_version=row["strategy_version"],
        strategy_period=row["strategy_period"],
        protection_stop=_parsed_money(row["protection_stop"], currency),
        protection_target=_parsed_money(row["protection_target"], currency),
        protection_trail=_parsed_decimal(row["protection_trail"]),
        protection_target_quantity=_parsed_quantity(row["protection_target_quantity"]),
        execution_policy=row["execution_policy"],
        source=row["source"],
        adjustment=Adjustment.parse(row["adjustment"]),
        intrabar_resolution=row["intrabar_resolution"],
        sizing_method=SizingMethod(row["sizing_method"]),
        sizing_compounding=bool(row["sizing_compounding"]),
        sizing_units=_parsed_quantity(row["sizing_units"]),
        sizing_amount=_parsed_money(row["sizing_amount"], currency),
        sizing_percent=_parsed_decimal(row["sizing_percent"]),
        sizing_stop=_parsed_money(row["sizing_stop"], currency),
        sizing_methods=methods,
        closed_at_end=bool(row["closed_at_end"]),
        metrics=TradeMetrics(
            currency=currency,
            starting=_required_money(row["starting"], currency),
            ending=_required_money(row["ending"], currency),
            net_profit=_required_money(row["net_profit"], currency),
            net_profit_fraction=_required_decimal(row["net_profit_fraction"]),
            realized=_required_money(row["realized"], currency),
            fees=_required_money(row["fees"], currency),
            trades=row["trades"],
            wins=row["wins"],
            losses=row["losses"],
            win_fraction=_parsed_decimal(row["win_fraction"]),
            profit_factor=_parsed_decimal(row["profit_factor"]),
            max_drawdown=_required_money(row["max_drawdown"], currency),
            max_drawdown_fraction=_required_decimal(row["max_drawdown_fraction"]),
        ),
        costs=CostProfile(
            fixed=_required_money(row["cost_fixed"], currency),
            percent=_required_decimal(row["cost_percent"]),
            minimum=_required_money(row["cost_minimum"], currency),
            maximum=_parsed_money(row["cost_maximum"], currency),
            free_threshold=_required_money(row["cost_free_threshold"], currency),
            spread=_required_decimal(row["cost_spread"]),
            slippage=_required_decimal(row["cost_slippage"]),
        ),
        csv_summary=row["csv_summary"],
        csv_journal=row["csv_journal"],
        csv_equity=row["csv_equity"],
        created_at=_parsed_time(row["created_at"]),
        strategy_source=row["strategy_source"],
        library_strategy_id=row["library_strategy_id"],
        library_version=row["library_version"],
    )


def _journal(
    connection: sqlite3.Connection, summary: RunSummary
) -> tuple[JournalEntry, ...]:
    rows = connection.execute(
        """
        SELECT * FROM backtest_journal
        WHERE run_id = ?
        ORDER BY position
        """,
        (summary.run_id,),
    ).fetchall()
    currency = summary.metrics.currency
    return tuple(
        JournalEntry(
            asset_id=summary.asset_id,
            quantity=Quantity.of(row["quantity"]),
            entry_time=_parsed_time(row["entry_time"]),
            entry_price=_required_money(row["entry_price"], currency),
            exit_time=_parsed_time(row["exit_time"]),
            exit_price=_required_money(row["exit_price"], currency),
            exit_role=OrderRole(row["exit_role"]),
            gross_pnl=_required_money(row["gross_pnl"], currency),
            fees=_required_money(row["fees"], currency),
            net_pnl=_required_money(row["net_pnl"], currency),
        )
        for row in rows
    )


def _equity(
    connection: sqlite3.Connection, summary: RunSummary
) -> tuple[EquityPoint, ...]:
    rows = connection.execute(
        """
        SELECT * FROM backtest_equity
        WHERE run_id = ?
        ORDER BY position
        """,
        (summary.run_id,),
    ).fetchall()
    currency = summary.metrics.currency
    return tuple(
        EquityPoint(
            timestamp=_parsed_time(row["timestamp"]),
            equity=_required_money(row["equity"], currency),
            drawdown=_required_money(row["drawdown"], currency),
            drawdown_fraction=_required_decimal(row["drawdown_fraction"]),
        )
        for row in rows
    )


def _rejections(connection: sqlite3.Connection, run_id: str) -> tuple[str, ...]:
    rows = connection.execute(
        """
        SELECT message FROM backtest_rejections
        WHERE run_id = ?
        ORDER BY position
        """,
        (run_id,),
    ).fetchall()
    return tuple(row["message"] for row in rows)


def _journal_rows(
    run_id: str, journal: tuple[JournalEntry, ...]
) -> list[tuple[object, ...]]:
    return [
        (
            run_id,
            index,
            _time(entry.entry_time),
            _money(entry.entry_price),
            _time(entry.exit_time),
            _money(entry.exit_price),
            _quantity(entry.quantity),
            entry.exit_role.value,
            _money(entry.gross_pnl),
            _money(entry.fees),
            _money(entry.net_pnl),
        )
        for index, entry in enumerate(journal)
    ]


def _equity_rows(
    run_id: str, equity: tuple[EquityPoint, ...]
) -> list[tuple[object, ...]]:
    return [
        (
            run_id,
            index,
            _time(point.timestamp),
            _money(point.equity),
            _money(point.drawdown),
            _decimal(point.drawdown_fraction),
        )
        for index, point in enumerate(equity)
    ]


def _time(value: datetime) -> str:
    return to_utc(value).isoformat()


def _parsed_time(value: str) -> datetime:
    return to_utc(datetime.fromisoformat(value))


def _money(value: Money | None) -> str | None:
    if value is None:
        return None
    return format(value.amount, "f")


def _quantity(value: Quantity | None) -> str | None:
    if value is None:
        return None
    return format(value.amount, "f")


def _decimal(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value, "f")


def _parsed_money(value: str | None, currency: Currency) -> Money | None:
    if value is None:
        return None
    return Money(Decimal(value), currency)


def _required_money(value: str, currency: Currency) -> Money:
    return Money(Decimal(value), currency)


def _parsed_quantity(value: str | None) -> Quantity | None:
    if value is None:
        return None
    return Quantity.of(value)


def _parsed_decimal(value: str | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(value)


def _required_decimal(value: str) -> Decimal:
    return Decimal(value)
