"""Pinned results for one synthetic strategy run.

These numbers are the V1 backtest. A change here is a change in execution
semantics and has to be explained.
"""

import time
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import open_storage

_ASSET = Asset(
    asset_id=AssetId.parse("asset-pin"),
    symbol="PIN",
    name="Pin-Serie",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)
_START = datetime(2024, 1, 1, tzinfo=timezone.utc)


def _bar(offset: int, close: str) -> Bar:
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=_START + timedelta(days=offset),
        open=Money.of(close, "EUR"),
        high=Money.of(close, "EUR"),
        low=Money.of(close, "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def _closes(count: int) -> tuple[str, ...]:
    return tuple("120" if 20 <= day % 60 < 40 else "80" for day in range(count))


def test_sma_cross_on_the_stored_series_keeps_its_result(tmp_path) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    storage.write_bars(tuple(_bar(day, close) for day, close in enumerate(_closes(80))))
    app = create_app(storage)

    with TestClient(app) as client:
        created = client.post(
            "/backtests",
            json={
                "asset_id": "asset-pin",
                "strategy": "sma_cross",
                "parameters": {"period": 5},
                "sizing": {"method": "fixed_units", "units": "1", "compounding": False},
                "costs": {"preset": "zero"},
            },
        )
        assert created.status_code == 200
        metrics = created.json()["run"]["metrics"]
        assert metrics["trades"] == 1
        assert metrics["net_profit"] == "-40"
        assert metrics["ending"] == "9960"
        assert created.json()["run"]["closed_at_end"] is False


def test_five_years_of_daily_bars_stay_within_the_local_budget(tmp_path) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    storage.write_bars(
        tuple(_bar(day, close) for day, close in enumerate(_closes(1260)))
    )
    app = create_app(storage)

    with TestClient(app) as client:
        started = time.perf_counter()
        created = client.post(
            "/backtests",
            json={
                "asset_id": "asset-pin",
                "strategy": "sma_cross",
                "parameters": {"period": 50},
                "sizing": {"method": "fixed_units", "units": "1", "compounding": False},
                "costs": {"preset": "zero"},
            },
        )
        elapsed = time.perf_counter() - started

    assert created.status_code == 200
    metrics = created.json()["run"]["metrics"]
    assert metrics["trades"] == 20
    assert metrics["net_profit"] == "-800"
    assert metrics["ending"] == "9200"
    assert elapsed < 5
