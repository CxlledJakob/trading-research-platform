"""A request for one bar series.

Stocks, ETFs, and indexes are requested split-adjusted. Dividends stay in
the price. Crypto is requested raw because it has no splits.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.domain.assets.asset import Asset
from app.domain.assets.mapping import SymbolMapping
from app.domain.market_data.time import to_utc
from app.infrastructure.providers.errors import ProviderError


@dataclass(frozen=True, slots=True)
class SeriesRequest:
    """One asset, one provider mapping, and an optional UTC window."""

    asset: Asset
    mapping: SymbolMapping
    start: datetime | None = None
    end: datetime | None = None


def request_bounds(request: SeriesRequest) -> tuple[datetime | None, datetime | None]:
    """Return the window in UTC. Naive timestamps are rejected."""
    try:
        start = to_utc(request.start) if request.start is not None else None
        end = to_utc(request.end) if request.end is not None else None
    except (TypeError, ValueError) as exc:
        raise ProviderError("start and end must be timezone-aware") from exc
    if start is not None and end is not None and start > end:
        raise ProviderError("start must not be after end")
    return start, end


def require_mapping(provider_name: str, request: SeriesRequest) -> None:
    """Reject a mapping that does not belong to this provider and asset."""
    if request.mapping.provider != provider_name:
        raise ProviderError("symbol mapping is for another provider")
    if request.mapping.asset_id != request.asset.asset_id:
        raise ProviderError("symbol mapping belongs to another asset")
