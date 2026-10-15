"""Provider symbol mapping.

Provider symbols live only on this record. The asset keeps the canonical
symbol. Resolving which mapping to use is the provider adapter's job.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.ids import AssetId
from app.domain.market_data.bar import Timeframe

_PROVIDER = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
_PROVIDER_SYMBOL = re.compile(r"^[A-Za-z0-9.^/=-]{1,64}$")
_MARKET = re.compile(r"^[A-Z0-9][A-Z0-9._-]{0,31}$")


@dataclass(frozen=True, slots=True)
class SymbolMapping:
    """One provider symbol for one asset, market, and timeframe.

    ``priority`` starts at 1. A smaller number is preferred when a resolver
    chooses among mappings. ``market`` is the provider's exchange or market
    code, when the provider needs one.
    """

    asset_id: AssetId
    provider: str
    provider_symbol: str
    timeframe: Timeframe
    priority: int
    market: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.timeframe, Timeframe):
            raise TypeError("timeframe must be a Timeframe")
        if isinstance(self.priority, bool) or not isinstance(self.priority, int):
            raise TypeError("priority must be an int")
        if self.priority < 1:
            raise ValueError("priority starts at 1")
        object.__setattr__(self, "provider", _provider(self.provider))
        object.__setattr__(
            self, "provider_symbol", _provider_symbol(self.provider_symbol)
        )
        object.__setattr__(self, "market", _market(self.market))


def _provider(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("provider must be a str")
    provider = value.strip().lower()
    if _PROVIDER.fullmatch(provider) is None:
        raise ValueError("provider must be a short lowercase token")
    return provider


def _provider_symbol(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("provider_symbol must be a str")
    symbol = value.strip()
    if _PROVIDER_SYMBOL.fullmatch(symbol) is None:
        raise ValueError("provider_symbol contains unsupported characters")
    return symbol


def _market(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("market must be a str")
    market = value.strip().upper()
    if not market:
        return None
    if _MARKET.fullmatch(market) is None:
        raise ValueError("market contains unsupported characters")
    return market
