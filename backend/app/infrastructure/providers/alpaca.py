"""Alpaca market-data adapter.

Stock and ETF requests use the free IEX feed and ``adjustment=split``.
Crypto uses the crypto bars endpoint and stays raw. Dividends stay in the
price.
"""

from __future__ import annotations

import urllib.parse
from datetime import datetime

from app.domain.assets.asset import AssetType
from app.domain.market_data.bar import Bar, Timeframe, series_adjustment
from app.infrastructure.providers.errors import ProviderError
from app.infrastructure.providers.http import HttpTransport, redact, require_env
from app.infrastructure.providers.normalize import (
    PricePoint,
    bars_from_points,
    parse_decimal,
    parse_utc_timestamp,
)
from app.infrastructure.providers.request import (
    SeriesRequest,
    request_bounds,
    require_mapping,
)

_MAX_PAGES = 25
_STOCK_URL = "https://data.alpaca.markets/v2/stocks/{symbol}/bars"
_CRYPTO_URL = "https://data.alpaca.markets/v1beta3/crypto/us/bars"


class AlpacaProvider:
    """Fetches raw Alpaca bars and follows ``next_page_token``."""

    name = "alpaca"

    def __init__(
        self,
        transport: HttpTransport,
        api_key_id: str | None = None,
        api_secret: str | None = None,
        page_size: int = 10000,
    ) -> None:
        self._transport = transport
        self._api_key_id = api_key_id
        self._api_secret = api_secret
        self._page_size = page_size

    def fetch(self, request: SeriesRequest) -> tuple[Bar, ...]:
        require_mapping(self.name, request)
        start, end = request_bounds(request)
        key_id = (
            self._api_key_id
            if self._api_key_id is not None
            else require_env("APCA_API_KEY_ID")
        )
        secret = (
            self._api_secret
            if self._api_secret is not None
            else require_env("APCA_API_SECRET_KEY")
        )
        secrets = (key_id, secret)
        headers = {"APCA-API-KEY-ID": key_id, "APCA-API-SECRET-KEY": secret}
        points: dict[datetime, PricePoint] = {}
        token: str | None = None
        seen: set[str] = set()
        pages = 0
        while pages < _MAX_PAGES:
            pages += 1
            url = _url(request, start, end, token, self._page_size)
            try:
                payload = self._transport.get_json(url, headers, secrets)
                page, next_token = _points(
                    payload, request.mapping.provider_symbol, secrets
                )
            except ProviderError as exc:
                raise ProviderError(redact(str(exc), secrets)) from exc
            _merge(points, page)
            if not next_token:
                break
            if next_token in seen:
                raise ProviderError("provider repeated a page token")
            seen.add(next_token)
            token = next_token
        else:
            raise ProviderError("provider history exceeded the page limit")
        return bars_from_points(
            request.asset,
            request.mapping.timeframe,
            tuple(points.values()),
            series_adjustment(request.asset.asset_type),
            self.name,
            start=start,
            end=end,
        )


def _url(
    request: SeriesRequest,
    start: datetime | None,
    end: datetime | None,
    page_token: str | None,
    page_size: int,
) -> str:
    params = {
        "timeframe": _timeframe(request.mapping.timeframe),
        "limit": str(page_size),
        "sort": "asc",
    }
    if start is not None:
        params["start"] = _stamp(start)
    if end is not None:
        params["end"] = _stamp(end)
    if page_token is not None:
        params["page_token"] = page_token
    if request.asset.asset_type is AssetType.CRYPTO:
        params["symbols"] = request.mapping.provider_symbol
        query = urllib.parse.urlencode(params)
        return f"{_CRYPTO_URL}?{query}"
    params["adjustment"] = "split"
    params["feed"] = "iex"
    symbol = urllib.parse.quote(request.mapping.provider_symbol, safe="")
    query = urllib.parse.urlencode(params)
    return _STOCK_URL.format(symbol=symbol) + f"?{query}"


def _timeframe(timeframe: Timeframe) -> str:
    if timeframe is Timeframe.DAILY:
        return "1Day"
    return "4Hour"


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _points(
    payload: object,
    provider_symbol: str,
    secrets: tuple[str, ...],
) -> tuple[tuple[PricePoint, ...], str | None]:
    if not isinstance(payload, dict):
        raise ProviderError("provider response has no bars")
    message = payload.get("message")
    if message and "bars" not in payload:
        raise ProviderError(redact(str(message), secrets))
    rows = _rows(payload.get("bars"), provider_symbol)
    points: list[PricePoint] = []
    for item in rows:
        if not isinstance(item, dict):
            raise ProviderError("provider bar is invalid")
        if "v" not in item:
            raise ProviderError("provider bar has no volume")
        points.append(
            PricePoint(
                timestamp=parse_utc_timestamp(str(item.get("t", ""))),
                open=parse_decimal(item.get("o")),
                high=parse_decimal(item.get("h")),
                low=parse_decimal(item.get("l")),
                close=parse_decimal(item.get("c")),
                volume=parse_decimal(item.get("v")),
            )
        )
    token = payload.get("next_page_token")
    next_token = str(token) if token else None
    return tuple(points), next_token


def _rows(bars: object, provider_symbol: str) -> list[object]:
    if bars is None:
        return []
    if isinstance(bars, list):
        return list(bars)
    if isinstance(bars, dict):
        series = bars.get(provider_symbol, [])
        if isinstance(series, list):
            return list(series)
    raise ProviderError("provider response has no bars")


def _merge(collected: dict[datetime, PricePoint], page: tuple[PricePoint, ...]) -> None:
    for point in page:
        previous = collected.get(point.timestamp)
        if previous is not None and previous != point:
            raise ProviderError("provider returned conflicting bars for one timestamp")
        collected[point.timestamp] = point
