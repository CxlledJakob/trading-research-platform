"""Apply the curated universe to assets that are already stored.

A second open is safe. A name that no longer equals the symbol is left
alone. Assets outside the list are not rewritten.
"""

from __future__ import annotations

from dataclasses import replace

from app.domain.assets.universe import research_universe
from app.infrastructure.storage.assets import SqliteAssetRepository


def apply_research_universe(assets: SqliteAssetRepository) -> None:
    """Set flags and, where the name is still the symbol, the full name."""
    for member in research_universe():
        current = assets.get_by_symbol(member.symbol)
        if current is None:
            continue
        name = member.name if current.name == current.symbol else current.name
        country = current.country if current.country is not None else member.country
        updated = replace(
            current,
            name=name,
            country=country,
            research_enabled=True,
            optimization_enabled=True,
            deep_intraday_enabled=member.deep_intraday,
        )
        if updated != current:
            assets.update(updated)
