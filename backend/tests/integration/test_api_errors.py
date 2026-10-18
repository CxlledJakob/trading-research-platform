"""API answers for missing data and rejected requests."""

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


def _bar() -> Bar:
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2026, 10, 16, tzinfo=timezone.utc),
        open=Money.of("100", "EUR"),
        high=Money.of("100", "EUR"),
        low=Money.of("100", "EUR"),
        close=Money.of("100", "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def test_rejected_requests_keep_a_string_detail(tmp_path) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    storage.write_bars((_bar(),))
    app = create_app(storage)

    with TestClient(app, raise_server_exceptions=False) as client:
        missing = client.get("/assets/missing")
        assert missing.status_code == 404
        assert isinstance(missing.json()["detail"], str)

        invalid = client.post(
            "/alerts/rules",
            json={
                "name": "Kurs",
                "asset_id": "asset-demo",
                "combiner": "xor",
                "conditions": [
                    {"left": "close", "operator": ">", "right_value": "1"},
                ],
            },
        )
        assert invalid.status_code == 422
        assert isinstance(invalid.json()["detail"], str)

        unknown = client.get("/accounts/savings")
        assert unknown.status_code == 422
        assert unknown.json()["detail"] == "Unbekanntes Konto."
