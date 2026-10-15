"""Twelve Data adapter.

Stocks, ETFs, and indexes use ``adjust=splits``. Crypto uses ``adjust=none``.
Timestamps are requested in UTC. Dividends stay in the price.
"""

from __future__ import annotations

import urllib.parse
from datetime import datetime, timedelta

from app.domain.market_data.bar import Adjustment, Bar, series_adjustment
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
_ENDPOINT = "https://api.twelvedata.com/time_series"


class TwelveDataProvider:
    """Fetches Twelve Data bars, following pages of at most 5000."""

    name = "twelvedata"

    def __init__(
        self,
        transport: HttpTransport,
        api_key: str | None = None,
        page_size: int = 5000,
    ) -> None:
        self._transport = transport
        self._api_key = api_key
        self._page_size = page_size

    def fetch(self, request: SeriesRequest) -> tuple[Bar, ...]:
        require_mapping(self.name, request)
        start, end = request_bounds(request)
        api_key = (
            self._api_key
            if self._api_key is not None
            else require_env("TWELVEDATA_API_KEY")
        )
        points: dict[datetime, PricePoint] = {}
        window_end = end
        seen_ends: set[str] = set()
        pages = 0
        while pages < _MAX_PAGES:
            pages += 1
            url = _url(request, start, window_end, api_key, self._page_size)
            try:
                payload = self._transport.get_json(url, {}, (api_key,))
                page = _points(payload, (api_key,))
            except ProviderError as exc:
                raise ProviderError(redact(str(exc), (api_key,))) from exc
            if not page:
                break
            _merge(points, page)
            if len(page) < self._page_size:
                break
            oldest = min(point.timestamp for point in page)
            next_end = oldest - timedelta(microseconds=1)
            if start is not None and next_end < start:
                break
            marker = next_end.isoformat()
            if marker in seen_ends:
                raise ProviderError("provider page did not move backward")
            seen_ends.add(marker)
            window_end = next_end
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
    api_key: str,
    page_size: int,
) -> str:
    params = {
        "symbol": request.mapping.provider_symbol,
        "interval": request.mapping.timeframe.value,
        "adjust": _adjust(request),
        "timezone": "UTC",
        "outputsize": str(page_size),
        "apikey": api_key,
    }
    if request.mapping.market is not None:
        params["exchange"] = request.mapping.market
    if start is not None:
        params["start_date"] = _stamp(start)
    if end is not None:
        params["end_date"] = _stamp(end)
    return f"{_ENDPOINT}?{urllib.parse.urlencode(params)}"


def _adjust(request: SeriesRequest) -> str:
    if series_adjustment(request.asset.asset_type) is Adjustment.SPLIT:
        return "splits"
    return "none"


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S")


def _points(payload: object, secrets: tuple[str, ...]) -> tuple[PricePoint, ...]:
    if not isinstance(payload, dict):
        raise ProviderError("provider response has no time series")
    if str(payload.get("status", "")).lower() == "error":
        message = str(payload.get("message") or "provider error")
        raise ProviderError(redact(message, secrets))
    values = payload.get("values")
    if values is None:
        return ()
    if not isinstance(values, list):
        raise ProviderError("provider response has no time series")
    points: list[PricePoint] = []
    for item in values:
        if not isinstance(item, dict):
            raise ProviderError("provider bar is invalid")
        if "volume" not in item:
            raise ProviderError("provider bar has no volume")
        points.append(
            PricePoint(
                timestamp=parse_utc_timestamp(str(item.get("datetime", ""))),
                open=parse_decimal(item.get("open")),
                high=parse_decimal(item.get("high")),
                low=parse_decimal(item.get("low")),
                close=parse_decimal(item.get("close")),
                volume=parse_decimal(item.get("volume")),
            )
        )
    return tuple(points)


def _merge(collected: dict[datetime, PricePoint], page: tuple[PricePoint, ...]) -> None:
    for point in page:
        previous = collected.get(point.timestamp)
        if previous is not None and previous != point:
            raise ProviderError("provider returned conflicting bars for one timestamp")
        collected[point.timestamp] = point
