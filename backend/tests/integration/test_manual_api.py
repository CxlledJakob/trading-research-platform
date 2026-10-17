"""Manual portfolio and paper accounts stay separate."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import open_storage

_EUR = Asset(
    asset_id=AssetId.parse("asset-demo"),
    symbol="DEMO",
    name="Demo-Serie",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)
_USD = Asset(
    asset_id=AssetId.parse("asset-usd"),
    symbol="USD",
    name="Dollar-Serie",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("USD"),
)


def _bar(asset: Asset, close: str) -> Bar:
    return Bar(
        asset_id=asset.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2026, 10, 16, tzinfo=timezone.utc),
        open=Money.of(close, asset.currency.code),
        high=Money.of(close, asset.currency.code),
        low=Money.of(close, asset.currency.code),
        close=Money.of(close, asset.currency.code),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def test_manual_accounts_do_not_share_trades(tmp_path) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(_EUR)
    storage.assets.insert(_USD)
    storage.write_bars((_bar(_EUR, "110"),))
    storage.write_bars((_bar(_USD, "110"),))
    app = create_app(storage)

    with TestClient(app) as client:
        portfolio = client.get("/accounts/portfolio").json()
        paper = client.get("/accounts/paper").json()
        assert portfolio["cash"] == "10000"
        assert paper["cash"] == "10000"
        assert portfolio["rates"][0] == {"currency": "EUR", "eur_per_unit": "1"}

        bought = client.post(
            "/accounts/portfolio/trades",
            json={
                "asset_id": "asset-demo",
                "side": "buy",
                "quantity": "2",
                "price": "100",
                "fee": "1",
            },
        )
        assert bought.status_code == 200
        body = bought.json()
        assert body["cash"] == "9799"
        assert body["positions"][0]["value_eur"] == "220"
        assert body["total_eur"] == "10019"
        assert client.get("/accounts/paper").json()["cash"] == "10000"

        missing = client.post(
            "/accounts/paper/trades",
            json={
                "asset_id": "asset-usd",
                "side": "buy",
                "quantity": "2",
                "price": "100",
            },
        )
        assert missing.status_code == 422
        assert "USD" in missing.json()["detail"]

        saved = client.post(
            "/fx-rates", json={"currency": "USD", "eur_per_unit": "0.5"}
        )
        assert saved.status_code == 200
        locked = client.post("/fx-rates", json={"currency": "EUR", "eur_per_unit": "2"})
        assert locked.status_code == 422

        foreign = client.post(
            "/accounts/paper/trades",
            json={
                "asset_id": "asset-usd",
                "side": "buy",
                "quantity": "2",
                "price": "100",
            },
        )
        assert foreign.status_code == 200
        assert foreign.json()["cash"] == "9900"
        assert foreign.json()["total_eur"] == "10010"
        assert client.get("/accounts/portfolio").json()["cash"] == "9799"

        changed = client.post(
            "/fx-rates", json={"currency": "USD", "eur_per_unit": "0.8"}
        )
        assert changed.status_code == 200
        marked = client.get("/accounts/paper").json()
        assert marked["cash"] == "9900"
        assert marked["positions"][0]["value_eur"] == "176"
        assert marked["total_eur"] == "10076"
