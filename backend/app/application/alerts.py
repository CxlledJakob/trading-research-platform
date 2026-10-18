"""Use cases for stored alert rules.

Evaluation reads the stored daily bars. It records one event per rule and
bar. Checking the same day again does not add a second event.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from app.application.errors import InvalidRequest, NotFound
from app.domain.alerts import (
    AlertEvent,
    AlertRule,
    Combiner,
    parse_operator,
    triggered_at,
)
from app.domain.analysis.conditions import Condition
from app.domain.analysis.engine import analyze
from app.domain.assets.asset import Asset
from app.domain.decimals import to_decimal
from app.domain.ids import AssetId
from app.domain.market_data.bar import Timeframe, series_adjustment
from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.store import Storage


@dataclass(frozen=True, slots=True)
class ConditionInput:
    """One comparison. Exactly one of the right-hand sides is set."""

    left: str
    operator: str
    right_value: str | None
    right_field: str | None


@dataclass(frozen=True, slots=True)
class AlertSnapshot:
    rules: tuple[AlertRule, ...]
    events: tuple[AlertEvent, ...]


class AlertBook:
    """Create rules and check them against stored daily bars."""

    def __init__(self, storage: Storage) -> None:
        self._storage = storage

    def snapshot(self) -> AlertSnapshot:
        return AlertSnapshot(
            self._storage.alerts.rules(), self._storage.alerts.events()
        )

    def create(
        self,
        name: str,
        asset_id: str,
        combiner: str,
        conditions: tuple[ConditionInput, ...],
    ) -> AlertRule:
        asset = self._asset(asset_id)
        try:
            rule = AlertRule(
                f"alert-{uuid4()}",
                name,
                asset.asset_id,
                Combiner(combiner),
                tuple(_condition(index, item) for index, item in enumerate(conditions)),
                True,
            )
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(_message(exc)) from exc
        self._storage.alerts.insert(rule, datetime.now(timezone.utc))
        return rule

    def toggle(self, rule_id: str) -> AlertRule:
        current = self._storage.alerts.get(rule_id)
        if current is None:
            raise NotFound(f"alert not found: {rule_id}")
        try:
            self._storage.alerts.set_enabled(rule_id, not current.enabled)
        except StorageError as exc:
            raise InvalidRequest(_message(exc)) from exc
        updated = self._storage.alerts.get(rule_id)
        if updated is None:
            raise NotFound(f"alert not found: {rule_id}")
        return updated

    def evaluate(self) -> tuple[AlertEvent, ...]:
        created: list[AlertEvent] = []
        for rule in self._storage.alerts.rules():
            if not rule.enabled:
                continue
            event = self._check(rule)
            if event is None:
                continue
            created.append(event)
        return tuple(created)

    def _check(self, rule: AlertRule) -> AlertEvent | None:
        asset = self._storage.assets.get(rule.asset_id)
        if asset is None:
            return None
        bars = self._storage.read_bars(
            asset.asset_id,
            Timeframe.DAILY,
            series_adjustment(asset.asset_type),
        )
        if not bars:
            return None
        when = triggered_at(rule, analyze(bars).series())
        if when is None or self._storage.alerts.has_event(rule.rule_id, when):
            return None
        event = AlertEvent(
            f"event-{uuid4()}",
            rule.rule_id,
            rule.asset_id,
            when,
        )
        self._storage.alerts.add_event(event)
        return event

    def _asset(self, asset_id: str) -> Asset:
        try:
            parsed = AssetId.parse(asset_id)
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(str(exc)) from exc
        asset = self._storage.assets.get(parsed)
        if asset is None:
            raise NotFound(f"asset not found: {asset_id}")
        return asset


def _condition(index: int, item: ConditionInput) -> Condition:
    has_value = item.right_value is not None and item.right_value.strip() != ""
    has_field = item.right_field is not None and item.right_field.strip() != ""
    if has_value == has_field:
        raise ValueError("condition needs one right-hand side")
    right: Decimal | str = (
        item.right_field.strip() if has_field else to_decimal(item.right_value)
    )
    return Condition(
        str(index + 1), item.left.strip(), parse_operator(item.operator), right
    )


def _message(exc: Exception) -> str:
    text = str(exc)
    if text == "alert needs a condition":
        return "Eine Regel braucht eine Bedingung."
    if text == "alert name must not be blank":
        return "Die Regel braucht einen Namen."
    if text == "condition needs one right-hand side":
        return "Eine Bedingung braucht einen Wert oder ein Feld."
    if text.startswith("unknown alert field: "):
        return f"Unbekanntes Feld: {text.removeprefix('unknown alert field: ')}."
    if text.startswith("unknown alert operator: "):
        return (
            f"Unbekannter Vergleich: {text.removeprefix('unknown alert operator: ')}."
        )
    if text.startswith("'") and text.endswith("' is not a valid Combiner"):
        return "Die Verknüpfung muss UND oder ODER sein."
    return text
