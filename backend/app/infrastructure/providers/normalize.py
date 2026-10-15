"""Turn provider price rows into domain bars."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from app.domain.assets.asset import Asset
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.market_data.time import to_utc
from app.domain.money import Money
from app.domain.quantity import Quantity
from app.infrastructure.providers.errors import ProviderError
from app.infrastructure.providers.validation import validate_series


@dataclass(frozen=True, slots=True)
class PricePoint:
    """One OHLCV row before it is bound to an asset."""

    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


def parse_utc_timestamp(value: str) -> datetime:
    """Parse a provider timestamp that was requested in UTC."""
    text = value.strip().replace("Z", "+00:00")
    if " " in text and "T" not in text:
        text = text.replace(" ", "T", 1)
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ProviderError("provider timestamp is invalid") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return to_utc(parsed)


def parse_decimal(value: object) -> Decimal:
    """Parse a provider number.

    ``float`` is accepted only at this boundary and converted with ``str``
    so the domain still stores an exact decimal.
    """
    if isinstance(value, Decimal):
        parsed = value
    elif isinstance(value, bool) or value is None:
        raise ProviderError("provider number is missing")
    elif isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ProviderError("provider number is not finite")
        parsed = Decimal(str(value))
    elif isinstance(value, int):
        parsed = Decimal(value)
    elif isinstance(value, str):
        try:
            parsed = Decimal(value.strip())
        except InvalidOperation as exc:
            raise ProviderError("provider number is invalid") from exc
    else:
        raise ProviderError("provider number is invalid")
    if not parsed.is_finite():
        raise ProviderError("provider number is not finite")
    return parsed


def bars_from_points(
    asset: Asset,
    timeframe: Timeframe,
    points: Sequence[PricePoint],
    adjustment: Adjustment,
    source: str,
    *,
    start: datetime | None,
    end: datetime | None,
) -> tuple[Bar, ...]:
    """Build, filter, sort, and validate one provider response."""
    bars: list[Bar] = []
    for point in points:
        bar = _bar(asset, timeframe, point, adjustment, source)
        if start is not None and bar.timestamp < start:
            continue
        if end is not None and bar.timestamp > end:
            continue
        bars.append(bar)
    ordered = tuple(sorted(bars, key=lambda item: item.timestamp))
    validate_series(ordered)
    return ordered


def _bar(
    asset: Asset,
    timeframe: Timeframe,
    point: PricePoint,
    adjustment: Adjustment,
    source: str,
) -> Bar:
    try:
        bar = Bar(
            asset_id=asset.asset_id,
            timeframe=timeframe,
            timestamp=point.timestamp,
            open=Money.of(point.open, asset.currency),
            high=Money.of(point.high, asset.currency),
            low=Money.of(point.low, asset.currency),
            close=Money.of(point.close, asset.currency),
            volume=Quantity.of(point.volume),
            adjustment=adjustment,
            source=source,
        )
        bar.matches_asset(asset)
    except (TypeError, ValueError) as exc:
        raise ProviderError(str(exc)) from exc
    return bar
