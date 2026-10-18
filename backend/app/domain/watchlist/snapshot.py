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

from app.domain.analysis.indicators import last_indicators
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
    figures = last_indicators([bar.close.amount for bar in checked])
    return _row(
        asset,
        last.close,
        _daily_change(checked),
        _daily_change_amount(checked),
        figures.sma_50,
        figures.sma_100,
        figures.sma_200,
        figures.versus_sma_200,
        figures.trend,
        figures.rsi,
        figures.macd,
        figures.macd_histogram,
        last.timestamp,
    )


def watchlist_closes(
    asset: Asset,
    closes: Sequence[Decimal],
    as_of: datetime | None,
) -> WatchlistItem:
    """Build one row from daily closes. An empty series stays empty."""
    if not isinstance(asset, Asset):
        raise TypeError("asset must be an Asset")
    if not closes:
        return _empty(asset)
    if as_of is None:
        raise ValueError("a close series needs the last timestamp")
    last_close = closes[-1]
    price = Money(last_close, asset.currency)
    change = _close_change(closes)
    amount = None
    if change is not None:
        amount = Money(last_close - closes[-2], asset.currency)
    figures = last_indicators(closes)
    return _row(
        asset,
        price,
        change,
        amount,
        figures.sma_50,
        figures.sma_100,
        figures.sma_200,
        figures.versus_sma_200,
        figures.trend,
        figures.rsi,
        figures.macd,
        figures.macd_histogram,
        as_of,
    )


def _row(
    asset: Asset,
    price: Money | None,
    daily_change: Decimal | None,
    daily_change_amount: Money | None,
    sma_50: Decimal | None,
    sma_100: Decimal | None,
    sma_200: Decimal | None,
    versus_sma_200: Decimal | None,
    trend: TrendState | None,
    rsi: Decimal | None,
    macd: Decimal | None,
    macd_histogram: Decimal | None,
    as_of: datetime | None,
) -> WatchlistItem:
    return WatchlistItem(
        asset_id=asset.asset_id,
        symbol=asset.symbol,
        name=asset.name,
        currency=asset.currency,
        price=price,
        daily_change=daily_change,
        daily_change_amount=daily_change_amount,
        sma_50=sma_50,
        sma_100=sma_100,
        sma_200=sma_200,
        versus_sma_200=versus_sma_200,
        trend=trend,
        rsi=rsi,
        macd=macd,
        macd_histogram=macd_histogram,
        as_of=as_of,
    )


def _close_change(closes: Sequence[Decimal]) -> Decimal | None:
    if len(closes) < 2:
        return None
    previous = closes[-2]
    return (closes[-1] - previous) / previous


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
