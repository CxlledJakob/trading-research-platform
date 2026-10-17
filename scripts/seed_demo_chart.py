"""Write one local demo series so the chart has something to draw.

The series is synthetic. It is not a market price and it is not part of the
starter list. The asset stays inactive, so a later data update skips it.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import open_storage

DEMO_ASSET_ID = "asset-demo"
DEMO_SYMBOL = "DEMO"
_DAILY_COUNT = 260
_FOUR_HOUR_DAYS = 40
_END = datetime(2026, 10, 16, tzinfo=timezone.utc)


def main() -> int:
    """Store the demo asset and its Daily and 4H bars under ``data/``."""
    root = Path(__file__).resolve().parents[1]
    asset, daily, intraday = build_demo_series()
    storage = open_storage(root / "data")
    try:
        stored = storage.assets.get(asset.asset_id)
        if stored is None:
            storage.assets.insert(asset)
        storage.upsert_bars(daily)
        storage.upsert_bars(intraday)
    finally:
        storage.close()
    print(f"{DEMO_SYMBOL} daily {len(daily)} 4h {len(intraday)}")
    return 0


def build_demo_series() -> tuple[Asset, tuple[Bar, ...], tuple[Bar, ...]]:
    """Return a fixed inactive asset and two bar series."""
    asset = Asset(
        asset_id=AssetId.parse(DEMO_ASSET_ID),
        symbol=DEMO_SYMBOL,
        name="Demo-Serie",
        asset_type=AssetType.STOCK,
        currency=Currency.parse("EUR"),
        active=False,
    )
    closes = _walk(_DAILY_COUNT)
    daily = tuple(
        _bar(
            asset,
            Timeframe.DAILY,
            _END - timedelta(days=_DAILY_COUNT - 1 - index),
            closes[index - 1] if index else closes[0],
            closes[index],
        )
        for index in range(_DAILY_COUNT)
    )
    intraday: list[Bar] = []
    for bar in daily[-_FOUR_HOUR_DAYS:]:
        day = bar.timestamp
        intraday.append(
            _bar(
                asset,
                Timeframe.H4,
                day.replace(hour=8),
                float(bar.open.amount),
                float(bar.close.amount),
            )
        )
        intraday.append(
            _bar(
                asset,
                Timeframe.H4,
                day.replace(hour=12),
                float(bar.close.amount),
                float(bar.high.amount),
            )
        )
    return asset, daily, tuple(intraday)


def _walk(count: int) -> list[float]:
    state = 17
    value = 100.0
    closes: list[float] = []
    for _ in range(count):
        state = (1103515245 * state + 12345) % 2**31
        step = ((state % 200) - 95) / 80
        value = min(180.0, max(40.0, value + step))
        closes.append(value)
    return closes


def _bar(
    asset: Asset,
    timeframe: Timeframe,
    timestamp: datetime,
    open_: float,
    close: float,
) -> Bar:
    return Bar(
        asset_id=asset.asset_id,
        timeframe=timeframe,
        timestamp=timestamp,
        open=_money(open_),
        high=_money(max(open_, close) + 0.5),
        low=_money(min(open_, close) - 0.5),
        close=_money(close),
        volume=Quantity.of("1000"),
        adjustment=Adjustment.SPLIT,
        source="demo",
    )


def _money(value: float) -> Money:
    return Money.of(f"{value:.4f}", "EUR")


if __name__ == "__main__":
    sys.exit(main())
