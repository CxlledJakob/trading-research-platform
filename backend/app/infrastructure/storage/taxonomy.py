"""Apply the starter taxonomy once per stored asset.

Only empty fields are filled, and a name only while it is still the symbol.
An asset without a starter row stays unseeded, so a later list entry still
reaches it. After the first pass, and after any edit in the UI, the asset is
marked and the starter list no longer touches it.
"""

from __future__ import annotations

from dataclasses import replace

from app.domain.assets.taxonomy import starter_taxonomy
from app.infrastructure.storage.assets import SqliteAssetRepository


def apply_starter_taxonomy(assets: SqliteAssetRepository) -> None:
    """Fill country, exchange, sector, industry, and a bare name."""
    starters = {row.symbol: row for row in starter_taxonomy()}
    for current in assets.taxonomy_unseeded():
        row = starters.get(current.symbol)
        if row is None:
            continue
        bare = current.name == current.symbol
        updated = replace(
            current,
            name=row.name if bare and row.name is not None else current.name,
            country=current.country or row.country,
            exchange=current.exchange or row.exchange,
            sector=current.sector or row.sector,
            industry=current.industry or row.industry,
        )
        if updated != current:
            assets.update(updated)
        assets.mark_taxonomy_seeded(current.asset_id)
