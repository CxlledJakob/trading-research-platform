"""Tests for the asset master record."""

import dataclasses

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.money import Currency


def _asset(**overrides: object) -> Asset:
    values: dict[str, object] = {
        "asset_id": AssetId.parse("asset-aapl"),
        "symbol": "AAPL",
        "name": "Apple",
        "asset_type": AssetType.STOCK,
        "currency": Currency.parse("USD"),
        "isin": "US0378331005",
        "country": "us",
        "exchange": "XNAS",
    }
    values.update(overrides)
    return Asset(**values)  # type: ignore[arg-type]


def test_asset_keeps_canonical_symbol_and_identity() -> None:
    asset = _asset()

    assert asset.asset_id.value == "asset-aapl"
    assert asset.symbol == "AAPL"
    assert asset.asset_type is AssetType.STOCK
    assert asset.currency.code == "USD"
    assert asset.isin == "US0378331005"
    assert asset.country == "US"
    assert asset.active is True


def test_asset_id_cannot_be_replaced() -> None:
    asset = _asset()

    with pytest.raises(dataclasses.FrozenInstanceError):
        asset.asset_id = AssetId.generate()  # type: ignore[misc]


def test_generated_asset_id_is_stable_once_assigned() -> None:
    asset_id = AssetId.generate()
    asset = _asset(asset_id=asset_id)

    assert asset.asset_id == AssetId.parse(asset_id.value)


def test_provider_symbol_suffix_is_rejected() -> None:
    with pytest.raises(ValueError, match="canonical ticker"):
        _asset(symbol="SIE.DE")
    with pytest.raises(ValueError, match="canonical ticker"):
        _asset(symbol="BTC/USD")


def test_invalid_isin_is_rejected() -> None:
    with pytest.raises(ValueError, match="isin"):
        _asset(isin="US0378331006")


def test_research_flags_default_off_and_reject_integers() -> None:
    asset = _asset()

    assert asset.research_enabled is False
    assert asset.optimization_enabled is False
    assert asset.deep_intraday_enabled is False
    with pytest.raises(TypeError, match="research_enabled"):
        _asset(research_enabled=1)


def test_asset_type_parse_rejects_unknown_values() -> None:
    assert AssetType.parse("etf") is AssetType.ETF
    with pytest.raises(ValueError, match="unknown asset type"):
        AssetType.parse("FOREX")
