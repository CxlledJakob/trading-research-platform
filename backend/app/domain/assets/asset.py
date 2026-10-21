"""Asset master record.

The canonical symbol stays on the asset. Provider symbols stay in the
provider mapping and are not part of this type.
"""

from __future__ import annotations

import enum
import re
from dataclasses import dataclass

from app.domain.ids import AssetId
from app.domain.money import Currency

_SYMBOL = re.compile(r"^[A-Z][A-Z0-9]{0,31}$")
_ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
_WKN = re.compile(r"^[A-Z0-9]{6}$")
_COUNTRY = re.compile(r"^[A-Z]{2}$")


class AssetType(enum.StrEnum):
    """V1 instrument classes."""

    STOCK = "STOCK"
    INDEX = "INDEX"
    ETF = "ETF"
    CRYPTO = "CRYPTO"

    @classmethod
    def parse(cls, value: str) -> AssetType:
        try:
            return cls(value.strip().upper())
        except ValueError as exc:
            raise ValueError(f"unknown asset type: {value}") from exc


@dataclass(frozen=True, slots=True)
class Asset:
    """Immutable master record of one instrument.

    ``asset_id`` is assigned once. The object is frozen, so the identity
    cannot be replaced in place.
    """

    asset_id: AssetId
    symbol: str
    name: str
    asset_type: AssetType
    currency: Currency
    active: bool = True
    isin: str | None = None
    wkn: str | None = None
    country: str | None = None
    exchange: str | None = None
    sector: str | None = None
    industry: str | None = None
    research_enabled: bool = False
    optimization_enabled: bool = False
    deep_intraday_enabled: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.asset_type, AssetType):
            raise TypeError("asset_type must be an AssetType")
        if not isinstance(self.currency, Currency):
            raise TypeError("currency must be a Currency")
        if not isinstance(self.active, bool):
            raise TypeError("active must be a bool")
        for field in (
            "research_enabled",
            "optimization_enabled",
            "deep_intraday_enabled",
        ):
            if not isinstance(getattr(self, field), bool):
                raise TypeError(f"{field} must be a bool")
        object.__setattr__(self, "symbol", _canonical_symbol(self.symbol))
        object.__setattr__(self, "name", _required_text(self.name, "name"))
        object.__setattr__(self, "isin", _optional_isin(self.isin))
        object.__setattr__(self, "wkn", _optional_code(self.wkn, _WKN, "wkn"))
        object.__setattr__(
            self, "country", _optional_code(self.country, _COUNTRY, "country")
        )
        object.__setattr__(self, "exchange", _optional_text(self.exchange, "exchange"))
        object.__setattr__(self, "sector", _optional_text(self.sector, "sector"))
        object.__setattr__(self, "industry", _optional_text(self.industry, "industry"))


def _canonical_symbol(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("symbol must be a str")
    symbol = value.strip()
    if _SYMBOL.fullmatch(symbol) is None:
        raise ValueError("symbol must be a canonical ticker without provider suffixes")
    return symbol


def _required_text(value: str, field: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{field} must be a str")
    text = value.strip()
    if not text:
        raise ValueError(f"{field} must not be blank")
    return text


def _optional_text(value: str | None, field: str) -> str | None:
    if value is None:
        return None
    return _required_text(value, field)


def _optional_code(
    value: str | None, pattern: re.Pattern[str], field: str
) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{field} must be a str")
    code = value.strip().upper()
    if pattern.fullmatch(code) is None:
        raise ValueError(f"{field} has an invalid format")
    return code


def _optional_isin(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("isin must be a str")
    isin = value.strip().upper()
    if _ISIN.fullmatch(isin) is None or not _isin_checksum_ok(isin):
        raise ValueError("isin has an invalid format")
    return isin


def _isin_checksum_ok(isin: str) -> bool:
    expanded: list[int] = []
    for char in isin:
        if char.isdigit():
            expanded.append(int(char))
            continue
        number = ord(char) - 55
        expanded.extend(divmod(number, 10))
    total = 0
    for index, digit in enumerate(reversed(expanded)):
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0
