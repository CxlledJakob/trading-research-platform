"""SQLite storage for alert rules and the days they held."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from decimal import Decimal

from app.domain.alerts import AlertEvent, AlertRule, Combiner, parse_operator
from app.domain.analysis.conditions import Condition
from app.domain.decimals import to_decimal
from app.domain.ids import AssetId
from app.domain.market_data.time import to_utc
from app.infrastructure.storage.errors import StorageError


class SqliteAlertRepository:
    """Store rules and one event per rule and daily bar."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def rules(self) -> tuple[AlertRule, ...]:
        rows = self._connection.execute(
            """
            SELECT rule_id, name, asset_id, combiner, enabled
            FROM alert_rules
            ORDER BY created_at, rule_id
            """
        ).fetchall()
        return tuple(self._rule(row) for row in rows)

    def get(self, rule_id: str) -> AlertRule | None:
        row = self._connection.execute(
            """
            SELECT rule_id, name, asset_id, combiner, enabled
            FROM alert_rules
            WHERE rule_id = ?
            """,
            (rule_id,),
        ).fetchone()
        if row is None:
            return None
        return self._rule(row)

    def insert(self, rule: AlertRule, created_at: datetime) -> None:
        self._connection.execute("BEGIN")
        try:
            self._connection.execute(
                """
                INSERT INTO alert_rules (
                    rule_id, name, asset_id, combiner, enabled, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    rule.rule_id,
                    rule.name,
                    rule.asset_id.value,
                    rule.combiner.value,
                    1 if rule.enabled else 0,
                    created_at.isoformat(),
                ),
            )
            self._write_conditions(rule)
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

    def set_enabled(self, rule_id: str, enabled: bool) -> None:
        updated = self._connection.execute(
            "UPDATE alert_rules SET enabled = ? WHERE rule_id = ?",
            (1 if enabled else 0, rule_id),
        )
        if updated.rowcount != 1:
            raise StorageError("unknown alert")
        self._connection.commit()

    def events(self) -> tuple[AlertEvent, ...]:
        rows = self._connection.execute(
            """
            SELECT event_id, rule_id, asset_id, bar_time
            FROM alert_events
            ORDER BY bar_time DESC, event_id DESC
            """
        ).fetchall()
        return tuple(_event(row) for row in rows)

    def has_event(self, rule_id: str, bar_time: datetime) -> bool:
        row = self._connection.execute(
            """
            SELECT event_id FROM alert_events
            WHERE rule_id = ? AND bar_time = ?
            """,
            (rule_id, bar_time.isoformat()),
        ).fetchone()
        return row is not None

    def add_event(self, event: AlertEvent) -> None:
        self._connection.execute(
            """
            INSERT INTO alert_events (event_id, rule_id, asset_id, bar_time)
            VALUES (?, ?, ?, ?)
            """,
            (
                event.event_id,
                event.rule_id,
                event.asset_id.value,
                event.bar_time.isoformat(),
            ),
        )
        self._connection.commit()

    def _rule(self, row: sqlite3.Row) -> AlertRule:
        conditions = tuple(
            _condition(item, index)
            for index, item in enumerate(
                self._connection.execute(
                    """
                    SELECT left_name, operator, right_value, right_name
                    FROM alert_conditions
                    WHERE rule_id = ?
                    ORDER BY position
                    """,
                    (row["rule_id"],),
                )
            )
        )
        return AlertRule(
            row["rule_id"],
            row["name"],
            AssetId.parse(row["asset_id"]),
            Combiner(row["combiner"]),
            conditions,
            bool(row["enabled"]),
        )

    def _write_conditions(self, rule: AlertRule) -> None:
        self._connection.executemany(
            """
            INSERT INTO alert_conditions (
                rule_id, position, left_name, operator, right_value, right_name
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    rule.rule_id,
                    index,
                    condition.left,
                    condition.operator.value,
                    None
                    if isinstance(condition.right, str)
                    else format(condition.right, "f"),
                    condition.right if isinstance(condition.right, str) else None,
                )
                for index, condition in enumerate(rule.conditions)
            ],
        )


def _condition(row: sqlite3.Row, index: int) -> Condition:
    if row["right_name"] is not None:
        right: Decimal | str = row["right_name"]
    else:
        right = to_decimal(row["right_value"])
    return Condition(
        str(index + 1), row["left_name"], parse_operator(row["operator"]), right
    )


def _event(row: sqlite3.Row) -> AlertEvent:
    return AlertEvent(
        row["event_id"],
        row["rule_id"],
        AssetId.parse(row["asset_id"]),
        to_utc(datetime.fromisoformat(row["bar_time"])),
    )
