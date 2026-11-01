"""Parquet storage for OHLCV bars.

One file holds one series: asset, timeframe, and adjustment. Each bar keeps
its own source label. Prices are stored as exact decimal text.
"""

from __future__ import annotations

import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.market_data.time import to_utc
from app.domain.money import Money
from app.domain.quantity import Quantity
from app.infrastructure.storage.errors import StorageError


@dataclass(frozen=True, slots=True)
class StoredScan:
    """Facts for one series, without building a bar per row."""

    bar_count: int
    first: datetime | None
    last: datetime | None
    duplicate: bool
    backward: bool
    ohlc_ok: bool
    utc: bool
    adjustment: str | None
    source: str | None


@dataclass(frozen=True, slots=True)
class StoredCloses:
    """Close prices of one stored series, without the other bar fields.

    ``timestamps`` holds the UTC bar time of each close, in the same order.
    """

    currency: str
    as_of: datetime | None
    closes: tuple[Decimal, ...]
    timestamps: tuple[datetime, ...] = ()


_PATH_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SCHEMA_KEY = b"trp_bar_schema"
_SCHEMA_VERSION = b"1"

_SCHEMA = pa.schema(
    [
        pa.field("asset_id", pa.string(), nullable=False),
        pa.field("timeframe", pa.string(), nullable=False),
        pa.field("adjustment", pa.string(), nullable=False),
        pa.field("timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("open", pa.string(), nullable=False),
        pa.field("high", pa.string(), nullable=False),
        pa.field("low", pa.string(), nullable=False),
        pa.field("close", pa.string(), nullable=False),
        pa.field("volume", pa.string(), nullable=False),
        pa.field("currency", pa.string(), nullable=False),
        pa.field("source", pa.string(), nullable=False),
    ],
    metadata={_SCHEMA_KEY: _SCHEMA_VERSION},
)


class ParquetBarStore:
    """Reads and writes bar series under ``{root}/{asset_id}/{timeframe}``."""

    def __init__(self, root: Path) -> None:
        self._root = Path(root)

    def write(self, bars: Sequence[Bar]) -> None:
        """Append bars to one series.

        A timestamp that is already stored is rejected. The existing file
        stays in place when the write is rejected.
        """
        if not bars:
            raise StorageError("bars must not be empty")
        sample = bars[0]
        _require_one_series(bars, sample)
        path = _series_path(
            self._root, sample.asset_id, sample.timeframe, sample.adjustment
        )
        existing = self._read_path(
            path, sample.asset_id, sample.timeframe, sample.adjustment
        )
        if existing and existing[0].open.currency != sample.open.currency:
            raise StorageError("bar currency differs from the stored series")
        seen = {bar.timestamp for bar in existing}
        for bar in bars:
            if bar.timestamp in seen:
                stamp = bar.timestamp.isoformat()
                raise StorageError(f"bar timestamp already exists: {stamp}")
            seen.add(bar.timestamp)
        combined = tuple(sorted((*existing, *bars), key=lambda bar: bar.timestamp))
        _atomic_write(path, combined)

    def upsert(self, bars: Sequence[Bar]) -> None:
        """Insert bars and replace a stored bar that has the same timestamp.

        Older bars that are absent from ``bars`` stay in the file. A rejected
        batch leaves the existing file unchanged.
        """
        if not bars:
            raise StorageError("bars must not be empty")
        sample = bars[0]
        _require_one_series(bars, sample)
        path = _series_path(
            self._root, sample.asset_id, sample.timeframe, sample.adjustment
        )
        existing = self._read_path(
            path, sample.asset_id, sample.timeframe, sample.adjustment
        )
        if existing and existing[0].open.currency != sample.open.currency:
            raise StorageError("bar currency differs from the stored series")
        if any(bar.source != sample.source for bar in existing):
            raise StorageError("bar source differs from the stored series")
        merged = {bar.timestamp: bar for bar in existing}
        for bar in bars:
            merged[bar.timestamp] = bar
        combined = tuple(sorted(merged.values(), key=lambda bar: bar.timestamp))
        _atomic_write(path, combined)

    def read(
        self,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> tuple[Bar, ...]:
        """Return the series in timestamp order.

        ``start`` and ``end`` are inclusive. A missing file is an empty series.
        """
        start_utc = _bound(start, "start")
        end_utc = _bound(end, "end")
        if start_utc is not None and end_utc is not None and start_utc > end_utc:
            raise StorageError("start must not be after end")
        path = _series_path(self._root, asset_id, timeframe, adjustment)
        bars = self._read_path(path, asset_id, timeframe, adjustment)
        return tuple(
            bar
            for bar in bars
            if (start_utc is None or bar.timestamp >= start_utc)
            and (end_utc is None or bar.timestamp <= end_utc)
        )

    def _read_path(
        self,
        path: Path,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
    ) -> tuple[Bar, ...]:
        if not path.is_file():
            return ()
        table = pq.read_table(path)
        metadata = table.schema.metadata or {}
        if metadata.get(_SCHEMA_KEY) != _SCHEMA_VERSION:
            raise StorageError("unsupported bar file")
        bars = tuple(
            _bar_from_row(row, asset_id, timeframe, adjustment)
            for row in table.to_pylist()
        )
        timestamps = [bar.timestamp for bar in bars]
        if len(timestamps) != len(set(timestamps)):
            raise StorageError("stored series contains a duplicate timestamp")
        return tuple(sorted(bars, key=lambda bar: bar.timestamp))

    def scan(
        self,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
    ) -> StoredScan | None:
        """Read series facts. A missing file is None."""
        path = _series_path(self._root, asset_id, timeframe, adjustment)
        if not path.is_file():
            return None
        table = pq.read_table(
            path,
            columns=[
                "asset_id",
                "timeframe",
                "adjustment",
                "timestamp",
                "open",
                "high",
                "low",
                "close",
                "source",
            ],
        )
        metadata = table.schema.metadata or {}
        if metadata.get(_SCHEMA_KEY) != _SCHEMA_VERSION:
            raise StorageError("unsupported bar file")
        if table.num_rows == 0:
            return StoredScan(0, None, None, False, False, True, True, None, None)
        _require_identity(table, asset_id, timeframe, adjustment)
        timestamps = table.column("timestamp")
        duplicate, backward = _adjacent_order(timestamps)
        first = pc.min(timestamps).as_py() if backward else timestamps[0].as_py()
        last = pc.max(timestamps).as_py() if backward else timestamps[-1].as_py()
        return StoredScan(
            bar_count=table.num_rows,
            first=first if isinstance(first, datetime) else None,
            last=last if isinstance(last, datetime) else None,
            duplicate=duplicate,
            backward=backward,
            ohlc_ok=_ohlc_holds(table),
            utc=_timestamp_is_utc(table),
            adjustment=_only(table.column("adjustment")),
            source=_only(table.column("source")),
        )

    def series_stamp(
        self,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
    ) -> tuple[int, int] | None:
        """Return the file mtime and size, or None when the series is absent."""
        path = _series_path(self._root, asset_id, timeframe, adjustment)
        if not path.is_file():
            return None
        stat = path.stat()
        return stat.st_mtime_ns, stat.st_size

    def read_closes(
        self,
        asset_id: AssetId,
        timeframe: Timeframe,
        adjustment: Adjustment,
    ) -> StoredCloses:
        """Return the close and timestamp columns and the last bar time.

        A missing file is an empty series. The file is written in time order,
        so the last row is the latest bar.
        """
        path = _series_path(self._root, asset_id, timeframe, adjustment)
        if not path.is_file():
            return StoredCloses("", None, ())
        table = pq.read_table(
            path,
            columns=[
                "asset_id",
                "timeframe",
                "adjustment",
                "timestamp",
                "close",
                "currency",
            ],
        )
        metadata = table.schema.metadata or {}
        if metadata.get(_SCHEMA_KEY) != _SCHEMA_VERSION:
            raise StorageError("unsupported bar file")
        if table.num_rows == 0:
            return StoredCloses("", None, ())
        expected = {
            "asset_id": asset_id.value,
            "timeframe": timeframe.value,
            "adjustment": adjustment.value,
        }
        for name, value in expected.items():
            if not _column_equals(table.column(name), value):
                raise StorageError("stored bar does not match its series file")
        currencies = table.column("currency")
        currency = currencies[0].as_py()
        if not isinstance(currency, str) or not _column_equals(currencies, currency):
            raise StorageError("ohlc prices must share one currency")
        moments = table.column("timestamp").to_pylist()
        if not all(isinstance(moment, datetime) for moment in moments):
            raise StorageError("stored timestamp is invalid")
        timestamps = tuple(to_utc(moment) for moment in moments)
        closes = tuple(
            Decimal(str(value)) for value in table.column("close").to_pylist()
        )
        return StoredCloses(currency, timestamps[-1], closes, timestamps)


def _require_identity(
    table: pa.Table,
    asset_id: AssetId,
    timeframe: Timeframe,
    adjustment: Adjustment,
) -> None:
    expected = {
        "asset_id": asset_id.value,
        "timeframe": timeframe.value,
        "adjustment": adjustment.value,
    }
    for name, value in expected.items():
        if not _column_equals(table.column(name), value):
            raise StorageError("stored bar does not match its series file")


def _adjacent_order(timestamps: pa.ChunkedArray) -> tuple[bool, bool]:
    count = len(timestamps)
    if count < 2:
        return False, False
    previous = timestamps.slice(0, count - 1)
    current = timestamps.slice(1)
    duplicate = bool(pc.any(pc.equal(current, previous)).as_py())
    backward = bool(pc.any(pc.less(current, previous)).as_py())
    return duplicate, backward


def _ohlc_holds(table: pa.Table) -> bool:
    try:
        open_ = pc.cast(table.column("open"), pa.float64(), safe=False)
        high = pc.cast(table.column("high"), pa.float64(), safe=False)
        low = pc.cast(table.column("low"), pa.float64(), safe=False)
        close = pc.cast(table.column("close"), pa.float64(), safe=False)
    except (pa.ArrowInvalid, pa.ArrowNotImplementedError):
        return False
    checks = (
        pc.greater(open_, 0),
        pc.greater(high, 0),
        pc.greater(low, 0),
        pc.greater(close, 0),
        pc.greater_equal(high, low),
        pc.greater_equal(high, open_),
        pc.greater_equal(high, close),
        pc.less_equal(low, open_),
        pc.less_equal(low, close),
    )
    return all(bool(pc.all(item).as_py()) for item in checks)


def _timestamp_is_utc(table: pa.Table) -> bool:
    zone = table.schema.field("timestamp").type.tz
    return isinstance(zone, str) and zone.upper() == "UTC"


def _only(column: pa.ChunkedArray) -> str | None:
    values = pc.unique(column).to_pylist()
    if len(values) != 1 or not isinstance(values[0], str):
        return None
    return values[0]


def _column_equals(column: pa.ChunkedArray, value: str) -> bool:
    return bool(pc.all(pc.equal(column, value)).as_py())


def _require_one_series(bars: Sequence[Bar], sample: Bar) -> None:
    for bar in bars:
        if (
            bar.asset_id != sample.asset_id
            or bar.timeframe != sample.timeframe
            or bar.adjustment != sample.adjustment
        ):
            raise StorageError("bars must belong to one series")
        if bar.open.currency != sample.open.currency:
            raise StorageError("ohlc prices must share one currency")


def _series_path(
    root: Path,
    asset_id: AssetId,
    timeframe: Timeframe,
    adjustment: Adjustment,
) -> Path:
    if _PATH_ID.fullmatch(asset_id.value) is None:
        raise StorageError("asset_id cannot be used as a market-data directory name")
    return root / asset_id.value / timeframe.value / f"{adjustment.value}.parquet"


def _atomic_write(path: Path, bars: Sequence[Bar]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        table = pa.Table.from_pylist(
            [_row_from_bar(bar) for bar in bars], schema=_SCHEMA
        )
        pq.write_table(table, temporary, compression="snappy")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _row_from_bar(bar: Bar) -> dict[str, object]:
    return {
        "asset_id": bar.asset_id.value,
        "timeframe": bar.timeframe.value,
        "adjustment": bar.adjustment.value,
        "timestamp": bar.timestamp,
        "open": format(bar.open.amount, "f"),
        "high": format(bar.high.amount, "f"),
        "low": format(bar.low.amount, "f"),
        "close": format(bar.close.amount, "f"),
        "volume": format(bar.volume.amount, "f"),
        "currency": bar.open.currency.code,
        "source": bar.source,
    }


def _bar_from_row(
    row: dict[str, object],
    asset_id: AssetId,
    timeframe: Timeframe,
    adjustment: Adjustment,
) -> Bar:
    if (
        row["asset_id"] != asset_id.value
        or row["timeframe"] != timeframe.value
        or row["adjustment"] != adjustment.value
    ):
        raise StorageError("stored bar does not match its series file")
    currency = str(row["currency"])
    timestamp = row["timestamp"]
    if not isinstance(timestamp, datetime):
        raise StorageError("stored timestamp is invalid")
    return Bar(
        asset_id=asset_id,
        timeframe=timeframe,
        timestamp=timestamp,
        open=Money.of(str(row["open"]), currency),
        high=Money.of(str(row["high"]), currency),
        low=Money.of(str(row["low"]), currency),
        close=Money.of(str(row["close"]), currency),
        volume=Quantity.of(str(row["volume"])),
        adjustment=adjustment,
        source=str(row["source"]),
    )


def _bound(value: datetime | None, field: str) -> datetime | None:
    if value is None:
        return None
    try:
        return to_utc(value)
    except (TypeError, ValueError) as exc:
        raise StorageError(f"{field} must be a timezone-aware datetime") from exc
