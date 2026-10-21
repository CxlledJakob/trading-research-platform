"""Normalized OHLCV bar.

Prices share one currency. V1 does not convert a bar into another currency.
The source label records where the bar came from. Provider-specific parsing
does not live here.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime

from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.time import to_utc
from app.domain.money import Money
from app.domain.quantity import Quantity


class Timeframe(enum.StrEnum):
    """Stored bar sizes.

    One hour is outside V2. Five minutes are the deep-asset CSV import.
    Backtests still signal on the daily bars.
    """

    DAILY = "1day"
    H4 = "4h"
    M5 = "5min"

    @classmethod
    def parse(cls, value: str) -> Timeframe:
        try:
            return cls(value)
        except ValueError as exc:
            raise ValueError("timeframe must be 1day, 4h, or 5min") from exc


class Adjustment(enum.StrEnum):
    """Stored adjustment status of a bar."""

    RAW = "raw"
    SPLIT = "split"
    OTHER = "other"

    @classmethod
    def parse(cls, value: str) -> Adjustment:
        try:
            return cls(value)
        except ValueError as exc:
            raise ValueError("adjustment must be raw, split, or other") from exc


def series_adjustment(asset_type: AssetType) -> Adjustment:
    """Return the adjustment V1 stores for an instrument.

    Stocks, ETFs, and indexes are split-adjusted. Dividends stay in the
    price. Crypto has no splits, so that series stays raw.
    """
    if asset_type is AssetType.CRYPTO:
        return Adjustment.RAW
    return Adjustment.SPLIT


@dataclass(frozen=True, slots=True)
class Bar:
    """One OHLCV bar for one asset and one timeframe."""

    asset_id: AssetId
    timeframe: Timeframe
    timestamp: datetime
    open: Money
    high: Money
    low: Money
    close: Money
    volume: Quantity
    adjustment: Adjustment
    source: str

    def __post_init__(self) -> None:
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.timeframe, Timeframe):
            raise TypeError("timeframe must be a Timeframe")
        if not isinstance(self.adjustment, Adjustment):
            raise TypeError("adjustment must be an Adjustment")
        if not isinstance(self.volume, Quantity):
            raise TypeError("volume must be a Quantity")
        object.__setattr__(self, "timestamp", to_utc(self.timestamp))
        object.__setattr__(self, "source", _source(self.source))
        prices = (self.open, self.high, self.low, self.close)
        for price in prices:
            if not isinstance(price, Money):
                raise TypeError("ohlc prices must be Money")
            if price.amount <= 0:
                raise ValueError("ohlc prices must be positive")
        currency = self.open.currency
        if any(price.currency != currency for price in prices[1:]):
            raise ValueError("ohlc prices must share one currency")
        if self.high < self.low:
            raise ValueError("high must be greater than or equal to low")
        if self.high < self.open or self.high < self.close:
            raise ValueError("high must cover open and close")
        if self.low > self.open or self.low > self.close:
            raise ValueError("low must cover open and close")

    def matches_asset(self, asset: Asset) -> None:
        """Reject a bar whose identity or currency differs from the asset."""
        if self.asset_id != asset.asset_id:
            raise ValueError("bar belongs to another asset")
        if self.open.currency != asset.currency:
            raise ValueError("bar currency differs from the asset currency")


def _source(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("source must be a str")
    text = value.strip()
    if not text:
        raise ValueError("source must not be blank")
    return text
