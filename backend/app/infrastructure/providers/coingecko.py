"""CoinGecko adapter.

The demo API does not supply a storable OHLCV series. Daily history is a
price chart, and the 4h window has no volume. Both are rejected instead of
being turned into bars.
"""

from __future__ import annotations

from app.domain.assets.asset import AssetType
from app.domain.market_data.bar import Bar, Timeframe
from app.infrastructure.providers.errors import ProviderError
from app.infrastructure.providers.request import (
    SeriesRequest,
    request_bounds,
    require_mapping,
)


class CoinGeckoProvider:
    """Represents CoinGecko and refuses responses that are not full OHLCV."""

    name = "coingecko"

    def fetch(self, request: SeriesRequest) -> tuple[Bar, ...]:
        require_mapping(self.name, request)
        request_bounds(request)
        if request.asset.asset_type is not AssetType.CRYPTO:
            raise ProviderError("CoinGecko mappings are limited to crypto")
        if request.mapping.timeframe is Timeframe.DAILY:
            raise ProviderError("CoinGecko daily history is not OHLCV")
        raise ProviderError("CoinGecko 4h OHLC does not include volume")
