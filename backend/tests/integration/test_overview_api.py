"""Dashboard and settings read the local books without a provider call."""

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.money import Currency
from app.infrastructure.storage import open_storage

_ASSET = Asset(
    asset_id=AssetId.parse("asset-aapl"),
    symbol="AAPL",
    name="AAPL",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("USD"),
    country="US",
)


def test_dashboard_and_settings_stay_local(tmp_path) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    app = create_app(storage)

    with TestClient(app) as client:
        dashboard = client.get("/dashboard")
        assert dashboard.status_code == 200
        body = dashboard.json()
        assert body["asset_count"] == 1
        assert body["portfolio_cash"] == "10000"
        assert body["paper_cash"] == "10000"
        assert body["relevant"] == []

        settings = client.get("/settings")
        assert settings.status_code == 200
        names = {item["name"]: item for item in settings.json()["providers"]}
        assert names["yfinance"]["configured"] is True
        assert names["yfinance"]["mappings"] == 0
        assert settings.json()["last_update"] is None

        updated = client.post("/data-update")
        assert updated.status_code == 200
        report = updated.json()
        assert report["updated"] == 0
        assert report["failed"] == 2
        assert "mapping" in report["failures"][0]["error"]

        after = client.get("/settings").json()
        assert after["last_update"][:19] == report["failures"][0]["updated_at"][:19]
