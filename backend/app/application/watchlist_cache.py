"""Remember the last watchlist row for an unchanged series file.

Opening the watchlist used to reread every daily close. The cache keeps the
row that was calculated for a file of the same size and mtime. Since WP22 a
daily entry also holds the insights; an entry without the current version
is calculated again. A four-hour entry holds only the five-day sparkline.
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from app.domain.analysis.model import TrendState
from app.domain.assets.asset import Asset
from app.domain.market_data.bar import Timeframe
from app.domain.money import Money
from app.domain.watchlist.insights import (
    AutoLabel,
    Insights,
    Period,
    Spark,
    SparkRange,
)
from app.domain.watchlist.snapshot import WatchlistItem

_FILE = "watchlist_cache.json"
_VERSION = 2


def cache_path(root: Path) -> Path:
    return root / "market" / _FILE


def load_cache(path: Path) -> dict[str, dict[str, object]]:
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return {}
    if not isinstance(loaded, dict):
        return {}
    return {
        str(key): value
        for key, value in loaded.items()
        if isinstance(key, str) and isinstance(value, dict)
    }


def save_cache(path: Path, cache: dict[str, dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(cache), encoding="utf-8")
    temporary.replace(path)


def cache_key(asset: Asset, timeframe: str, adjustment: str) -> str:
    return f"{asset.asset_id.value}|{timeframe}|{adjustment}"


def fresh(entry: dict[str, object], stamp: tuple[int, int]) -> bool:
    return entry.get("mtime_ns") == stamp[0] and entry.get("size") == stamp[1]


def dump_row(stamp: tuple[int, int], item: WatchlistItem) -> dict[str, object]:
    return {
        "mtime_ns": stamp[0],
        "size": stamp[1],
        "price": _decimal(None if item.price is None else item.price.amount),
        "change": _decimal(item.daily_change),
        "amount": _decimal(
            None
            if item.daily_change_amount is None
            else item.daily_change_amount.amount
        ),
        "sma_50": _decimal(item.sma_50),
        "sma_100": _decimal(item.sma_100),
        "sma_200": _decimal(item.sma_200),
        "versus_sma_200": _decimal(item.versus_sma_200),
        "trend": None if item.trend is None else item.trend.value,
        "rsi": _decimal(item.rsi),
        "macd": _decimal(item.macd),
        "macd_histogram": _decimal(item.macd_histogram),
        "as_of": None if item.as_of is None else item.as_of.isoformat(),
    }


def load_row(asset: Asset, entry: dict[str, object]) -> WatchlistItem | None:
    try:
        trend = entry.get("trend")
        return WatchlistItem(
            asset_id=asset.asset_id,
            symbol=asset.symbol,
            name=asset.name,
            currency=asset.currency,
            price=_money(entry.get("price"), asset),
            daily_change=_optional_decimal(entry.get("change")),
            daily_change_amount=_money(entry.get("amount"), asset),
            sma_50=_optional_decimal(entry.get("sma_50")),
            sma_100=_optional_decimal(entry.get("sma_100")),
            sma_200=_optional_decimal(entry.get("sma_200")),
            versus_sma_200=_optional_decimal(entry.get("versus_sma_200")),
            trend=None if trend is None else TrendState(str(trend)),
            rsi=_optional_decimal(entry.get("rsi")),
            macd=_optional_decimal(entry.get("macd")),
            macd_histogram=_optional_decimal(entry.get("macd_histogram")),
            as_of=_time(entry.get("as_of")),
        )
    except (TypeError, ValueError, KeyError):
        return None


def dump_insights(insights: Insights) -> dict[str, object]:
    return {
        "v": _VERSION,
        "performance": {
            period.value: _decimal(value)
            for period, value in insights.performance.items()
        },
        "distance_sma_200": _decimal(insights.distance_sma_200),
        "labels": [label.value for label in insights.labels],
        "sparks": {
            spark_range.value: dump_spark(spark)
            for spark_range, spark in insights.sparks.items()
        },
    }


def load_insights(entry: dict[str, object]) -> Insights | None:
    data = entry.get("insights")
    if not isinstance(data, dict) or data.get("v") != _VERSION:
        return None
    try:
        performance = data["performance"]
        labels = data["labels"]
        sparks = data["sparks"]
        if not isinstance(performance, dict):
            raise TypeError("cached performance must be an object")
        if not isinstance(labels, list) or not isinstance(sparks, dict):
            raise TypeError("cached labels and sparks have the wrong shape")
        loaded: dict[SparkRange, Spark] = {}
        for key, value in sparks.items():
            spark = load_spark(value)
            if spark is None:
                return None
            loaded[SparkRange(key)] = spark
        return Insights(
            performance={
                period: _optional_decimal(performance.get(period.value))
                for period in Period
            },
            distance_sma_200=_optional_decimal(data.get("distance_sma_200")),
            labels=tuple(AutoLabel(str(label)) for label in labels),
            sparks=loaded,
        )
    except (TypeError, ValueError, KeyError):
        return None


def dump_spark(spark: Spark) -> dict[str, object]:
    return {
        "range": spark.range.value,
        "timeframe": spark.timeframe.value,
        "start": spark.start.isoformat(),
        "end": spark.end.isoformat(),
        "change": _decimal(spark.change),
        "closes": [format(value, "f") for value in spark.closes],
    }


def load_spark(value: object) -> Spark | None:
    if not isinstance(value, dict):
        return None
    try:
        closes = value["closes"]
        start = _time(value["start"])
        end = _time(value["end"])
        if not isinstance(closes, list) or start is None or end is None:
            raise TypeError("cached sparkline has the wrong shape")
        return Spark(
            range=SparkRange(str(value["range"])),
            timeframe=Timeframe.parse(str(value["timeframe"])),
            start=start,
            end=end,
            change=_optional_decimal(value.get("change")),
            closes=tuple(Decimal(str(close)) for close in closes),
        )
    except (TypeError, ValueError, KeyError, ArithmeticError):
        return None


def dump_intraday(stamp: tuple[int, int], spark: Spark | None) -> dict[str, object]:
    return {
        "mtime_ns": stamp[0],
        "size": stamp[1],
        "v": _VERSION,
        "spark": None if spark is None else dump_spark(spark),
    }


def load_intraday(entry: dict[str, object]) -> tuple[bool, Spark | None]:
    """Whether the entry is usable, and its five-day sparkline."""
    if entry.get("v") != _VERSION:
        return False, None
    value = entry.get("spark")
    if value is None:
        return True, None
    spark = load_spark(value)
    return spark is not None, spark


def _decimal(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value, "f")


def _optional_decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("cached decimal must be text")
    return Decimal(value)


def _money(value: object, asset: Asset) -> Money | None:
    amount = _optional_decimal(value)
    if amount is None:
        return None
    return Money(amount, asset.currency)


def _time(value: object) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("cached timestamp must be text")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("cached timestamp must be timezone-aware")
    return parsed
