"""WP22 watchlist board, starter taxonomy, and taxonomy edit over the API."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.application.research import Research
from app.application.watchlist_cache import cache_path, load_cache, save_cache
from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import open_storage

_SIE = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="SIE",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)
_START = datetime(2024, 1, 1, tzinfo=timezone.utc)


def _bar(moment: datetime, close: str, timeframe: Timeframe) -> Bar:
    price = Money.of(close, "EUR")
    return Bar(
        asset_id=_SIE.asset_id,
        timeframe=timeframe,
        timestamp=moment,
        open=price,
        high=price,
        low=price,
        close=price,
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def _daily(count: int) -> tuple[Bar, ...]:
    return tuple(
        _bar(_START + timedelta(days=index), str(100 + index), Timeframe.DAILY)
        for index in range(count)
    )


def _seeded(tmp_path):
    storage = open_storage(tmp_path)
    storage.assets.insert(_SIE)
    storage.close()
    return open_storage(tmp_path)


def test_opening_storage_applies_the_starter_taxonomy_once(tmp_path) -> None:
    storage = _seeded(tmp_path)
    seeded = storage.assets.get_by_symbol("SIE")
    assert seeded is not None
    storage.assets.update(
        Asset(
            asset_id=seeded.asset_id,
            symbol=seeded.symbol,
            name=seeded.name,
            asset_type=seeded.asset_type,
            currency=seeded.currency,
        )
    )
    storage.close()
    reopened = open_storage(tmp_path)
    cleared = reopened.assets.get_by_symbol("SIE")
    reopened.close()

    assert seeded.name == "Siemens"
    assert seeded.country == "DE"
    assert seeded.exchange == "XETRA"
    assert seeded.sector == "Industrie"
    assert seeded.industry == "Industriekonglomerat"
    assert cleared is not None
    assert cleared.sector is None


def test_watchlist_returns_taxonomy_insights_and_the_chosen_spark(tmp_path) -> None:
    storage = _seeded(tmp_path)
    storage.write_bars(_daily(260))
    app = create_app(storage)

    with TestClient(app) as client:
        body = client.get("/watchlist", params={"range": "3m"}).json()
        default = client.get("/watchlist").json()
        rejected = client.get("/watchlist", params={"range": "2w"})

    row = body["items"][0]
    assert body["range"] == "3m"
    assert default["range"] == "1m"
    assert default["items"][0]["spark"]["range"] == "1m"
    assert rejected.status_code == 422
    assert row["price"] == "359"
    assert row["asset_type"] == "STOCK"
    assert row["country"] == "DE"
    assert row["exchange"] == "XETRA"
    assert row["sector"] == "Industrie"
    assert set(row["performance"]) == {"1w", "1m", "3m", "ytd", "1y"}
    assert row["performance"]["1y"] is None
    assert row["performance"]["1w"] is not None
    assert row["distance_sma_200"] is not None
    assert row["labels"][:2] == ["uptrend", "above_sma_200"]
    spark = row["spark"]
    assert spark["range"] == "3m"
    assert spark["timeframe"] == "1day"
    assert spark["closes"][-1] == "359"
    assert spark["change"] is not None


def test_five_days_prefers_four_hour_bars(tmp_path) -> None:
    storage = _seeded(tmp_path)
    storage.write_bars(_daily(30))
    research = Research(storage)
    daily_only = research.watchlist_board("5d")[0].spark
    storage.write_bars(
        tuple(
            _bar(_START + timedelta(hours=4 * index), str(50 + index), Timeframe.H4)
            for index in range(60)
        )
    )

    intraday = research.watchlist_board("5d")[0].spark

    assert daily_only is not None
    assert daily_only.timeframe is Timeframe.DAILY
    assert len(daily_only.closes) == 6
    assert intraday is not None
    assert intraday.timeframe is Timeframe.H4
    assert len(intraday.closes) == 31


def test_board_reuses_the_cache_and_recalculates_an_old_entry(
    tmp_path, monkeypatch
) -> None:
    storage = _seeded(tmp_path)
    storage.write_bars(_daily(260))
    research = Research(storage)
    first = research.watchlist_board("1y")[0]
    path = cache_path(storage.root)
    cache = load_cache(path)
    old = {key: dict(entry) for key, entry in cache.items()}
    for entry in old.values():
        entry.pop("insights", None)

    def fail(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("series was read again")

    with monkeypatch.context() as patch:
        patch.setattr(storage, "read_closes", fail)
        cached = research.watchlist_board("1y")[0]
    save_cache(path, old)
    rebuilt = research.watchlist_board("1y")[0]

    assert cached.insights == first.insights
    assert cached.spark == first.spark
    assert rebuilt.insights == first.insights


def test_taxonomy_edit_replaces_clears_and_stays_after_reopen(tmp_path) -> None:
    storage = _seeded(tmp_path)
    app = create_app(storage)

    with TestClient(app) as client:
        edited = client.put(
            "/assets/asset-sie/taxonomy",
            json={"country": "de", "exchange": "Tradegate", "sector": " "},
        )
        invalid = client.put("/assets/asset-sie/taxonomy", json={"country": "DEU"})
        missing = client.put("/assets/asset-none/taxonomy", json={})
        unknown = client.put("/assets/asset-sie/taxonomy", json={"isin": "x"})
    reopened = open_storage(tmp_path)
    stored = reopened.assets.get_by_symbol("SIE")
    reopened.close()

    assert edited.status_code == 200
    body = edited.json()
    assert body["country"] == "DE"
    assert body["exchange"] == "Tradegate"
    assert body["sector"] is None
    assert body["industry"] is None
    assert invalid.status_code == 422
    assert missing.status_code == 404
    assert unknown.status_code == 422
    assert stored is not None
    assert stored.exchange == "Tradegate"
    assert stored.sector is None


def test_labels_and_collections_stick_to_an_asset(tmp_path) -> None:
    storage = _seeded(tmp_path)
    app = create_app(storage)

    with TestClient(app) as client:
        label = client.post(
            "/watch-labels", json={"name": " Welle 2 ", "color": "pink"}
        )
        duplicate = client.post(
            "/watch-labels", json={"name": "welle 2", "color": "blue"}
        )
        blank = client.post("/watch-labels", json={"name": "  ", "color": "blue"})
        red = client.post("/watch-labels", json={"name": "Rot", "color": "red"})
        collection = client.post("/collections", json={"name": "Kern"})
        other = client.post("/collections", json={"name": "Beobachten"})
        label_id = label.json()["label_id"]
        collection_id = collection.json()["collection_id"]
        assigned = client.put(
            "/assets/asset-sie/labels", json={"label_ids": [label_id, label_id]}
        )
        joined = client.put(
            "/assets/asset-sie/collections",
            json={"collection_ids": [collection_id, other.json()["collection_id"]]},
        )
        unknown = client.put(
            "/assets/asset-sie/labels", json={"label_ids": ["missing-label"]}
        )
        extra = client.post(
            "/watch-labels", json={"name": "AI", "color": "blue", "icon": "x"}
        )
        board = client.get("/watchlist").json()
    reopened = open_storage(tmp_path)
    kept = reopened.marks.labels()
    reopened.close()

    assert label.status_code == 200
    assert label.json()["name"] == "Welle 2"
    assert label.json()["color"] == "pink"
    assert duplicate.status_code == 422
    assert blank.status_code == 422
    assert red.status_code == 422
    assert collection.status_code == 200
    assert assigned.status_code == 200
    assert assigned.json()["label_ids"] == [label_id]
    assert joined.status_code == 200
    assert joined.json()["collection_ids"] == [
        collection_id,
        other.json()["collection_id"],
    ]
    assert unknown.status_code == 422
    assert extra.status_code == 422
    row = board["items"][0]
    assert row["label_ids"] == [label_id]
    assert set(row["collection_ids"]) == {
        collection_id,
        other.json()["collection_id"],
    }
    assert board["labels"][0]["name"] == "Welle 2"
    assert [item["name"] for item in board["collections"]] == ["Kern", "Beobachten"]
    assert kept[0].name == "Welle 2"
