"""Tests for initial and incremental market-data updates."""

from datetime import datetime, timezone

from app.application.data_update import FAILED, SKIPPED, UPDATED, DataUpdater
from app.domain.assets.asset import Asset, AssetType
from app.domain.assets.mapping import SymbolMapping
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import open_storage

_NOW = datetime(2026, 10, 15, 12, tzinfo=timezone.utc)


class FakeRegistry:
    def __init__(
        self, responses: dict[tuple[str, str], tuple[Bar, ...] | Exception]
    ) -> None:
        self._responses = responses
        self.calls: list[tuple[str, str, datetime | None, datetime | None]] = []

    def fetch(
        self,
        asset: Asset,
        mapping: SymbolMapping,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> tuple[Bar, ...]:
        self.calls.append((asset.symbol, mapping.timeframe.value, start, end))
        result = self._responses[(asset.symbol, mapping.timeframe.value)]
        if isinstance(result, Exception):
            raise result
        return result


def _asset(symbol: str, *, active: bool = True) -> Asset:
    return Asset(
        asset_id=AssetId.parse(f"asset-{symbol.lower()}"),
        symbol=symbol,
        name=symbol,
        asset_type=AssetType.STOCK,
        currency=Currency.parse("USD"),
        active=active,
    )


def _mapping(
    asset: Asset, provider: str, timeframe: Timeframe = Timeframe.DAILY
) -> SymbolMapping:
    return SymbolMapping(
        asset_id=asset.asset_id,
        provider=provider,
        provider_symbol=asset.symbol,
        timeframe=timeframe,
        priority=1,
    )


def _bar(asset: Asset, day: int, source: str = "yfinance", close: str = "105") -> Bar:
    return Bar(
        asset_id=asset.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2024, 1, day, tzinfo=timezone.utc),
        open=Money.of("100", "USD"),
        high=Money.of("110", "USD"),
        low=Money.of("90", "USD"),
        close=Money.of(close, "USD"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source=source,
    )


def test_update_loads_active_series_and_isolates_failures(tmp_path) -> None:
    apple = _asset("AAPL")
    inactive = _asset("MSFT", active=False)
    first = _bar(apple, 2)
    second = _bar(apple, 3)
    registry = FakeRegistry({("AAPL", "1day"): (first, second)})
    with open_storage(tmp_path) as storage:
        storage.assets.insert(apple)
        storage.assets.insert(inactive)
        storage.mappings.insert(_mapping(apple, "yfinance"))
        results = DataUpdater(storage, registry, clock=lambda: _NOW).update_all()
        stored = storage.read_bars(apple.asset_id, Timeframe.DAILY, Adjustment.SPLIT)
        logged = storage.updates.get(apple.asset_id, Timeframe.DAILY, Adjustment.SPLIT)

    assert [(item.asset_id.value, item.timeframe, item.status) for item in results] == [
        ("asset-aapl", Timeframe.DAILY, UPDATED),
        ("asset-aapl", Timeframe.H4, FAILED),
        ("asset-msft", Timeframe.DAILY, SKIPPED),
        ("asset-msft", Timeframe.H4, SKIPPED),
    ]
    assert registry.calls == [("AAPL", "1day", None, _NOW)]
    assert stored == (first, second)
    assert logged is not None
    assert logged.bar_count == 2
    assert logged.source == "yfinance"
    assert logged.updated_at == _NOW


def test_update_refreshes_the_tail_and_keeps_older_bars(tmp_path) -> None:
    apple = _asset("AAPL")
    older = _bar(apple, 2)
    latest = _bar(apple, 3)
    ignored = _bar(apple, 1)
    refreshed = _bar(apple, 3, close="108")
    added = _bar(apple, 4)
    registry = FakeRegistry({("AAPL", "1day"): (ignored, refreshed, added)})
    with open_storage(tmp_path) as storage:
        storage.assets.insert(apple)
        storage.mappings.insert(_mapping(apple, "yfinance"))
        storage.write_bars((older, latest))
        result = DataUpdater(storage, registry, clock=lambda: _NOW).update_series(
            apple, Timeframe.DAILY
        )
        stored = storage.read_bars(apple.asset_id, Timeframe.DAILY, Adjustment.SPLIT)

    assert registry.calls == [("AAPL", "1day", latest.timestamp, _NOW)]
    assert stored == (older, refreshed, added)
    assert result.status == UPDATED
    assert result.bar_count == 2


def test_update_does_not_switch_the_stored_provider(tmp_path) -> None:
    apple = _asset("AAPL")
    existing = _bar(apple, 2, source="yfinance")
    registry = FakeRegistry({})
    with open_storage(tmp_path) as storage:
        storage.assets.insert(apple)
        storage.mappings.insert(_mapping(apple, "alpaca"))
        storage.write_bars((existing,))
        result = DataUpdater(storage, registry, clock=lambda: _NOW).update_series(
            apple, Timeframe.DAILY
        )
        stored = storage.read_bars(apple.asset_id, Timeframe.DAILY, Adjustment.SPLIT)

    assert registry.calls == []
    assert stored == (existing,)
    assert result.status == FAILED
    assert "yfinance" in result.error
    assert "alpaca" in result.error
