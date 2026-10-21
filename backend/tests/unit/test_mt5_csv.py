"""MetaTrader 5 five-minute CSV, including broker daylight-saving time."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Timeframe
from app.domain.money import Currency
from app.infrastructure.mt5_csv import parse_mt5_csv

_ASSET = Asset(
    asset_id=AssetId.parse("asset-ndx"),
    symbol="NDX",
    name="Nasdaq-100",
    asset_type=AssetType.INDEX,
    currency=Currency.parse("USD"),
    deep_intraday_enabled=True,
)

_HEADER = "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n"


def _utc(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=timezone.utc)


def test_winter_and_summer_offsets_become_utc() -> None:
    text = (
        _HEADER
        + "2024.01.15\t10:00\t100\t110\t90\t105\t50\t7\t1\n"
        + "2024.07.15\t10:00\t105\t112\t100\t108\t40\t0\t1\n"
    )

    bars = parse_mt5_csv(text, "Europe/Athens", "icmarkets", _ASSET)

    assert [bar.timestamp for bar in bars] == [
        _utc(2024, 1, 15, 8),
        _utc(2024, 7, 15, 7),
    ]
    assert bars[0].timeframe is Timeframe.M5
    assert bars[0].adjustment is Adjustment.RAW
    assert bars[0].source == "csv:mt5:icmarkets"
    assert bars[0].volume.amount == 7
    assert bars[1].volume.amount == 0
    assert bars[0].open.currency.code == "USD"


def test_repeated_local_time_uses_both_daylight_folds() -> None:
    text = (
        "2024.10.27\t03:00\t100\t110\t90\t105\t1\t2\t1\n"
        "2024.10.27\t03:00\t105\t112\t100\t108\t1\t4\t1\n"
    )

    bars = parse_mt5_csv(text, "Europe/Athens", "ic-markets", _ASSET)

    assert [bar.timestamp for bar in bars] == [
        _utc(2024, 10, 27, 0),
        _utc(2024, 10, 27, 1),
    ]
    assert bars[1].volume.amount == 4


def test_missing_hour_is_rejected() -> None:
    text = "2024.03.31\t03:00\t100\t110\t90\t105\t1\t2\t1\n"

    with pytest.raises(ValueError, match="does not exist"):
        parse_mt5_csv(text, "Europe/Athens", "icmarkets", _ASSET)


def test_unaligned_bar_and_bad_broker_are_rejected() -> None:
    text = "2024.01.15\t10:01\t100\t110\t90\t105\t1\t2\t1\n"

    with pytest.raises(ValueError, match="five-minute"):
        parse_mt5_csv(text, "Europe/Athens", "icmarkets", _ASSET)
    with pytest.raises(ValueError, match="broker"):
        parse_mt5_csv(text, "Europe/Athens", "IC Markets", _ASSET)
    with pytest.raises(ValueError, match="IANA"):
        parse_mt5_csv(text, "EET", "icmarkets", _ASSET)


def test_shorter_row_uses_its_only_volume_column() -> None:
    text = "Date;Time;Open;High;Low;Close;Volume\n2024.01.15;10:00;100;110;90;105;12\n"

    bars = parse_mt5_csv(text, "UTC", "btcfeed", _ASSET)

    assert bars[0].timestamp == _utc(2024, 1, 15, 10)
    assert bars[0].volume.amount == 12


def test_semicolon_decimal_comma_is_a_price() -> None:
    text = (
        "Date;Time;Open;High;Low;Close;Volume\n2024.01.15;10:05;100,5;110;90,25;105;1\n"
    )

    bars = parse_mt5_csv(text, "UTC", "btcfeed", _ASSET)

    assert bars[0].open.amount == Decimal("100.5")
    assert bars[0].timestamp == _utc(2024, 1, 15, 10, 5)
