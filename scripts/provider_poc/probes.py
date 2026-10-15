"""HTTP and yfinance calls for the WP1 probe.

Provider symbols stay in this package. Domain code does not import it.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from scripts.provider_poc.classify import Observation, redact_secrets

_USER_AGENT = "trading-research-platform-wp1/0.1"
_TIMEOUT_SECONDS = 30


@dataclass(frozen=True, slots=True)
class HttpResult:
    """A completed HTTP call. The body is JSON when the response parsed."""

    status: int
    payload: object
    error: str


def request_json(
    url: str,
    headers: dict[str, str],
    secrets: tuple[str, ...],
) -> HttpResult:
    """GET JSON. Secret values are removed from stored error text."""
    request = urllib.request.Request(
        url, headers={"User-Agent": _USER_AGENT, **headers}
    )
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read().decode("utf-8", errors="replace")
            status = response.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        status = exc.code
    except urllib.error.URLError as exc:
        return HttpResult(0, None, redact_secrets(str(exc.reason), secrets))
    payload: object
    try:
        payload = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        payload = None
    error = ""
    if payload is None and raw:
        error = redact_secrets(raw[:300], secrets)
    return HttpResult(status, payload, error)


def twelvedata_url(path: str, params: dict[str, str], api_key: str) -> str:
    """Build a Twelve Data URL. The key is a query parameter, as that API requires."""
    query = urllib.parse.urlencode({**params, "apikey": api_key})
    return f"https://api.twelvedata.com/{path}?{query}"


def alpaca_stock_url(symbol: str, timeframe: str, start: str, end: str | None) -> str:
    """Build an Alpaca stock-bars URL for the free IEX feed."""
    params = {
        "timeframe": timeframe,
        "start": start,
        "limit": "1",
        "adjustment": "all",
        "feed": "iex",
        "sort": "asc" if end is None else "desc",
    }
    if end is not None:
        params["end"] = end
    query = urllib.parse.urlencode(params)
    return f"https://data.alpaca.markets/v2/stocks/{urllib.parse.quote(symbol)}/bars?{query}"


def alpaca_crypto_url(symbol: str, timeframe: str, start: str, end: str | None) -> str:
    """Build an Alpaca crypto-bars URL."""
    params = {
        "symbols": symbol,
        "timeframe": timeframe,
        "start": start,
        "limit": "1",
        "sort": "asc" if end is None else "desc",
    }
    if end is not None:
        params["end"] = end
    query = urllib.parse.urlencode(params)
    return f"https://data.alpaca.markets/v1beta3/crypto/us/bars?{query}"


def coingecko_market_chart_url(coin_id: str, days: str = "max") -> str:
    """Price history. Demo plans may reject days=max."""
    query = urllib.parse.urlencode({"vs_currency": "usd", "days": days})
    return f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart?{query}"


def coingecko_ohlc_url(coin_id: str) -> str:
    """30-day OHLC. On CoinGecko that window is the native 4h series."""
    query = urllib.parse.urlencode({"vs_currency": "usd", "days": "30"})
    return f"https://api.coingecko.com/api/v3/coins/{coin_id}/ohlc?{query}"


def twelvedata_observation(
    symbol: str,
    timeframe: str,
    provider_symbol: str,
    earliest: HttpResult,
    latest: HttpResult,
) -> Observation:
    """Turn two Twelve Data responses into one observation."""
    earliest_error = _payload_error(earliest)
    latest_error = _payload_error(latest)
    start = _twelvedata_datetime(earliest.payload)
    end = _twelvedata_datetime(latest.payload)
    timezone = _twelvedata_timezone(latest.payload)
    note = earliest_error or latest_error or earliest.error or latest.error
    sample_bars = 1 if end is not None and not latest_error else 0
    return Observation(
        provider="twelvedata",
        symbol=symbol,
        timeframe=timeframe,
        provider_symbol=provider_symbol,
        sample_bars=sample_bars,
        history_start=start,
        history_end=end,
        adjustment="provider default; adjust parameter not set",
        timezone=timezone,
        note=note,
    )


def alpaca_observation(
    symbol: str,
    timeframe: str,
    provider_symbol: str,
    earliest: HttpResult,
    latest: HttpResult,
) -> Observation:
    """Turn two Alpaca bar responses into one observation."""
    start = _alpaca_timestamp(earliest.payload, provider_symbol)
    end = _alpaca_timestamp(latest.payload, provider_symbol)
    note = _http_note(earliest) or _http_note(latest)
    sample_bars = 1 if end is not None and not _http_note(latest) else 0
    if not note and sample_bars <= 0:
        note = "no bars returned"
    elif not note:
        note = "first returned bar is on or after the 2016-01-01 query start"
    return Observation(
        provider="alpaca",
        symbol=symbol,
        timeframe=timeframe,
        provider_symbol=provider_symbol,
        sample_bars=sample_bars,
        history_start=start,
        history_end=end,
        adjustment="all",
        timezone="UTC",
        note=note,
    )


def coingecko_daily_observation(
    symbol: str,
    provider_symbol: str,
    result: HttpResult,
) -> Observation:
    """Classify a CoinGecko market_chart payload as daily price history, not OHLCV."""
    start, end, count = _coingecko_prices(result.payload)
    note = _http_note(result) or "daily prices from market_chart, not exchange OHLCV"
    return Observation(
        provider="coingecko",
        symbol=symbol,
        timeframe="1day",
        provider_symbol=provider_symbol,
        sample_bars=count,
        history_start=start,
        history_end=end,
        adjustment="not applicable",
        timezone="UTC",
        note=note,
        ohlcv=False,
    )


def coingecko_4h_observation(
    symbol: str,
    provider_symbol: str,
    result: HttpResult,
) -> Observation:
    """Classify the 30-day OHLC window CoinGecko uses for 4h candles."""
    start, end, count = _coingecko_ohlc(result.payload)
    note = _http_note(result) or "native 4h is limited to the 30-day OHLC window"
    return Observation(
        provider="coingecko",
        symbol=symbol,
        timeframe="4h",
        provider_symbol=provider_symbol,
        sample_bars=count,
        history_start=start,
        history_end=end,
        adjustment="not applicable",
        timezone="UTC",
        note=note,
    )


def outside_scope(
    provider: str,
    symbol: str,
    timeframe: str,
    reason: str,
    provider_symbol: str = "",
) -> Observation:
    """Record a provider/asset pair that the probe does not call."""
    return Observation(
        provider=provider,
        symbol=symbol,
        timeframe=timeframe,
        provider_symbol=provider_symbol,
        sample_bars=0,
        history_start=None,
        history_end=None,
        adjustment="",
        timezone="",
        note=reason,
    )


def yfinance_daily(symbol: str, provider_symbol: str) -> Observation:
    """Fetch one Yahoo daily history through yfinance."""
    try:
        import yfinance as yf
    except ImportError:
        return outside_scope("yfinance", symbol, "1day", "yfinance is not installed")
    try:
        frame = yf.Ticker(provider_symbol).history(
            period="max",
            interval="1d",
            auto_adjust=False,
            actions=False,
        )
    except Exception as exc:
        return Observation(
            provider="yfinance",
            symbol=symbol,
            timeframe="1day",
            provider_symbol=provider_symbol,
            sample_bars=0,
            history_start=None,
            history_end=None,
            adjustment="",
            timezone="",
            note=str(exc)[:300],
        )
    if frame is None or frame.empty:
        return Observation(
            provider="yfinance",
            symbol=symbol,
            timeframe="1day",
            provider_symbol=provider_symbol,
            sample_bars=0,
            history_start=None,
            history_end=None,
            adjustment="",
            timezone="",
            note="no bars returned",
        )
    timezone = (
        str(frame.index.tz) if getattr(frame.index, "tz", None) is not None else "naive"
    )
    adjustment = (
        "unadjusted OHLC plus Adj Close"
        if "Adj Close" in frame.columns
        else "provider default"
    )
    return Observation(
        provider="yfinance",
        symbol=symbol,
        timeframe="1day",
        provider_symbol=provider_symbol,
        sample_bars=int(len(frame)),
        history_start=frame.index[0].date().isoformat(),
        history_end=frame.index[-1].date().isoformat(),
        adjustment=adjustment,
        timezone=timezone,
        note="",
    )


def yfinance_4h(symbol: str, provider_symbol: str) -> Observation:
    """yfinance has no native 4h interval. Do not resample and call it 4h."""
    return outside_scope(
        "yfinance",
        symbol,
        "4h",
        f"no native 4h interval for {provider_symbol}",
        provider_symbol=provider_symbol,
    )


def _payload_error(result: HttpResult) -> str:
    if result.error:
        return result.error
    payload = result.payload
    if isinstance(payload, dict) and str(payload.get("status", "")).lower() == "error":
        return str(payload.get("message") or payload.get("code") or "error")
    if result.status >= 400:
        if isinstance(payload, dict):
            return str(payload.get("message") or payload.get("error") or result.status)
        return str(result.status)
    return ""


def _http_note(result: HttpResult) -> str:
    message = _payload_error(result)
    if message:
        return message
    if result.payload is None:
        return "empty response"
    return ""


def _twelvedata_datetime(payload: object) -> str | None:
    if (
        not isinstance(payload, dict)
        or str(payload.get("status", "")).lower() == "error"
    ):
        return None
    if "datetime" in payload:
        return str(payload["datetime"])[:10]
    values = payload.get("values")
    if isinstance(values, list) and values and isinstance(values[0], dict):
        return str(values[0].get("datetime", ""))[:10] or None
    return None


def _twelvedata_timezone(payload: object) -> str:
    if isinstance(payload, dict):
        meta = payload.get("meta")
        if isinstance(meta, dict) and meta.get("exchange_timezone"):
            return str(meta["exchange_timezone"])
    return ""


def _alpaca_timestamp(payload: object, provider_symbol: str) -> str | None:
    bars = _alpaca_bars(payload, provider_symbol)
    if not bars:
        return None
    timestamp = str(bars[0].get("t", ""))
    return timestamp[:10] if timestamp else None


def _alpaca_bars(payload: object, provider_symbol: str) -> list[dict[str, object]]:
    if not isinstance(payload, dict):
        return []
    bars = payload.get("bars")
    if isinstance(bars, list):
        return [bar for bar in bars if isinstance(bar, dict)]
    if isinstance(bars, dict):
        series = bars.get(provider_symbol)
        if isinstance(series, list):
            return [bar for bar in series if isinstance(bar, dict)]
    return []


def _coingecko_prices(payload: object) -> tuple[str | None, str | None, int]:
    if not isinstance(payload, dict):
        return None, None, 0
    prices = payload.get("prices")
    if not isinstance(prices, list) or not prices:
        return None, None, 0
    start = _millis_date(prices[0])
    end = _millis_date(prices[-1])
    if start is None or end is None:
        return None, None, 0
    return start, end, len(prices)


def _coingecko_ohlc(payload: object) -> tuple[str | None, str | None, int]:
    if not isinstance(payload, list) or not payload:
        return None, None, 0
    start = _millis_date(payload[0])
    end = _millis_date(payload[-1])
    if start is None or end is None:
        return None, None, 0
    return start, end, len(payload)


def _millis_date(point: object) -> str | None:
    if not isinstance(point, list) or not point:
        return None
    try:
        millis = int(point[0])
    except (TypeError, ValueError):
        return None
    from datetime import UTC, datetime

    return datetime.fromtimestamp(millis / 1000, tz=UTC).date().isoformat()
