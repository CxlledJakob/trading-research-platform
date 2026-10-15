"""Yahoo Finance adapter through yfinance.

``auto_adjust=False`` already returns split-adjusted OHLC. Adj Close also
removes dividends, so it is ignored and dividends stay in the stored price.
Crypto uses the same OHLC and is labeled raw. There is no native 4h interval,
and this adapter does not build one from hourly bars.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from app.domain.market_data.bar import Bar, Timeframe, series_adjustment
from app.infrastructure.providers.errors import ProviderError
from app.infrastructure.providers.normalize import (
    PricePoint,
    bars_from_points,
    parse_decimal,
)
from app.infrastructure.providers.request import (
    SeriesRequest,
    request_bounds,
    require_mapping,
)


class YFinanceProvider:
    """Fetches daily Yahoo bars. A 4h request fails before any download."""

    name = "yfinance"

    def __init__(
        self,
        history: Callable[[str, datetime | None, datetime | None], Sequence[PricePoint]]
        | None = None,
        delay_seconds: float = 0,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._history = history
        self._delay_seconds = delay_seconds
        self._sleep = sleep
        self._monotonic = monotonic
        self._last: float | None = None

    def fetch(self, request: SeriesRequest) -> tuple[Bar, ...]:
        require_mapping(self.name, request)
        start, end = request_bounds(request)
        if request.mapping.timeframe is not Timeframe.DAILY:
            raise ProviderError("yfinance has no native 4h interval")
        adjustment = series_adjustment(request.asset.asset_type)
        if self._history is None:
            self._pace()
            points = _live_history(request.mapping.provider_symbol, start, end)
        else:
            points = tuple(self._history(request.mapping.provider_symbol, start, end))
        return bars_from_points(
            request.asset,
            request.mapping.timeframe,
            points,
            adjustment,
            self.name,
            start=start,
            end=end,
        )

    def _pace(self) -> None:
        if self._delay_seconds <= 0:
            return
        if self._last is not None:
            remaining = self._delay_seconds - (self._monotonic() - self._last)
            if remaining > 0:
                self._sleep(remaining)
        self._last = self._monotonic()


def _live_history(
    symbol: str,
    start: datetime | None,
    end: datetime | None,
) -> tuple[PricePoint, ...]:
    try:
        import yfinance as yf
    except ImportError as exc:
        raise ProviderError("yfinance is not installed") from exc
    call: dict[str, object] = {
        "interval": "1d",
        "auto_adjust": False,
        "actions": False,
    }
    if start is None:
        call["period"] = "max"
    else:
        call["start"] = start.date().isoformat()
    if end is not None:
        # The library end date is exclusive. The extra day is filtered later.
        call["end"] = (end.date() + timedelta(days=1)).isoformat()
    try:
        frame = yf.Ticker(symbol).history(**call)
    except Exception as exc:
        raise ProviderError(str(exc)[:300]) from exc
    if frame is None or bool(getattr(frame, "empty", True)):
        return ()
    points: list[PricePoint] = []
    for timestamp, row in frame.iterrows():
        moment = timestamp.to_pydatetime()
        points.append(
            PricePoint(
                timestamp=moment,
                open=parse_decimal(row["Open"]),
                high=parse_decimal(row["High"]),
                low=parse_decimal(row["Low"]),
                close=parse_decimal(row["Close"]),
                volume=parse_decimal(row["Volume"]),
            )
        )
    return tuple(points)
