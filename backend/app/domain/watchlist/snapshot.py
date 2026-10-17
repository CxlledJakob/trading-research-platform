"""Last daily snapshot for every stored asset.

A custom list is V2. V1 shows the stored catalog. Price is the last daily
close. The daily change is that close minus the previous close, both as an
amount and as a fraction of the previous close. Indicators are the last
point of the V1 daily analysis.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.analysis.engine import analyze
from app.domain.analysis.model import TrendState, require_bars
from app.domain.assets.asset import Asset
from app.domain.ids import AssetId
from app.domain.market_data.bar import Bar, Timeframe
from app.domain.money import Currency, Money


@dataclass(frozen=True, slots=True)
class WatchlistItem:
    """One asset row. Missing bars leave the figures empty."""

    asset_id: AssetId
    symbol: str
    name: str
    currency: Currency
    price: Money | None
    daily_change: Decimal | None
    daily_change_amount: Money | None
    sma_50: Decimal | None
    sma_100: Decimal | None
    sma_200: Decimal | None
    versus_sma_200: Decimal | None
    trend: TrendState | None
    rsi: Decimal | None
    macd: Decimal | None
    macd_histogram: Decimal | None
    as_of: datetime | None


@dataclass(frozen=True, slots=True)
class Watchlist:
    """Stored assets in the order they were supplied."""

    items: tuple[WatchlistItem, ...]

    def __post_init__(self) -> None:
        items = tuple(self.items)
        for item in items:
            if not isinstance(item, WatchlistItem):
                raise TypeError("watchlist items must be WatchlistItem values")
        object.__setattr__(self, "items", items)


def watchlist_item(asset: Asset, bars: Sequence[Bar]) -> WatchlistItem:
    """Build one row from an asset and its daily bars."""
    if not isinstance(asset, Asset):
        raise TypeError("asset must be an Asset")
    if not bars:
        return _empty(asset)
    checked = require_bars(bars)
    first = checked[0]
    if first.asset_id != asset.asset_id:
        raise ValueError("bars must belong to the asset")
    if first.timeframe != Timeframe.DAILY:
        raise ValueError("watchlist uses daily bars")
    if first.close.currency != asset.currency:
        raise ValueError("bars must use the asset currency")
    last = checked[-1]
    analysis = analyze(checked)
    return WatchlistItem(
        asset_id=asset.asset_id,
        symbol=asset.symbol,
        name=asset.name,
        currency=asset.currency,
        price=last.close,
        daily_change=_daily_change(checked),
        daily_change_amount=_daily_change_amount(checked),
        sma_50=analysis.sma_50.points[-1].value,
        sma_100=analysis.sma_100.points[-1].value,
        sma_200=analysis.sma_200.points[-1].value,
        versus_sma_200=analysis.versus_sma_200[-1].value,
        trend=analysis.trend[-1].state,
        rsi=analysis.rsi.points[-1].value,
        macd=analysis.macd.points[-1].value,
        macd_histogram=analysis.macd_histogram.points[-1].value,
        as_of=last.timestamp,
    )


def _empty(asset: Asset) -> WatchlistItem:
    return WatchlistItem(
        asset_id=asset.asset_id,
        symbol=asset.symbol,
        name=asset.name,
        currency=asset.currency,
        price=None,
        daily_change=None,
        daily_change_amount=None,
        sma_50=None,
        sma_100=None,
        sma_200=None,
        versus_sma_200=None,
        trend=None,
        rsi=None,
        macd=None,
        macd_histogram=None,
        as_of=None,
    )


def _daily_change(bars: Sequence[Bar]) -> Decimal | None:
    if len(bars) < 2:
        return None
    previous = bars[-2].close.amount
    return (bars[-1].close.amount - previous) / previous


def _daily_change_amount(bars: Sequence[Bar]) -> Money | None:
    if len(bars) < 2:
        return None
    last = bars[-1].close
    return Money(last.amount - bars[-2].close.amount, last.currency)
