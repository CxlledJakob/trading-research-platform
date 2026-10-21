"""Tests for SQLite master data and Parquet bar series."""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.assets.mapping import SymbolMapping
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import StorageError, open_storage
from app.infrastructure.storage.schema import (
    ALERTS_SQL,
    EDGE_SQL,
    EXPERIMENT_SQL,
    LIBRARY_SQL,
    MANUAL_SQL,
    MONTE_SQL,
    OPTIMIZER_SQL,
    RUN_SOURCE_SQL,
    RUNS_SQL,
    SCHEMA_SQL,
    SERIES_UPDATES_SQL,
    SPLIT_SQL,
    UNIVERSE_SQL,
    WALK_SQL,
)
from app.infrastructure.storage.updates import SeriesUpdate


def _asset(symbol: str = "AAPL", currency: str = "USD") -> Asset:
    return Asset(
        asset_id=AssetId.parse(f"asset-{symbol.lower()}"),
        symbol=symbol,
        name=symbol,
        asset_type=AssetType.STOCK,
        currency=Currency.parse(currency),
        isin="US0378331005" if symbol == "AAPL" else None,
        country="US",
        exchange="XNAS",
    )


def _bar(
    asset: Asset,
    day: int,
    *,
    timeframe: Timeframe = Timeframe.DAILY,
    adjustment: Adjustment = Adjustment.RAW,
    source: str = "synthetic",
    currency: str | None = None,
) -> Bar:
    code = currency if currency is not None else asset.currency.code
    return Bar(
        asset_id=asset.asset_id,
        timeframe=timeframe,
        timestamp=datetime(2024, 1, day, 22, 0, tzinfo=timezone(timedelta(hours=2))),
        open=Money.of("100.50", code),
        high=Money.of("110", code),
        low=Money.of("90.25", code),
        close=Money.of("105", code),
        volume=Quantity.of("0.125"),
        adjustment=adjustment,
        source=source,
    )


def test_asset_roundtrip_keeps_the_identity(tmp_path) -> None:
    asset = _asset()
    with open_storage(tmp_path) as storage:
        storage.assets.insert(asset)
        stored = storage.assets.get(asset.asset_id)
        renamed = Asset(
            asset_id=asset.asset_id,
            symbol=asset.symbol,
            name="Apple Inc.",
            asset_type=asset.asset_type,
            currency=asset.currency,
            active=False,
            isin=asset.isin,
            country=asset.country,
            exchange=asset.exchange,
        )
        storage.assets.update(renamed)

        assert stored == asset
        assert storage.assets.get(asset.asset_id) == renamed
        assert storage.assets.get_by_symbol("AAPL") == renamed


def test_duplicate_symbol_and_missing_update_are_rejected(tmp_path) -> None:
    original = _asset()
    other = Asset(
        asset_id=AssetId.parse("asset-msft"),
        symbol="MSFT",
        name="Microsoft",
        asset_type=AssetType.STOCK,
        currency=Currency.parse("USD"),
    )
    with open_storage(tmp_path) as storage:
        storage.assets.insert(original)
        storage.assets.insert(other)
        with pytest.raises(StorageError, match="symbol already exists"):
            storage.assets.insert(
                Asset(
                    asset_id=AssetId.parse("asset-aapl-2"),
                    symbol="AAPL",
                    name="Other",
                    asset_type=AssetType.STOCK,
                    currency=Currency.parse("USD"),
                )
            )
        with pytest.raises(StorageError, match="does not exist"):
            storage.assets.update(
                Asset(
                    asset_id=AssetId.parse("asset-missing"),
                    symbol="MISSING",
                    name="Missing",
                    asset_type=AssetType.ETF,
                    currency=Currency.parse("EUR"),
                )
            )


def test_symbol_mapping_is_stored_apart_from_the_asset(tmp_path) -> None:
    asset = _asset("SIE", "EUR")
    first = SymbolMapping(
        asset_id=asset.asset_id,
        provider="yfinance",
        provider_symbol="SIE.DE",
        timeframe=Timeframe.DAILY,
        priority=2,
    )
    second = SymbolMapping(
        asset_id=asset.asset_id,
        provider="twelvedata",
        provider_symbol="SIE",
        timeframe=Timeframe.H4,
        priority=1,
        market="XETR",
    )
    with open_storage(tmp_path) as storage:
        with pytest.raises(StorageError, match="asset does not exist"):
            storage.mappings.insert(first)
        storage.assets.insert(asset)
        storage.mappings.insert(second)
        storage.mappings.insert(first)
        with pytest.raises(StorageError, match="already exists"):
            storage.mappings.insert(first)

        stored = storage.mappings.list_for_asset(asset.asset_id)

    assert stored == (second, first)
    assert stored[0].provider_symbol == "SIE"
    assert stored[1].provider_symbol == "SIE.DE"


def test_bars_roundtrip_in_utc_and_reject_conflicts(tmp_path) -> None:
    asset = _asset()
    later = _bar(asset, 3, source="synthetic-b")
    earlier = _bar(asset, 2, source="synthetic-a")
    with open_storage(tmp_path) as storage:
        storage.assets.insert(asset)
        storage.write_bars((later, earlier))
        stored = storage.read_bars(asset.asset_id, Timeframe.DAILY, Adjustment.RAW)
        with pytest.raises(StorageError, match="already exists"):
            storage.write_bars((_bar(asset, 2),))
        after_conflict = storage.read_bars(
            asset.asset_id, Timeframe.DAILY, Adjustment.RAW
        )
        storage.write_bars((_bar(asset, 4),))

        assert stored == (earlier, later)
        assert stored[0].timestamp == datetime(2024, 1, 2, 20, 0, tzinfo=timezone.utc)
        assert stored[0].open == Money.of("100.50", "USD")
        assert stored[0].volume == Quantity.of("0.125")
        assert stored[0].source == "synthetic-a"
        assert after_conflict == stored
        assert (
            len(storage.read_bars(asset.asset_id, Timeframe.DAILY, Adjustment.RAW)) == 3
        )


def test_read_range_and_separate_series(tmp_path) -> None:
    asset = _asset()
    daily = _bar(asset, 2)
    intraday = _bar(asset, 2, timeframe=Timeframe.H4, adjustment=Adjustment.SPLIT)
    with open_storage(tmp_path) as storage:
        storage.assets.insert(asset)
        storage.write_bars((daily,))
        storage.write_bars((intraday,))
        selected = storage.read_bars(
            asset.asset_id,
            Timeframe.DAILY,
            Adjustment.RAW,
            start=datetime(2024, 1, 2, 20, 0, tzinfo=timezone.utc),
            end=datetime(2024, 1, 2, 20, 0, tzinfo=timezone.utc),
        )
        empty = storage.read_bars(
            asset.asset_id,
            Timeframe.DAILY,
            Adjustment.RAW,
            start=datetime(2024, 2, 1, tzinfo=timezone.utc),
        )

    assert selected == (daily,)
    assert empty == ()
    assert intraday.adjustment is Adjustment.SPLIT
    loaded = storage.read_closes(asset.asset_id, Timeframe.DAILY, Adjustment.RAW)
    stored = storage.read_bars(asset.asset_id, Timeframe.DAILY, Adjustment.RAW)
    assert loaded.currency == "USD"
    assert loaded.closes == tuple(bar.close.amount for bar in stored)
    assert loaded.as_of == stored[-1].timestamp
    missing = storage.read_closes(asset.asset_id, Timeframe.DAILY, Adjustment.SPLIT)
    assert missing.currency == ""
    assert missing.closes == ()
    assert missing.as_of is None


def test_unknown_asset_and_wrong_currency_write_nothing(tmp_path) -> None:
    asset = _asset("SIE", "EUR")
    with open_storage(tmp_path) as storage:
        with pytest.raises(StorageError, match="asset does not exist"):
            storage.write_bars((_bar(asset, 2),))
        storage.assets.insert(asset)
        with pytest.raises(ValueError, match="asset currency"):
            storage.write_bars((_bar(asset, 2, currency="USD"),))
        assert storage.read_bars(asset.asset_id, Timeframe.DAILY, Adjustment.RAW) == ()

    assert list((tmp_path / "market").rglob("*.parquet")) == []


def test_asset_id_with_a_colon_is_not_a_directory_name(tmp_path) -> None:
    asset = Asset(
        asset_id=AssetId.parse("asset:sie"),
        symbol="SIE",
        name="Siemens",
        asset_type=AssetType.STOCK,
        currency=Currency.parse("EUR"),
    )
    with open_storage(tmp_path) as storage:
        storage.assets.insert(asset)
        with pytest.raises(StorageError, match="directory name"):
            storage.write_bars((_bar(asset, 2, currency="EUR"),))


def test_upsert_refreshes_the_latest_bar_and_keeps_older_bars(tmp_path) -> None:
    asset = _asset()
    first = _bar(asset, 2)
    second = _bar(asset, 3)
    refreshed = Bar(
        asset_id=second.asset_id,
        timeframe=second.timeframe,
        timestamp=second.timestamp,
        open=second.open,
        high=second.high,
        low=second.low,
        close=Money.of("108", "USD"),
        volume=second.volume,
        adjustment=second.adjustment,
        source=second.source,
    )
    added = _bar(asset, 4)
    with open_storage(tmp_path) as storage:
        storage.assets.insert(asset)
        storage.write_bars((first, second))
        storage.upsert_bars((refreshed, added))
        stored = storage.read_bars(asset.asset_id, Timeframe.DAILY, Adjustment.RAW)
        with pytest.raises(StorageError, match="source"):
            storage.upsert_bars((_bar(asset, 4, source="alpaca"),))
        after_reject = storage.read_bars(
            asset.asset_id, Timeframe.DAILY, Adjustment.RAW
        )

    assert stored[0] == first
    assert stored[1].close == Money.of("108", "USD")
    assert stored[2] == added
    assert after_reject == stored


def test_version_1_database_gains_the_update_log(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA_SQL)
    connection.execute("PRAGMA user_version = 1")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    table = connection.execute(
        "SELECT name FROM sqlite_master WHERE name = 'series_updates'"
    ).fetchone()
    runs = connection.execute(
        "SELECT name FROM sqlite_master WHERE name = 'backtest_runs'"
    ).fetchone()
    connection.close()

    assert version == 15
    assert table is not None
    assert runs is not None


def test_version_2_database_gains_the_run_tables(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA_SQL + SERIES_UPDATES_SQL)
    connection.execute("PRAGMA user_version = 2")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    table = connection.execute(
        "SELECT name FROM sqlite_master WHERE name = 'backtest_runs'"
    ).fetchone()
    connection.close()

    assert version == 15
    assert table is not None


def test_version_3_database_gains_the_manual_accounts(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA_SQL + SERIES_UPDATES_SQL + RUNS_SQL)
    connection.execute("PRAGMA user_version = 3")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    cash = connection.execute(
        "SELECT cash FROM manual_accounts WHERE name = 'portfolio'"
    ).fetchone()
    rate = connection.execute(
        "SELECT eur_per_unit FROM fx_rates WHERE currency = 'EUR'"
    ).fetchone()
    connection.close()

    assert version == 15
    assert cash[0] == "10000"
    assert rate[0] == "1"


def test_version_4_database_gains_the_alert_tables(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA_SQL + SERIES_UPDATES_SQL + RUNS_SQL + MANUAL_SQL)
    connection.execute("PRAGMA user_version = 4")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    table = connection.execute(
        "SELECT name FROM sqlite_master WHERE name = 'alert_rules'"
    ).fetchone()
    connection.close()

    assert version == 15
    assert table is not None


def test_version_5_database_gains_the_strategy_source(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL + SERIES_UPDATES_SQL + RUNS_SQL + MANUAL_SQL + ALERTS_SQL
    )
    connection.execute("PRAGMA user_version = 5")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    columns = {row[1] for row in connection.execute("PRAGMA table_info(backtest_runs)")}
    connection.close()

    assert version == 15
    assert "strategy_source" in columns


def test_version_6_database_gains_the_strategy_library(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL
        + SERIES_UPDATES_SQL
        + RUNS_SQL
        + MANUAL_SQL
        + ALERTS_SQL
        + RUN_SOURCE_SQL
    )
    connection.execute("PRAGMA user_version = 6")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    columns = {row[1] for row in connection.execute("PRAGMA table_info(backtest_runs)")}
    connection.close()

    assert version == 15
    assert {"strategies", "strategy_versions"} <= tables
    assert {"library_strategy_id", "library_version"} <= columns


def test_version_seven_database_gains_optimizer_tables(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL
        + SERIES_UPDATES_SQL
        + RUNS_SQL
        + MANUAL_SQL
        + ALERTS_SQL
        + RUN_SOURCE_SQL
        + LIBRARY_SQL
    )
    connection.execute("PRAGMA user_version = 7")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    connection.close()

    assert version == 15
    assert {"optimizer_jobs", "optimizer_candidates"} <= tables


def test_version_eight_database_gains_the_split_columns(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL
        + SERIES_UPDATES_SQL
        + RUNS_SQL
        + MANUAL_SQL
        + ALERTS_SQL
        + RUN_SOURCE_SQL
        + LIBRARY_SQL
        + OPTIMIZER_SQL
    )
    connection.execute("PRAGMA user_version = 8")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(optimizer_jobs)")
    }
    candidate = {
        row[1] for row in connection.execute("PRAGMA table_info(optimizer_candidates)")
    }
    connection.close()

    assert version == 15
    assert {"oos_candidate", "oos_metrics", "oos_error"} <= columns
    assert {"validation_metrics", "validation_error"} <= candidate


def test_version_nine_database_gains_the_walk_forward_columns(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL
        + SERIES_UPDATES_SQL
        + RUNS_SQL
        + MANUAL_SQL
        + ALERTS_SQL
        + RUN_SOURCE_SQL
        + LIBRARY_SQL
        + OPTIMIZER_SQL
        + SPLIT_SQL
    )
    connection.execute("PRAGMA user_version = 9")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(optimizer_jobs)")
    }
    connection.close()

    assert version == 15
    assert {"walk_status", "walk_progress", "walk_result", "walk_error"} <= columns


def test_version_ten_database_gains_the_monte_carlo_columns(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL
        + SERIES_UPDATES_SQL
        + RUNS_SQL
        + MANUAL_SQL
        + ALERTS_SQL
        + RUN_SOURCE_SQL
        + LIBRARY_SQL
        + OPTIMIZER_SQL
        + SPLIT_SQL
        + WALK_SQL
    )
    connection.execute("PRAGMA user_version = 10")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(optimizer_jobs)")
    }
    connection.close()

    assert version == 15
    assert {"monte_candidate", "monte_result", "monte_error"} <= columns


def test_version_eleven_database_gains_the_edge_columns(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL
        + SERIES_UPDATES_SQL
        + RUNS_SQL
        + MANUAL_SQL
        + ALERTS_SQL
        + RUN_SOURCE_SQL
        + LIBRARY_SQL
        + OPTIMIZER_SQL
        + SPLIT_SQL
        + WALK_SQL
        + MONTE_SQL
    )
    connection.execute("PRAGMA user_version = 11")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(optimizer_jobs)")
    }
    connection.close()

    assert version == 15
    assert {"edge_candidate", "edge_result", "edge_error"} <= columns


def test_version_twelve_database_gains_the_experiment_table(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL
        + SERIES_UPDATES_SQL
        + RUNS_SQL
        + MANUAL_SQL
        + ALERTS_SQL
        + RUN_SOURCE_SQL
        + LIBRARY_SQL
        + OPTIMIZER_SQL
        + SPLIT_SQL
        + WALK_SQL
        + MONTE_SQL
        + EDGE_SQL
    )
    connection.execute("PRAGMA user_version = 12")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
    connection.close()

    assert version == 15
    assert "experiments" in tables


def test_version_thirteen_database_gains_the_universe_flags(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL
        + SERIES_UPDATES_SQL
        + RUNS_SQL
        + MANUAL_SQL
        + ALERTS_SQL
        + RUN_SOURCE_SQL
        + LIBRARY_SQL
        + OPTIMIZER_SQL
        + SPLIT_SQL
        + WALK_SQL
        + MONTE_SQL
        + EDGE_SQL
        + EXPERIMENT_SQL
    )
    connection.execute("PRAGMA user_version = 13")
    connection.commit()
    connection.close()

    with open_storage(tmp_path):
        pass
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    columns = {row[1] for row in connection.execute("PRAGMA table_info(assets)")}
    connection.close()

    assert version == 15
    assert {
        "research_enabled",
        "optimization_enabled",
        "deep_intraday_enabled",
    } <= columns


def test_opening_storage_names_a_curated_asset_once(tmp_path) -> None:
    plain = _asset()
    custom = Asset(
        asset_id=plain.asset_id,
        symbol=plain.symbol,
        name="Apple Inc.",
        asset_type=plain.asset_type,
        currency=plain.currency,
        isin=plain.isin,
        country=plain.country,
        exchange=plain.exchange,
    )
    outside = _asset("SIE", "EUR")
    with open_storage(tmp_path) as storage:
        storage.assets.insert(plain)
        storage.assets.insert(outside)
    with open_storage(tmp_path) as storage:
        named = storage.assets.get_by_symbol("AAPL")
        kept = storage.assets.get_by_symbol("SIE")
        assert named is not None
        assert kept is not None
        storage.assets.update(custom)
    with open_storage(tmp_path) as storage:
        renamed = storage.assets.get_by_symbol("AAPL")

    assert named is not None and kept is not None and renamed is not None
    assert named.name == "Apple"
    assert named.country == "US"
    assert named.research_enabled is True
    assert named.optimization_enabled is True
    assert named.deep_intraday_enabled is False
    assert kept.name == "SIE"
    assert kept.research_enabled is False
    assert renamed.name == "Apple Inc."
    assert renamed.research_enabled is True


def test_version_fourteen_database_accepts_five_minute_updates(tmp_path) -> None:
    path = tmp_path / "platform.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        SCHEMA_SQL
        + SERIES_UPDATES_SQL
        + RUNS_SQL
        + MANUAL_SQL
        + ALERTS_SQL
        + RUN_SOURCE_SQL
        + LIBRARY_SQL
        + OPTIMIZER_SQL
        + SPLIT_SQL
        + WALK_SQL
        + MONTE_SQL
        + EDGE_SQL
        + EXPERIMENT_SQL
        + UNIVERSE_SQL
    )
    connection.execute("PRAGMA user_version = 14")
    connection.execute(
        """
        INSERT INTO assets (
            asset_id, symbol, name, asset_type, currency, active,
            research_enabled, optimization_enabled, deep_intraday_enabled
        ) VALUES ('asset-ndx', 'NDX', 'NDX', 'INDEX', 'USD', 1, 1, 1, 1)
        """
    )
    connection.execute(
        """
        INSERT INTO series_updates (
            asset_id, timeframe, adjustment, source, updated_at,
            bar_count, status, error
        ) VALUES (
            'asset-ndx', '1day', 'split', 'yfinance',
            '2026-01-01T00:00:00Z', 10, 'updated', ''
        )
        """
    )
    connection.commit()
    connection.close()

    with open_storage(tmp_path) as storage:
        daily = storage.updates.get(
            AssetId.parse("asset-ndx"), Timeframe.DAILY, Adjustment.SPLIT
        )
        storage.updates.save(
            SeriesUpdate(
                asset_id=AssetId.parse("asset-ndx"),
                timeframe=Timeframe.M5,
                adjustment=Adjustment.RAW,
                source="csv:mt5:icmarkets",
                updated_at=datetime(2026, 10, 21, tzinfo=timezone.utc),
                bar_count=2,
                status="updated",
                error="",
            )
        )
        minute = storage.updates.get(
            AssetId.parse("asset-ndx"), Timeframe.M5, Adjustment.RAW
        )
    connection = sqlite3.connect(path)
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    connection.close()

    assert version == 15
    assert daily is not None and daily.bar_count == 10 and daily.source == "yfinance"
    assert minute is not None and minute.bar_count == 2


def test_unsupported_database_version_is_rejected(tmp_path) -> None:
    with open_storage(tmp_path) as storage:
        storage.close()
    connection = sqlite3.connect(tmp_path / "platform.sqlite")
    connection.execute("PRAGMA user_version = 99")
    connection.commit()
    connection.close()

    with pytest.raises(StorageError, match="unsupported database version"):
        open_storage(tmp_path)
