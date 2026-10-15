"""Run the WP1 provider capability probe and write the matrix."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

from scripts.provider_poc.assets import StarterAsset, starter_assets
from scripts.provider_poc.classify import Observation, classify, redact_secrets
from scripts.provider_poc.probes import (
    HttpResult,
    alpaca_crypto_url,
    alpaca_observation,
    alpaca_stock_url,
    coingecko_4h_observation,
    coingecko_daily_observation,
    coingecko_market_chart_url,
    coingecko_ohlc_url,
    outside_scope,
    request_json,
    twelvedata_observation,
    twelvedata_url,
    yfinance_4h,
    yfinance_daily,
)
from scripts.provider_poc.report import matrix_rows, render_csv, render_markdown

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PROGRESS = _REPO_ROOT / "data" / "market" / "wp1" / "observations.json"
_DOCS = _REPO_ROOT / "docs" / "wp1"
_SECRET_NAMES = (
    "TWELVEDATA_API_KEY",
    "APCA_API_KEY_ID",
    "APCA_API_SECRET_KEY",
    "COINGECKO_DEMO_API_KEY",
)
_TD_INDEX = {
    "SPX": "SPX",
    "DJI": "DJI",
    "NDX": "NDX",
    "RUT": "RUT",
    "DAX": "DAX",
    "CAC40": "PX1",
    "STOXX50": "SX5E",
    "FTSE100": "UKX",
    "HSI": "HSI",
    "NIKKEI225": "NKY",
}
_COINGECKO_IDS = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "XRP": "ripple",
    "DOGE": "dogecoin",
    "ADA": "cardano",
    "BNB": "binancecoin",
}
_ALPACA_START = "2016-01-01T00:00:00Z"
_TIMEFRAMES = ("1day", "4h")


class Pace:
    """Wait between calls so a free-tier limit is not crossed."""

    def __init__(self, interval_seconds: float) -> None:
        self.interval_seconds = interval_seconds
        self._next = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        if now < self._next:
            time.sleep(self._next - now)
        self._next = time.monotonic() + self.interval_seconds


def main(argv: list[str] | None = None) -> int:
    """Probe the selected assets and write the capability matrix."""
    parser = argparse.ArgumentParser(description="WP1 provider capability probe")
    parser.add_argument(
        "--symbols", default="", help="Comma-separated canonical symbols"
    )
    parser.add_argument(
        "--providers",
        default="yfinance,alpaca,twelvedata,coingecko",
        help="Comma-separated provider names",
    )
    args = parser.parse_args(argv)
    from app.infrastructure.config import load_env_file

    load_env_file(_REPO_ROOT / ".env")
    secrets = tuple(os.environ.get(name, "") for name in _SECRET_NAMES)
    selected = _select_assets(args.symbols)
    providers = [item.strip() for item in args.providers.split(",") if item.strip()]
    progress = _load_progress(_PROGRESS)
    paces = {
        "yfinance": Pace(0.4),
        "twelvedata": Pace(8.0),
        "alpaca": Pace(0.35),
        "coingecko": Pace(0.7),
    }
    for provider in providers:
        for asset in selected:
            if _complete(progress, provider, asset.symbol):
                continue
            print(f"{provider} {asset.symbol}", flush=True)
            observations = _probe_provider(
                provider, asset, secrets, paces.get(provider, Pace(0))
            )
            for observation in observations:
                scrubbed = _scrub(observation, secrets)
                progress[(provider, asset.symbol, observation.timeframe)] = scrubbed
                status = classify(scrubbed, date.today())
                print(
                    f"  {observation.timeframe} {status} {scrubbed.note}"[:180],
                    flush=True,
                )
            _save_progress(_PROGRESS, progress)
    _write_docs(starter_assets(), progress, date.today())
    print(f"wrote {_DOCS / 'capability_matrix.md'}", flush=True)
    return 0


def _select_assets(raw_symbols: str) -> tuple[StarterAsset, ...]:
    assets = starter_assets()
    if not raw_symbols.strip():
        return assets
    wanted = {item.strip() for item in raw_symbols.split(",") if item.strip()}
    return tuple(asset for asset in assets if asset.symbol in wanted)


def _complete(
    progress: dict[tuple[str, str, str], Observation], provider: str, symbol: str
) -> bool:
    return all((provider, symbol, timeframe) in progress for timeframe in _TIMEFRAMES)


def _probe_provider(
    provider: str,
    asset: StarterAsset,
    secrets: tuple[str, ...],
    pace: Pace,
) -> tuple[Observation, ...]:
    if provider == "yfinance":
        pace.wait()
        return (
            yfinance_daily(asset.symbol, asset.yfinance_symbol),
            yfinance_4h(asset.symbol, asset.yfinance_symbol),
        )
    if provider == "twelvedata":
        return _probe_twelvedata(asset, secrets[0], secrets, pace)
    if provider == "alpaca":
        return _probe_alpaca(asset, secrets[1], secrets[2], secrets, pace)
    if provider == "coingecko":
        return _probe_coingecko(asset, secrets[3], secrets, pace)
    return tuple(
        outside_scope(provider, asset.symbol, timeframe, "unknown provider")
        for timeframe in _TIMEFRAMES
    )


def _probe_twelvedata(
    asset: StarterAsset,
    api_key: str,
    secrets: tuple[str, ...],
    pace: Pace,
) -> tuple[Observation, ...]:
    if not api_key:
        return _missing_key("twelvedata", asset.symbol)
    symbol, extra = _twelvedata_symbol(asset)
    earliest = _td_call(
        pace, "earliest_timestamp", symbol, "1day", extra, api_key, secrets
    )
    if _hard_http_failure(earliest):
        failed = twelvedata_observation(
            asset.symbol, "1day", _display_symbol(symbol, extra), earliest, earliest
        )
        return (failed, _copy_timeframe(failed, "4h"))
    latest = _td_call(
        pace, "time_series", symbol, "1day", extra, api_key, secrets, outputsize="1"
    )
    daily = twelvedata_observation(
        asset.symbol, "1day", _display_symbol(symbol, extra), earliest, latest
    )
    if daily.sample_bars <= 0 and daily.history_start is None:
        return (daily, _copy_timeframe(daily, "4h"))
    earliest_4h = _td_call(
        pace, "earliest_timestamp", symbol, "4h", extra, api_key, secrets
    )
    latest_4h = _td_call(
        pace, "time_series", symbol, "4h", extra, api_key, secrets, outputsize="1"
    )
    four_hour = twelvedata_observation(
        asset.symbol,
        "4h",
        _display_symbol(symbol, extra),
        earliest_4h,
        latest_4h,
    )
    return (daily, four_hour)


def _td_call(
    pace: Pace,
    path: str,
    symbol: str,
    interval: str,
    extra: dict[str, str],
    api_key: str,
    secrets: tuple[str, ...],
    outputsize: str | None = None,
) -> HttpResult:
    params = {"symbol": symbol, "interval": interval, **extra}
    if outputsize is not None:
        params["outputsize"] = outputsize
    pace.wait()
    result = request_json(twelvedata_url(path, params, api_key), {}, secrets)
    if result.status == 429:
        time.sleep(60)
        result = request_json(twelvedata_url(path, params, api_key), {}, secrets)
    return result


def _probe_alpaca(
    asset: StarterAsset,
    key_id: str,
    secret: str,
    secrets: tuple[str, ...],
    pace: Pace,
) -> tuple[Observation, ...]:
    if not key_id or not secret:
        return _missing_key("alpaca", asset.symbol)
    provider_symbol = "NFLX" if asset.symbol == "NETFLIX" else asset.symbol
    if asset.asset_type == "CRYPTO":
        provider_symbol = f"{asset.symbol}/USD"
    headers = {
        "APCA-API-KEY-ID": key_id,
        "APCA-API-SECRET-KEY": secret,
        "Accept": "application/json",
    }
    end = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    observations: list[Observation] = []
    for timeframe, alpaca_timeframe in (("1day", "1Day"), ("4h", "4Hour")):
        earliest, latest = _alpaca_pair(
            asset,
            provider_symbol,
            alpaca_timeframe,
            end,
            headers,
            secrets,
            pace,
        )
        observations.append(
            alpaca_observation(
                asset.symbol, timeframe, provider_symbol, earliest, latest
            )
        )
        if (
            timeframe == "1day"
            and _hard_http_failure(earliest)
            and _hard_http_failure(latest)
        ):
            failed = observations[0]
            return (failed, _copy_timeframe(failed, "4h"))
    return tuple(observations)


def _alpaca_pair(
    asset: StarterAsset,
    provider_symbol: str,
    timeframe: str,
    end: str,
    headers: dict[str, str],
    secrets: tuple[str, ...],
    pace: Pace,
) -> tuple[HttpResult, HttpResult]:
    if asset.asset_type == "CRYPTO":
        earliest_url = alpaca_crypto_url(
            provider_symbol, timeframe, _ALPACA_START, None
        )
        latest_url = alpaca_crypto_url(provider_symbol, timeframe, _ALPACA_START, end)
    else:
        earliest_url = alpaca_stock_url(provider_symbol, timeframe, _ALPACA_START, None)
        latest_url = alpaca_stock_url(provider_symbol, timeframe, _ALPACA_START, end)
    pace.wait()
    earliest = request_json(earliest_url, headers, secrets)
    pace.wait()
    latest = request_json(latest_url, headers, secrets)
    return earliest, latest


def _probe_coingecko(
    asset: StarterAsset,
    api_key: str,
    secrets: tuple[str, ...],
    pace: Pace,
) -> tuple[Observation, ...]:
    coin_id = _COINGECKO_IDS.get(asset.symbol)
    if coin_id is None:
        return tuple(
            outside_scope(
                "coingecko",
                asset.symbol,
                timeframe,
                "not requested; CoinGecko starter scope is crypto",
            )
            for timeframe in _TIMEFRAMES
        )
    if not api_key:
        return _missing_key("coingecko", asset.symbol)
    headers = {"x-cg-demo-api-key": api_key, "Accept": "application/json"}
    pace.wait()
    daily_result = request_json(coingecko_market_chart_url(coin_id), headers, secrets)
    if daily_result.status == 429:
        time.sleep(60)
        daily_result = request_json(
            coingecko_market_chart_url(coin_id), headers, secrets
        )
    if daily_result.status >= 400:
        pace.wait()
        retried = request_json(
            coingecko_market_chart_url(coin_id, days="365"),
            headers,
            secrets,
        )
        if retried.status < 400:
            daily_result = retried
    pace.wait()
    ohlc_result = request_json(coingecko_ohlc_url(coin_id), headers, secrets)
    daily = coingecko_daily_observation(asset.symbol, coin_id, daily_result)
    return (daily, coingecko_4h_observation(asset.symbol, coin_id, ohlc_result))


def _missing_key(provider: str, symbol: str) -> tuple[Observation, ...]:
    return tuple(
        outside_scope(provider, symbol, timeframe, "missing API key")
        for timeframe in _TIMEFRAMES
    )


def _twelvedata_symbol(asset: StarterAsset) -> tuple[str, dict[str, str]]:
    if asset.asset_type == "CRYPTO":
        return f"{asset.symbol}/USD", {}
    if asset.symbol == "NETFLIX":
        return "NFLX", {}
    if asset.listing_region == "DE":
        return asset.symbol, {"exchange": "XETR"}
    if asset.asset_type == "INDEX":
        return _TD_INDEX[asset.symbol], {}
    return asset.symbol, {}


def _display_symbol(symbol: str, extra: dict[str, str]) -> str:
    exchange = extra.get("exchange")
    if exchange:
        return f"{symbol}:{exchange}"
    return symbol


def _hard_http_failure(result: HttpResult) -> bool:
    if result.status in {400, 401, 403, 404}:
        return True
    payload = result.payload
    return (
        isinstance(payload, dict) and str(payload.get("status", "")).lower() == "error"
    )


def _copy_timeframe(observation: Observation, timeframe: str) -> Observation:
    return replace(observation, timeframe=timeframe)


def _scrub(observation: Observation, secrets: tuple[str, ...]) -> Observation:
    return replace(observation, note=redact_secrets(observation.note, secrets))


def _load_progress(path: Path) -> dict[tuple[str, str, str], Observation]:
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    progress: dict[tuple[str, str, str], Observation] = {}
    for item in raw:
        observation = Observation(
            provider=item["provider"],
            symbol=item["symbol"],
            timeframe=item["timeframe"],
            provider_symbol=item["provider_symbol"],
            sample_bars=int(item["sample_bars"]),
            history_start=item["history_start"],
            history_end=item["history_end"],
            adjustment=item["adjustment"],
            timezone=item["timezone"],
            note=item["note"],
            ohlcv=bool(item.get("ohlcv", True)),
        )
        progress[(observation.provider, observation.symbol, observation.timeframe)] = (
            observation
        )
    return progress


def _save_progress(
    path: Path, progress: dict[tuple[str, str, str], Observation]
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [progress[key].as_dict() for key in sorted(progress)]
    path.write_text(json.dumps(rows, indent=2), encoding="utf-8")


def _write_docs(
    assets: tuple[StarterAsset, ...],
    progress: dict[tuple[str, str, str], Observation],
    today: date,
) -> None:
    symbols = {asset.symbol for asset in assets}
    observations = tuple(
        observation
        for observation in progress.values()
        if observation.symbol in symbols
    )
    rows = matrix_rows(assets, observations, today)
    _DOCS.mkdir(parents=True, exist_ok=True)
    (_DOCS / "capability_matrix.csv").write_text(render_csv(rows), encoding="utf-8")
    (_DOCS / "capability_matrix.md").write_text(render_markdown(rows), encoding="utf-8")
    (_DOCS / "capability_matrix.json").write_text(
        json.dumps(rows, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    sys.exit(main())
