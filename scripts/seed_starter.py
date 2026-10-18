"""Store the WP1 starter assets and one mapping per series.

The mapping comes from the capability matrix. Yahoo is preferred for a
daily series. A 4-hour series uses Alpaca, then Twelve Data, and only when
that row is available or partial. CoinGecko is not a V1 bar source. An index
ETF candidate is not stored as a mapping. Running the script again keeps the
existing asset identity and adds only missing mappings.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from app.domain.assets.asset import Asset, AssetType
from app.domain.assets.mapping import SymbolMapping
from app.domain.ids import AssetId
from app.domain.market_data.bar import Timeframe
from app.domain.money import Currency
from app.infrastructure.storage import open_storage
from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.store import Storage
from scripts.provider_poc.assets import StarterAsset, starter_assets

_ORDER = ("yfinance", "alpaca", "twelvedata")
_RANK = {"AVAILABLE": 0, "PARTIAL": 1}
_INDEX_CURRENCY = {
    "SPX": "USD",
    "DJI": "USD",
    "NDX": "USD",
    "RUT": "USD",
    "DAX": "EUR",
    "CAC40": "EUR",
    "STOXX50": "EUR",
    "FTSE100": "GBP",
    "HSI": "HKD",
    "NIKKEI225": "JPY",
}
_COUNTRIES = frozenset({"US", "DE", "HK", "JP"})


def choose_rows(rows: tuple[dict[str, str], ...]) -> tuple[dict[str, str], ...]:
    """Pick one provider row for each symbol and timeframe."""
    best: dict[tuple[str, str], tuple[tuple[int, int], dict[str, str]]] = {}
    for row in rows:
        provider = row["provider"]
        if provider not in _ORDER or not row["provider_symbol"].strip():
            continue
        rank = _RANK.get(row["availability"])
        if rank is None:
            continue
        key = (row["symbol"], row["timeframe"])
        score = (rank, _ORDER.index(provider))
        current = best.get(key)
        if current is None or score < current[0]:
            best[key] = (score, row)
    return tuple(item[1] for _, item in sorted(best.items()))


def seed_starter(
    storage: Storage,
    assets: tuple[StarterAsset, ...],
    rows: tuple[dict[str, str], ...],
) -> tuple[int, int]:
    """Insert missing assets and mappings. Return the two counts."""
    chosen = choose_rows(rows)
    by_symbol = {asset.symbol: asset for asset in assets}
    created = 0
    mappings = 0
    stored: dict[str, Asset] = {}
    for starter in assets:
        existing = storage.assets.get_by_symbol(starter.symbol)
        if existing is None:
            existing = _asset(starter)
            storage.assets.insert(existing)
            created += 1
        stored[starter.symbol] = existing
    for row in chosen:
        starter = by_symbol.get(row["symbol"])
        asset = stored.get(row["symbol"])
        if starter is None or asset is None:
            continue
        mapping = SymbolMapping(
            asset.asset_id,
            row["provider"],
            row["provider_symbol"],
            Timeframe.parse(row["timeframe"]),
            1,
            market=starter.listing_region,
        )
        try:
            storage.mappings.insert(mapping)
        except StorageError:
            continue
        mappings += 1
    return created, mappings


def read_matrix(path: Path) -> tuple[dict[str, str], ...]:
    """Read the committed capability matrix."""
    with path.open(encoding="utf-8", newline="") as handle:
        return tuple(csv.DictReader(handle))


def main() -> int:
    """Seed ``data/`` from the starter list and the WP1 matrix."""
    root = Path(__file__).resolve().parents[1]
    storage = open_storage(root / "data")
    try:
        created, mappings = seed_starter(
            storage,
            starter_assets(),
            read_matrix(root / "docs" / "wp1" / "capability_matrix.csv"),
        )
    finally:
        storage.close()
    print(f"assets {created} mappings {mappings}")
    return 0


def _asset(starter: StarterAsset) -> Asset:
    country = starter.listing_region if starter.listing_region in _COUNTRIES else None
    exchange = "XETRA" if country == "DE" and starter.asset_type == "STOCK" else None
    return Asset(
        asset_id=AssetId.parse(f"asset-{starter.symbol.lower()}"),
        symbol=starter.symbol,
        name=starter.symbol,
        asset_type=AssetType.parse(starter.asset_type),
        currency=Currency.parse(_currency(starter)),
        active=True,
        country=country,
        exchange=exchange,
    )


def _currency(starter: StarterAsset) -> str:
    if starter.asset_type == "CRYPTO":
        return "USD"
    if starter.asset_type == "INDEX":
        return _INDEX_CURRENCY[starter.symbol]
    if starter.listing_region == "DE":
        return "EUR"
    return "USD"


if __name__ == "__main__":
    sys.exit(main())
