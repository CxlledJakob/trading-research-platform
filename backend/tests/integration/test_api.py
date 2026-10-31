"""REST use cases over a temporary storage root."""

import csv
import sqlite3
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.application.research import Research
from app.domain.assets.asset import Asset, AssetType
from app.domain.assets.mapping import SymbolMapping
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import open_storage
from app.infrastructure.storage.updates import SeriesUpdate

_ASSET = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="Siemens",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)


def _bar(day: int, close: str) -> Bar:
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2024, 1, day, tzinfo=timezone.utc),
        open=Money.of("100", "EUR"),
        high=Money.of("110", "EUR"),
        low=Money.of("100", "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def test_research_api_runs_a_backtest_and_keeps_it(tmp_path) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    storage.write_bars((_bar(1, "100"), _bar(2, "110")))
    app = create_app(storage)

    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assets = client.get("/assets").json()
        assert assets[0]["symbol"] == "SIE"
        assert client.get("/assets/missing").status_code == 404
        bars = client.get("/assets/asset-sie/bars").json()
        assert bars["adjustment"] == "split"
        assert len(bars["bars"]) == 2
        analysis = client.get("/assets/asset-sie/analysis").json()
        assert analysis["points"][0]["sma_50"] is None
        assert analysis["points"][0]["close"] == "100"
        names = {item["name"] for item in client.get("/strategies").json()}
        assert names == {"sma_cross", "protected_entry"}
        profiles = {
            item["name"]: item
            for item in client.get("/cost-profiles", params={"currency": "EUR"}).json()
        }
        assert profiles["ing"]["fixed"] == "4.90"
        assert profiles["ing"]["maximum"] == "69.90"
        created = client.post(
            "/backtests",
            json={
                "asset_id": "asset-sie",
                "strategy": "protected_entry",
                "parameters": {"stop": "90"},
                "sizing": {"method": "fixed_units", "units": "1"},
                "costs": {"preset": "zero"},
            },
        )
        assert created.status_code == 200
        body = created.json()
        assert body["run"]["metrics"]["net_profit"] == "10"
        assert body["run"]["metrics"]["ending"] == "10010"
        assert body["run"]["closed_at_end"] is True
        assert body["journal"][0]["exit_role"] == "end"
        assert body["journal"][0]["net_pnl"] == "10"
        assert len(body["equity"]) == 2
        assert body["run"]["metrics"]["profit_factor"] is None
        run_id = body["run"]["run_id"]
        assert (
            client.get(f"/backtests/{run_id}").json()["journal"][0]["net_pnl"] == "10"
        )
        listed = client.get("/backtests").json()
        assert listed[0]["run_id"] == run_id
        assert listed[0]["csv_summary"].startswith("exports/")
        downloaded = client.get(f"/backtests/{run_id}/csv/summary")
        assert downloaded.status_code == 200
        assert "net_profit" in downloaded.text
        assert client.get(f"/backtests/{run_id}/csv/nope").status_code == 422
        mixed = client.post(
            "/backtests",
            json={
                "asset_id": "asset-sie",
                "strategy": "protected_entry",
                "parameters": {"stop": "90"},
                "sizing": {"method": "fixed_units", "units": "1"},
                "costs": {"preset": "zero", "fixed": "1"},
            },
        )
        assert mixed.status_code == 422
        connection = sqlite3.connect(tmp_path / "platform.sqlite")
        journal_count = connection.execute(
            "SELECT COUNT(*) FROM backtest_journal"
        ).fetchone()[0]
        equity_count = connection.execute(
            "SELECT COUNT(*) FROM backtest_equity"
        ).fetchone()[0]
        connection.close()
        assert journal_count == 1
        assert equity_count == 2
        summary_path = tmp_path / body["run"]["csv_summary"]
        with summary_path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.reader(handle))
        values = dict(zip(rows[0], rows[1], strict=True))
        assert values["net_profit"] == "10"


def test_watchlist_uses_the_last_daily_close(tmp_path) -> None:
    storage = open_storage(tmp_path)
    priced = Asset(
        asset_id=AssetId.parse("asset-sie"),
        symbol="SIE",
        name="Siemens",
        asset_type=AssetType.STOCK,
        currency=Currency.parse("EUR"),
    )
    empty = Asset(
        asset_id=AssetId.parse("asset-empty"),
        symbol="EMPTY",
        name="Ohne Bars",
        asset_type=AssetType.STOCK,
        currency=Currency.parse("EUR"),
        active=False,
    )
    storage.assets.insert(priced)
    storage.assets.insert(empty)
    storage.write_bars((_bar(1, "100"), _bar(2, "110")))
    app = create_app(storage)

    with TestClient(app) as client:
        body = client.get("/watchlist").json()

    assert [item["symbol"] for item in body["items"]] == ["EMPTY", "SIE"]
    blank, row = body["items"]
    assert blank["price"] is None
    assert blank["daily_change"] is None
    assert row["price"] == "110"
    assert row["daily_change"] == "0.1"
    assert row["daily_change_amount"] == "10"
    assert row["macd"] is None
    assert row["sma_200"] is None
    assert row["trend"] is None
    assert row["currency"] == "EUR"


def test_second_watchlist_uses_the_cache(tmp_path, monkeypatch) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    storage.write_bars((_bar(1, "100"), _bar(2, "110")))
    research = Research(storage)
    first = research.watchlist()

    def fail(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("series was read again")

    monkeypatch.setattr(storage, "read_closes", fail)
    second = research.watchlist()

    assert second.items[0].price == first.items[0].price == Money.of("110", "EUR")


def test_research_query_lists_only_a_curated_asset(tmp_path) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(
        Asset(
            asset_id=AssetId.parse("asset-aapl"),
            symbol="AAPL",
            name="AAPL",
            asset_type=AssetType.STOCK,
            currency=Currency.parse("USD"),
        )
    )
    storage.assets.insert(_ASSET)
    storage.close()
    app = create_app(open_storage(tmp_path))

    with TestClient(app) as client:
        listed = client.get("/assets").json()
        research = client.get("/assets", params={"research": "true"}).json()

    assert {item["symbol"] for item in listed} == {"AAPL", "SIE"}
    assert [item["symbol"] for item in research] == ["AAPL"]
    assert research[0]["name"] == "Apple"
    assert research[0]["research_enabled"] is True
    assert research[0]["optimization_enabled"] is True
    assert research[0]["deep_intraday_enabled"] is False
    assert listed[1]["research_enabled"] is False


def test_a_deep_asset_imports_five_minute_bars_as_raw(tmp_path) -> None:
    storage = open_storage(tmp_path)
    ndx = Asset(
        asset_id=AssetId.parse("asset-ndx"),
        symbol="NDX",
        name="Nasdaq-100",
        asset_type=AssetType.INDEX,
        currency=Currency.parse("USD"),
        deep_intraday_enabled=True,
    )
    storage.assets.insert(ndx)
    storage.assets.insert(_ASSET)
    storage.write_bars(
        (
            Bar(
                asset_id=ndx.asset_id,
                timeframe=Timeframe.DAILY,
                timestamp=datetime(2024, 1, 15, tzinfo=timezone.utc),
                open=Money.of("100", "USD"),
                high=Money.of("110", "USD"),
                low=Money.of("90", "USD"),
                close=Money.of("105", "USD"),
                volume=Quantity.of("1"),
                adjustment=Adjustment.SPLIT,
                source="yfinance",
            ),
        )
    )
    app = create_app(storage)
    first = (
        "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n"
        "2024.01.15\t10:00\t100\t110\t90\t105\t50\t7\t1\n"
        "2024.01.15\t10:05\t105\t112\t100\t108\t40\t3\t1\n"
    )
    replacement = (
        "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n"
        "2024.01.15\t10:00\t100\t110\t90\t106\t50\t8\t1\n"
    )

    with TestClient(app) as client:
        rejected = client.post(
            "/assets/asset-sie/bars/import",
            json={"timezone": "Europe/Athens", "broker": "icmarkets", "csv": first},
        )
        created = client.post(
            "/assets/asset-ndx/bars/import",
            json={"timezone": "Europe/Athens", "broker": "icmarkets", "csv": first},
        )
        body = created.json()
        bars = client.get("/assets/asset-ndx/bars", params={"timeframe": "5min"}).json()
        daily = client.get("/assets/asset-ndx/bars").json()
        analysis = client.get(
            "/assets/asset-ndx/analysis", params={"timeframe": "5min"}
        )
        updated = client.post(
            "/assets/asset-ndx/bars/import",
            json={
                "timezone": "Europe/Athens",
                "broker": "icmarkets",
                "csv": replacement,
            },
        )
        replaced = client.get(
            "/assets/asset-ndx/bars", params={"timeframe": "5min"}
        ).json()
        other = client.post(
            "/assets/asset-ndx/bars/import",
            json={"timezone": "Europe/Athens", "broker": "pepperstone", "csv": first},
        )

    assert rejected.status_code == 422
    assert rejected.json()["detail"] == "five-minute data is limited to the deep assets"
    assert created.status_code == 200
    assert body["timeframe"] == "5min"
    assert body["adjustment"] == "raw"
    assert body["source"] == "csv:mt5:icmarkets"
    assert body["bar_count"] == 2
    assert bars["adjustment"] == "raw"
    assert bars["bars"][0]["timestamp"].startswith("2024-01-15T08:00:00")
    assert bars["bars"][0]["volume"] == "7"
    assert bars["bars"][0]["source"] == "csv:mt5:icmarkets"
    assert daily["adjustment"] == "split"
    assert daily["bars"][0]["source"] == "yfinance"
    assert analysis.status_code == 200
    assert updated.status_code == 200
    assert updated.json()["bar_count"] == 2
    assert replaced["bars"][0]["close"] == "106"
    assert replaced["bars"][1]["close"] == "108"
    assert other.status_code == 422
    assert other.json()["detail"] == "this series already belongs to another source"


def test_data_health_reports_a_rejected_bar_without_blocking_a_backtest(
    tmp_path,
) -> None:
    storage = open_storage(tmp_path)
    apple = Asset(
        asset_id=AssetId.parse("asset-aapl"),
        symbol="AAPL",
        name="AAPL",
        asset_type=AssetType.STOCK,
        currency=Currency.parse("USD"),
    )
    bayn = Asset(
        asset_id=AssetId.parse("asset-bayn"),
        symbol="BAYN",
        name="BAYN",
        asset_type=AssetType.STOCK,
        currency=Currency.parse("EUR"),
    )
    storage.assets.insert(apple)
    storage.assets.insert(bayn)
    storage.mappings.insert(
        SymbolMapping(
            asset_id=apple.asset_id,
            provider="yfinance",
            provider_symbol="AAPL",
            timeframe=Timeframe.DAILY,
            priority=1,
        )
    )
    storage.write_bars(
        (
            _priced(apple, 19, "100"),
            _priced(apple, 20, "110"),
        )
    )
    storage.updates.save(_update(apple, Timeframe.DAILY, "updated", ""))
    storage.updates.save(
        _update(apple, Timeframe.H4, "failed", "no symbol mapping for this timeframe")
    )
    storage.updates.save(
        _update(bayn, Timeframe.DAILY, "failed", "high must cover open and close")
    )
    app = create_app(storage)

    with TestClient(app) as client:
        body = client.get("/data-health").json()
        ran = client.post(
            "/backtests",
            json={
                "asset_id": "asset-aapl",
                "strategy": "protected_entry",
                "parameters": {"stop": "90"},
                "sizing": {"method": "fixed_units", "units": "1"},
                "costs": {"preset": "zero"},
            },
        )
        missing = client.post(
            "/backtests",
            json={
                "asset_id": "asset-bayn",
                "strategy": "protected_entry",
                "parameters": {"stop": "90"},
                "sizing": {"method": "fixed_units", "units": "1"},
                "costs": {"preset": "zero"},
            },
        )

    rows = {(row["symbol"], row["timeframe"]): row for row in body}
    assert rows[("BAYN", "1day")]["status"] == "error"
    assert rows[("BAYN", "1day")]["checks"][0]["detail"] == (
        "high must cover open and close"
    )
    assert ("AAPL", "4h") not in rows
    assert rows[("AAPL", "1day")]["status"] == "warning"
    assert ran.status_code == 200
    assert missing.status_code == 404


def _priced(asset: Asset, day: int, close: str) -> Bar:
    return Bar(
        asset_id=asset.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2026, 10, day, tzinfo=timezone.utc),
        open=Money.of("100", asset.currency.code),
        high=Money.of("110", asset.currency.code),
        low=Money.of("90", asset.currency.code),
        close=Money.of(close, asset.currency.code),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="yfinance",
    )


def _update(
    asset: Asset, timeframe: Timeframe, status: str, error: str
) -> SeriesUpdate:
    return SeriesUpdate(
        asset_id=asset.asset_id,
        timeframe=timeframe,
        adjustment=Adjustment.SPLIT,
        source="yfinance",
        updated_at=datetime(2026, 10, 21, tzinfo=timezone.utc),
        bar_count=0,
        status=status,
        error=error,
    )
