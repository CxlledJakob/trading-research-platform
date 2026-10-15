"""Tests for the WP1 provider probe."""

from datetime import date, timedelta
from pathlib import Path

from scripts.provider_poc.assets import removed_symbols, starter_assets
from scripts.provider_poc.classify import (
    MIN_HISTORY_DAYS,
    STALE_DAYS,
    Observation,
    classify,
    redact_secrets,
)
from scripts.provider_poc.probes import (
    HttpResult,
    alpaca_observation,
    coingecko_daily_observation,
    twelvedata_observation,
    yfinance_4h,
)
from scripts.provider_poc.report import matrix_rows, render_markdown

_TODAY = date(2026, 10, 14)


def _observation(**overrides: object) -> Observation:
    values: dict[str, object] = {
        "provider": "alpaca",
        "symbol": "AAPL",
        "timeframe": "1day",
        "provider_symbol": "AAPL",
        "sample_bars": 1,
        "history_start": "2016-01-04",
        "history_end": "2026-10-13",
        "adjustment": "all",
        "timezone": "UTC",
        "note": "",
    }
    values.update(overrides)
    return Observation(**values)  # type: ignore[arg-type]


def test_starter_universe_drops_ambiguous_listings() -> None:
    assets = starter_assets()
    symbols = {asset.symbol for asset in assets}

    assert len(assets) == 78
    assert symbols.isdisjoint(removed_symbols())
    assert sum(asset.asset_type == "INDEX" for asset in assets) == 10
    assert sum(asset.asset_type == "STOCK" for asset in assets) == 59
    assert sum(asset.asset_type == "ETF" for asset in assets) == 2
    assert sum(asset.asset_type == "CRYPTO" for asset in assets) == 7


def test_provider_symbols_stay_out_of_the_canonical_symbol() -> None:
    assets = {asset.symbol: asset for asset in starter_assets()}

    assert assets["NETFLIX"].yfinance_symbol == "NFLX"
    assert assets["SIE"].yfinance_symbol == "SIE.DE"
    assert assets["RENK"].yfinance_symbol == "R3NK.DE"
    assert assets["SPX"].symbol == "SPX"
    assert assets["SPX"].index_proxy_candidate == "SPY"


def test_five_year_recent_history_is_available() -> None:
    start = date(2016, 1, 4)
    end = start + timedelta(days=MIN_HISTORY_DAYS)
    observation = _observation(
        history_start=start.isoformat(),
        history_end=end.isoformat(),
    )

    assert classify(observation, end) == "AVAILABLE"


def test_short_history_is_partial() -> None:
    start = date(2024, 1, 1)
    end = start + timedelta(days=MIN_HISTORY_DAYS - 1)
    observation = _observation(
        history_start=start.isoformat(),
        history_end=end.isoformat(),
    )

    assert classify(observation, end) == "PARTIAL"


def test_stale_history_is_partial() -> None:
    end = _TODAY - timedelta(days=STALE_DAYS + 1)
    observation = _observation(history_end=end.isoformat())

    assert classify(observation, _TODAY) == "PARTIAL"


def test_missing_bars_are_unavailable() -> None:
    observation = _observation(
        sample_bars=0, history_start=None, history_end=None, note="no bars"
    )

    assert classify(observation, _TODAY) == "UNAVAILABLE"


def test_non_ohlcv_history_is_partial() -> None:
    observation = _observation(ohlcv=False)

    assert classify(observation, _TODAY) == "PARTIAL"


def test_redact_secrets_removes_key_material() -> None:
    assert (
        redact_secrets("failed for secret-value", ("secret-value",))
        == "failed for [redacted]"
    )


def test_yfinance_has_no_native_4h_interval() -> None:
    observation = yfinance_4h("AAPL", "AAPL")

    assert observation.provider_symbol == "AAPL"
    assert classify(observation, _TODAY) == "UNAVAILABLE"


def test_alpaca_empty_payload_records_why() -> None:
    empty = HttpResult(200, {"bars": []}, "")
    observation = alpaca_observation("SIE", "1day", "SIE", empty, empty)

    assert observation.note == "no bars returned"
    assert classify(observation, _TODAY) == "UNAVAILABLE"


def test_twelvedata_error_becomes_unavailable_observation() -> None:
    failed = HttpResult(400, {"status": "error", "message": "symbol not found"}, "")
    observation = twelvedata_observation("DAX", "1day", "DAX", failed, failed)

    assert observation.sample_bars == 0
    assert observation.note == "symbol not found"
    assert classify(observation, _TODAY) == "UNAVAILABLE"


def test_coingecko_price_history_is_not_treated_as_ohlcv() -> None:
    payload = {"prices": [[1451606400000, 1.0], [1760400000000, 2.0]]}
    observation = coingecko_daily_observation(
        "BTC", "bitcoin", HttpResult(200, payload, "")
    )

    assert observation.ohlcv is False
    assert observation.sample_bars == 2
    assert classify(observation, _TODAY) == "PARTIAL"


def test_report_marks_index_proxies_as_non_binding() -> None:
    assets = tuple(asset for asset in starter_assets() if asset.symbol == "SPX")
    rows = matrix_rows(
        assets, (_observation(symbol="SPX", provider_symbol="SPX"),), _TODAY
    )
    markdown = render_markdown(rows)

    assert "kein verbindliches Mapping" in markdown
    assert rows[0]["index_proxy_candidate"] == "SPY"
    assert rows[0]["symbol"] == "SPX"


def test_env_example_names_keys_without_values() -> None:
    example = Path(__file__).resolve().parents[3] / ".env.example"
    text = example.read_text(encoding="utf-8")

    for name in (
        "TWELVEDATA_API_KEY",
        "APCA_API_KEY_ID",
        "APCA_API_SECRET_KEY",
        "COINGECKO_DEMO_API_KEY",
    ):
        assert f"{name}=" in text
        value = next(
            line.split("=", 1)[1]
            for line in text.splitlines()
            if line.startswith(f"{name}=")
        )
        assert value.strip() == ""
