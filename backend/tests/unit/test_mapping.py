"""Tests for provider symbol mappings."""

import pytest

from app.domain.assets.mapping import SymbolMapping
from app.domain.ids import AssetId
from app.domain.market_data.bar import Timeframe


def test_mapping_keeps_the_provider_symbol_off_the_canonical_asset() -> None:
    mapping = SymbolMapping(
        asset_id=AssetId.parse("asset-sie"),
        provider="TwelveData",
        provider_symbol="SIE.DE",
        timeframe=Timeframe.DAILY,
        priority=1,
        market="xetr",
    )

    assert mapping.provider == "twelvedata"
    assert mapping.provider_symbol == "SIE.DE"
    assert mapping.market == "XETR"
    assert mapping.timeframe is Timeframe.DAILY


def test_mapping_accepts_an_index_provider_symbol() -> None:
    mapping = SymbolMapping(
        asset_id=AssetId.parse("asset-spx"),
        provider="yfinance",
        provider_symbol="^GSPC",
        timeframe=Timeframe.parse("1day"),
        priority=2,
    )

    assert mapping.provider_symbol == "^GSPC"
    assert mapping.market is None


def test_mapping_rejects_a_blank_or_unordered_priority() -> None:
    asset_id = AssetId.parse("asset-btc")
    with pytest.raises(ValueError, match="provider_symbol"):
        SymbolMapping(
            asset_id=asset_id,
            provider="coingecko",
            provider_symbol="BTC/USD extra",
            timeframe=Timeframe.H4,
            priority=1,
        )
    with pytest.raises(ValueError, match="priority starts at 1"):
        SymbolMapping(
            asset_id=asset_id,
            provider="coingecko",
            provider_symbol="bitcoin",
            timeframe=Timeframe.H4,
            priority=0,
        )
