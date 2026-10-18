"""The starter seed follows the WP1 matrix and does not invent a provider."""

from scripts.provider_poc.assets import starter_assets
from scripts.seed_starter import choose_rows, seed_starter


def test_daily_prefers_yahoo_and_four_hour_skips_it() -> None:
    rows = (
        {
            "symbol": "AAPL",
            "provider": "yfinance",
            "provider_symbol": "AAPL",
            "timeframe": "1day",
            "availability": "AVAILABLE",
        },
        {
            "symbol": "AAPL",
            "provider": "alpaca",
            "provider_symbol": "AAPL",
            "timeframe": "1day",
            "availability": "AVAILABLE",
        },
        {
            "symbol": "AAPL",
            "provider": "yfinance",
            "provider_symbol": "AAPL",
            "timeframe": "4h",
            "availability": "UNAVAILABLE",
        },
        {
            "symbol": "AAPL",
            "provider": "alpaca",
            "provider_symbol": "AAPL",
            "timeframe": "4h",
            "availability": "AVAILABLE",
        },
        {
            "symbol": "BTC",
            "provider": "coingecko",
            "provider_symbol": "bitcoin",
            "timeframe": "1day",
            "availability": "PARTIAL",
        },
    )

    chosen = {
        (row["symbol"], row["timeframe"]): row["provider"] for row in choose_rows(rows)
    }

    assert chosen[("AAPL", "1day")] == "yfinance"
    assert chosen[("AAPL", "4h")] == "alpaca"
    assert ("BTC", "1day") not in chosen


def test_seed_is_idempotent_and_keeps_the_asset_id(tmp_path) -> None:
    from app.infrastructure.storage import open_storage

    assets = tuple(asset for asset in starter_assets() if asset.symbol == "AAPL")
    rows = (
        {
            "symbol": "AAPL",
            "provider": "yfinance",
            "provider_symbol": "AAPL",
            "timeframe": "1day",
            "availability": "AVAILABLE",
        },
    )
    storage = open_storage(tmp_path)
    first = seed_starter(storage, assets, rows)
    second = seed_starter(storage, assets, rows)
    stored = storage.assets.get_by_symbol("AAPL")
    storage.close()

    assert first == (1, 1)
    assert second == (0, 0)
    assert stored is not None
    assert stored.asset_id.value == "asset-aapl"
    assert stored.currency.code == "USD"
