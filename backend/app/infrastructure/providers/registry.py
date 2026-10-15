"""Provider registry and mapping selection.

The smallest priority wins. Incremental updates stay in the data update
manager.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from app.domain.assets.asset import Asset
from app.domain.assets.mapping import SymbolMapping
from app.domain.market_data.bar import Bar, Timeframe
from app.infrastructure.providers.alpaca import AlpacaProvider
from app.infrastructure.providers.coingecko import CoinGeckoProvider
from app.infrastructure.providers.errors import ProviderError
from app.infrastructure.providers.http import (
    HttpTransport,
    PacedTransport,
    UrllibTransport,
)
from app.infrastructure.providers.request import SeriesRequest
from app.infrastructure.providers.twelvedata import TwelveDataProvider
from app.infrastructure.providers.yahoo import YFinanceProvider


class MarketDataProvider(Protocol):
    """Fetches one normalized OHLCV series."""

    name: str

    def fetch(self, request: SeriesRequest) -> tuple[Bar, ...]:
        """Return validated bars for the request window."""


class ProviderRegistry:
    """Looks up an adapter by the mapping's provider token."""

    def __init__(self, providers: Sequence[MarketDataProvider]) -> None:
        self._providers: dict[str, MarketDataProvider] = {}
        for provider in providers:
            if provider.name in self._providers:
                raise ProviderError(f"duplicate provider: {provider.name}")
            self._providers[provider.name] = provider

    def fetch(
        self,
        asset: Asset,
        mapping: SymbolMapping,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> tuple[Bar, ...]:
        if mapping.asset_id != asset.asset_id:
            raise ProviderError("symbol mapping belongs to another asset")
        provider = self._providers.get(mapping.provider)
        if provider is None:
            raise ProviderError(f"provider is not registered: {mapping.provider}")
        return provider.fetch(SeriesRequest(asset, mapping, start, end))


def select_mapping(
    mappings: Sequence[SymbolMapping],
    timeframe: Timeframe,
) -> SymbolMapping:
    """Choose the preferred mapping for one timeframe."""
    matches = [item for item in mappings if item.timeframe == timeframe]
    if not matches:
        raise ProviderError("no symbol mapping for this timeframe")
    return min(
        matches,
        key=lambda item: (item.priority, item.provider, item.market or ""),
    )


_TWELVE_DATA_DELAY_SECONDS = 8.0
_ALPACA_DELAY_SECONDS = 0.35
_YFINANCE_DELAY_SECONDS = 0.4


def default_registry(
    transport: HttpTransport | None = None,
    *,
    pace: bool = False,
) -> ProviderRegistry:
    """Register the V1 providers. Credentials are read when a fetch runs.

    ``pace`` spaces live calls for the free-tier limits measured in WP1.
    A caller-supplied transport is shared and is not paced.
    """
    if transport is not None:
        twelve_transport: HttpTransport = transport
        alpaca_transport: HttpTransport = transport
        yahoo_delay = 0.0
    else:
        twelve_transport = UrllibTransport()
        alpaca_transport = UrllibTransport()
        yahoo_delay = 0.0
        if pace:
            twelve_transport = PacedTransport(
                twelve_transport, _TWELVE_DATA_DELAY_SECONDS
            )
            alpaca_transport = PacedTransport(alpaca_transport, _ALPACA_DELAY_SECONDS)
            yahoo_delay = _YFINANCE_DELAY_SECONDS
    return ProviderRegistry(
        (
            TwelveDataProvider(twelve_transport),
            AlpacaProvider(alpaca_transport),
            YFinanceProvider(delay_seconds=yahoo_delay),
            CoinGeckoProvider(),
        )
    )
