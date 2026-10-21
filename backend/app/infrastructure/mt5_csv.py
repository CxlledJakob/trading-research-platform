"""MetaTrader 5 bar export.

The file time is the open time of the bar in the broker's IANA timezone.
Parsed bars are five-minute, raw, and labeled ``csv:mt5:<broker>``. Tick
volume is ignored. A missing real-volume column is stored as zero.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Sequence
from datetime import date, datetime, time, timezone
from decimal import Decimal
from io import StringIO
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from app.domain.assets.asset import Asset
from app.domain.decimals import to_decimal
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Money
from app.domain.quantity import Quantity

_BROKER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")
_ALIASES = {
    "date": "date",
    "datetime": "datetime",
    "time": "time",
    "open": "open",
    "high": "high",
    "low": "low",
    "close": "close",
    "vol": "volume",
    "volume": "volume",
    "realvolume": "volume",
}
_HEADER_KEYS = frozenset({"date", "datetime", "time", "open", "high", "low", "close"})
_PRICE_FIELDS = ("open", "high", "low", "close")


def parse_mt5_csv(
    text: str,
    timezone_name: str,
    broker: str,
    asset: Asset,
) -> tuple[Bar, ...]:
    """Read one MT5 export into raw five-minute bars in UTC."""
    zone = _zone(timezone_name)
    source = _source(broker)
    first = _first_line(text)
    table = _table(text, first)
    if not table:
        raise ValueError("csv has no bars")
    header = _is_header(table[0])
    columns = _columns(table[0]) if header else None
    body = table[1:] if header else table
    if not body:
        raise ValueError("csv has no bars")
    comma_decimal = _delimiter(first) == ";"
    drafts = [
        _draft(row, columns, comma_decimal, number)
        for number, row in _numbered(body, header)
    ]
    stamps = _stamps(drafts, zone)
    bars: list[Bar] = []
    seen: set[datetime] = set()
    for draft, stamp in zip(drafts, stamps, strict=True):
        if stamp in seen:
            raise ValueError(f"row {draft.number}: duplicate timestamp")
        seen.add(stamp)
        bars.append(_bar(asset, stamp, draft, source))
    return tuple(sorted(bars, key=lambda bar: bar.timestamp))


class _Draft:
    def __init__(
        self,
        number: int,
        local: datetime,
        prices: dict[str, Decimal],
        volume: Decimal,
    ) -> None:
        self.number = number
        self.local = local
        self.prices = prices
        self.volume = volume


def _zone(name: str) -> ZoneInfo:
    text = name.strip()
    if text != "UTC" and "/" not in text:
        raise ValueError("timezone must be an IANA name")
    try:
        zone = ZoneInfo(text)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("timezone must be an IANA name") from exc
    if text not in available_timezones() and text != "UTC":
        raise ValueError("timezone must be an IANA name")
    return zone


def _source(broker: str) -> str:
    text = broker.strip()
    if _BROKER.fullmatch(text) is None:
        raise ValueError("broker must be letters, digits, '_' or '-'")
    return f"csv:mt5:{text}"


def _first_line(text: str) -> str:
    sample = text.lstrip("\ufeff")
    return next((line for line in sample.splitlines() if line.strip()), "")


def _table(text: str, first: str) -> list[list[str]]:
    if not first:
        return []
    sample = text.lstrip("\ufeff")
    reader = csv.reader(StringIO(sample), delimiter=_delimiter(first))
    return [row for row in reader if any(cell.strip() for cell in row)]


def _delimiter(first: str) -> str:
    if "\t" in first:
        return "\t"
    if first.count(";") > first.count(","):
        return ";"
    return ","


def _is_header(row: Sequence[str]) -> bool:
    return any(_key(cell) in _HEADER_KEYS for cell in row)


def _key(cell: str) -> str:
    return cell.strip().strip("<>").strip().lower().replace(" ", "")


def _columns(header: Sequence[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for index, cell in enumerate(header):
        name = _ALIASES.get(_key(cell))
        if name is not None and name not in found:
            found[name] = index
    if any(name not in found for name in _PRICE_FIELDS):
        raise ValueError("csv header needs open, high, low, and close")
    if "date" not in found and "datetime" not in found:
        raise ValueError("csv header needs a date")
    return found


def _numbered(
    body: Sequence[Sequence[str]],
    header: bool,
) -> list[tuple[int, Sequence[str]]]:
    start = 2 if header else 1
    return [(start + offset, row) for offset, row in enumerate(body)]


def _draft(
    row: Sequence[str],
    columns: dict[str, int] | None,
    comma_decimal: bool,
    number: int,
) -> _Draft:
    try:
        local = _local_time(row, columns)
        prices = {
            name: _number(_required(row, columns, name), comma_decimal)
            for name in _PRICE_FIELDS
        }
        volume = _volume(row, columns, comma_decimal)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"row {number}: {exc}") from exc
    if local.second != 0 or local.microsecond != 0 or local.minute % 5 != 0:
        raise ValueError(f"row {number}: bar is not a five-minute bar")
    return _Draft(number, local, prices, volume)


def _local_time(row: Sequence[str], columns: dict[str, int] | None) -> datetime:
    if columns is None:
        if len(row) < 6:
            raise ValueError("csv row is incomplete")
        raw_date = row[0].strip()
        raw_time = row[1].strip()
    else:
        raw_date = _pick(row, columns, "datetime") or _pick(row, columns, "date")
        raw_time = _pick(row, columns, "time")
        if raw_date is None:
            raise ValueError("date is missing")
    if raw_time is None and " " in raw_date:
        raw_date, raw_time = raw_date.split(None, 1)
    if raw_time is None or not raw_time.strip():
        raise ValueError("time is missing")
    return datetime.combine(_day(raw_date), _clock(raw_time))


def _pick(row: Sequence[str], columns: dict[str, int], name: str) -> str | None:
    index = columns.get(name)
    if index is None or index >= len(row):
        return None
    text = row[index].strip()
    return text or None


def _required(row: Sequence[str], columns: dict[str, int] | None, name: str) -> str:
    if columns is None:
        position = {"open": 2, "high": 3, "low": 4, "close": 5}[name]
        if position >= len(row) or not row[position].strip():
            raise ValueError(f"{name} is missing")
        return row[position].strip()
    value = _pick(row, columns, name)
    if value is None:
        raise ValueError(f"{name} is missing")
    return value


def _volume(
    row: Sequence[str],
    columns: dict[str, int] | None,
    comma_decimal: bool,
) -> Decimal:
    if columns is None:
        if len(row) >= 9:
            text = row[7].strip()
        elif len(row) == 7:
            text = row[6].strip()
        else:
            text = ""
    else:
        picked = _pick(row, columns, "volume")
        text = "" if picked is None else picked
    if not text:
        return Decimal(0)
    return _number(text, comma_decimal)


def _number(text: str, comma_decimal: bool) -> Decimal:
    cleaned = text.strip().replace(" ", "").replace("\u00a0", "")
    if comma_decimal:
        if "." in cleaned and "," in cleaned:
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", ".")
    return to_decimal(cleaned)


def _day(value: str) -> date:
    text = value.strip().replace("/", ".").replace("-", ".")
    parts = text.split(".")
    if len(parts) != 3:
        raise ValueError("date must be YYYY.MM.DD")
    try:
        year, month, day = (int(part) for part in parts)
        return date(year, month, day)
    except ValueError as exc:
        raise ValueError("date must be YYYY.MM.DD") from exc


def _clock(value: str) -> time:
    parts = value.strip().split(":")
    if len(parts) == 2:
        parts.append("0")
    if len(parts) != 3:
        raise ValueError("time must be HH:MM or HH:MM:SS")
    try:
        hour, minute, second = (int(part) for part in parts)
        return time(hour, minute, second)
    except ValueError as exc:
        raise ValueError("time must be HH:MM or HH:MM:SS") from exc


def _stamps(drafts: Sequence[_Draft], zone: ZoneInfo) -> tuple[datetime, ...]:
    counts: dict[datetime, int] = {}
    stamps: list[datetime] = []
    for draft in drafts:
        fold = counts.get(draft.local, 0)
        if fold > 1:
            raise ValueError(f"row {draft.number}: duplicate timestamp")
        counts[draft.local] = fold + 1
        try:
            stamps.append(_utc(draft.local, zone, fold))
        except ValueError as exc:
            raise ValueError(f"row {draft.number}: {exc}") from exc
    return tuple(stamps)


def _utc(local: datetime, zone: ZoneInfo, fold: int) -> datetime:
    aware = local.replace(tzinfo=zone, fold=fold)
    utc = aware.astimezone(timezone.utc)
    if utc.astimezone(zone).replace(tzinfo=None) != local:
        raise ValueError("local time does not exist in this timezone")
    return utc


def _bar(asset: Asset, stamp: datetime, draft: _Draft, source: str) -> Bar:
    try:
        return Bar(
            asset_id=asset.asset_id,
            timeframe=Timeframe.M5,
            timestamp=stamp,
            open=Money.of(draft.prices["open"], asset.currency.code),
            high=Money.of(draft.prices["high"], asset.currency.code),
            low=Money.of(draft.prices["low"], asset.currency.code),
            close=Money.of(draft.prices["close"], asset.currency.code),
            volume=Quantity.of(draft.volume),
            adjustment=Adjustment.RAW,
            source=source,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"row {draft.number}: {exc}") from exc
