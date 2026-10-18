"""Alert rules fire once per daily bar."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import open_storage

_ASSET = Asset(
    asset_id=AssetId.parse("asset-demo"),
    symbol="DEMO",
    name="Demo-Serie",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)


def _bar(day: int, close: str) -> Bar:
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2026, 10, day, tzinfo=timezone.utc),
        open=Money.of(close, "EUR"),
        high=Money.of(close, "EUR"),
        low=Money.of(close, "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def test_alert_fires_once_for_the_last_daily_bar(tmp_path) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    storage.write_bars((_bar(15, "90"), _bar(16, "110")))
    app = create_app(storage)

    with TestClient(app) as client:
        created = client.post(
            "/alerts/rules",
            json={
                "name": "Kurs hoch",
                "asset_id": "asset-demo",
                "combiner": "and",
                "conditions": [
                    {"left": "close", "operator": ">", "right_value": "100"},
                    {"left": "close", "operator": "<", "right_value": "120"},
                ],
            },
        )
        assert created.status_code == 200
        rule_id = created.json()["rule_id"]

        first = client.post("/alerts/evaluate")
        assert first.status_code == 200
        assert len(first.json()) == 1
        assert first.json()[0]["bar_time"].startswith("2026-10-16")
        assert client.post("/alerts/evaluate").json() == []

        paused = client.post(f"/alerts/rules/{rule_id}/toggle")
        assert paused.json()["enabled"] is False

        missed = client.post(
            "/alerts/rules",
            json={
                "name": "Zu hoch",
                "asset_id": "asset-demo",
                "combiner": "or",
                "conditions": [
                    {"left": "close", "operator": ">", "right_value": "1000"},
                ],
            },
        )
        assert missed.status_code == 200
        assert client.post("/alerts/evaluate").json() == []

        listed = client.get("/alerts").json()
        assert [item["name"] for item in listed["rules"]] == ["Kurs hoch", "Zu hoch"]
        assert len(listed["events"]) == 1
        assert (
            client.post(
                "/alerts/rules",
                json={
                    "name": "Leer",
                    "asset_id": "asset-demo",
                    "combiner": "and",
                    "conditions": [],
                },
            ).status_code
            == 422
        )
