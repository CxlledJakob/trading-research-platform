"""Dashboard, settings, and one local data update.

Relevant assets are the ones already used by a position, a backtest, or an
alert. The settings view reports whether a provider key is present. It never
returns the key.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone

from app.application.data_update import FAILED, SKIPPED, UPDATED, DataUpdater
from app.domain.alerts import AlertEvent
from app.domain.assets.asset import Asset
from app.domain.ids import AssetId
from app.domain.money import Money
from app.infrastructure.providers import default_registry
from app.infrastructure.storage.runs import RunSummary
from app.infrastructure.storage.store import Storage
from app.infrastructure.storage.updates import SeriesUpdate

_LIMIT = 8
_KEYS = {
    "yfinance": (),
    "alpaca": ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY"),
    "twelvedata": ("TWELVEDATA_API_KEY",),
}


@dataclass(frozen=True, slots=True)
class RunLine:
    run_id: str
    asset_id: AssetId
    symbol: str
    strategy_name: str
    net_profit: Money
    created_at: datetime


@dataclass(frozen=True, slots=True)
class EventLine:
    event_id: str
    rule_id: str
    rule_name: str
    asset_id: AssetId
    symbol: str
    bar_time: datetime


@dataclass(frozen=True, slots=True)
class Overview:
    asset_count: int
    portfolio_cash: Money
    paper_cash: Money
    relevant: tuple[Asset, ...]
    runs: tuple[RunLine, ...]
    events: tuple[EventLine, ...]


@dataclass(frozen=True, slots=True)
class ProviderStatus:
    name: str
    configured: bool
    mappings: int


@dataclass(frozen=True, slots=True)
class SettingsView:
    providers: tuple[ProviderStatus, ...]
    updates: tuple[SeriesUpdate, ...]
    updated: int
    failed: int
    skipped: int
    last_update: datetime | None


@dataclass(frozen=True, slots=True)
class UpdateReport:
    updated: int
    failed: int
    skipped: int
    failures: tuple[SeriesUpdate, ...]


class Workspace:
    """Read the local overview and run the stored data update."""

    def __init__(self, storage: Storage) -> None:
        self._storage = storage

    def overview(self) -> Overview:
        symbols = {
            asset.asset_id: asset.symbol for asset in self._storage.assets.list_assets()
        }
        names = {rule.rule_id: rule.name for rule in self._storage.alerts.rules()}
        return Overview(
            len(symbols),
            self._storage.manual.load("portfolio").cash,
            self._storage.manual.load("paper").cash,
            _relevant(self._storage),
            tuple(
                _run_line(item, symbols)
                for item in self._storage.runs.list_runs()[:_LIMIT]
            ),
            tuple(
                _event_line(item, symbols, names)
                for item in self._storage.alerts.events()[:_LIMIT]
            ),
        )

    def settings(self) -> SettingsView:
        counts: dict[str, int] = {name: 0 for name in _KEYS}
        for mapping in self._storage.mappings.list_all():
            counts[mapping.provider] = counts.get(mapping.provider, 0) + 1
        updates = self._storage.updates.list_updates()
        return SettingsView(
            tuple(
                ProviderStatus(name, _configured(name), counts.get(name, 0))
                for name in _KEYS
            ),
            tuple(item for item in updates if item.status == FAILED)[:_LIMIT],
            sum(item.status == UPDATED for item in updates),
            sum(item.status == FAILED for item in updates),
            sum(item.status == SKIPPED for item in updates),
            max((item.updated_at for item in updates), default=None),
        )

    def update(self) -> UpdateReport:
        results = DataUpdater(
            self._storage,
            default_registry(pace=True),
            clock=lambda: datetime.now(timezone.utc),
        ).update_all()
        failures = tuple(item for item in results if item.status == FAILED)
        return UpdateReport(
            sum(item.status == UPDATED for item in results),
            len(failures),
            sum(item.status == SKIPPED for item in results),
            failures[:_LIMIT],
        )


def _run_line(item: RunSummary, symbols: dict[AssetId, str]) -> RunLine:
    return RunLine(
        item.run_id,
        item.asset_id,
        symbols.get(item.asset_id, item.asset_id.value),
        item.strategy_name,
        item.metrics.net_profit,
        item.created_at,
    )


def _event_line(
    item: AlertEvent,
    symbols: dict[AssetId, str],
    names: dict[str, str],
) -> EventLine:
    return EventLine(
        item.event_id,
        item.rule_id,
        names.get(item.rule_id, item.rule_id),
        item.asset_id,
        symbols.get(item.asset_id, item.asset_id.value),
        item.bar_time,
    )


def _relevant(storage: Storage) -> tuple[Asset, ...]:
    seen: list[AssetId] = []
    for name in ("portfolio", "paper"):
        for lot in storage.manual.load(name).lots:
            if lot.asset_id not in seen:
                seen.append(lot.asset_id)
    for run in storage.runs.list_runs():
        if run.asset_id not in seen:
            seen.append(run.asset_id)
    for event in storage.alerts.events():
        if event.asset_id not in seen:
            seen.append(event.asset_id)
    assets = []
    for asset_id in seen:
        asset = storage.assets.get(asset_id)
        if asset is not None:
            assets.append(asset)
    return tuple(sorted(assets, key=lambda item: item.symbol)[:_LIMIT])


def _configured(name: str) -> bool:
    return all(os.environ.get(key, "").strip() for key in _KEYS[name])
