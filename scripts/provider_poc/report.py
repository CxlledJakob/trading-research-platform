"""Markdown and CSV rendering for the capability matrix."""

from __future__ import annotations

import csv
import io
from collections import Counter

from scripts.provider_poc.assets import StarterAsset, removed_symbols
from scripts.provider_poc.classify import Observation, classify

_COLUMNS = (
    "symbol",
    "asset_type",
    "listing_region",
    "provider",
    "provider_symbol",
    "timeframe",
    "availability",
    "history_start",
    "history_end",
    "sample_bars",
    "adjustment",
    "timezone",
    "note",
    "index_proxy_candidate",
)


def matrix_rows(
    assets: tuple[StarterAsset, ...],
    observations: tuple[Observation, ...],
    today,
) -> list[dict[str, object]]:
    """Join observations onto the starter assets and classify each row."""
    by_symbol = {asset.symbol: asset for asset in assets}
    rows: list[dict[str, object]] = []
    for observation in observations:
        asset = by_symbol[observation.symbol]
        rows.append(
            {
                "symbol": asset.symbol,
                "asset_type": asset.asset_type,
                "listing_region": asset.listing_region,
                "provider": observation.provider,
                "provider_symbol": observation.provider_symbol,
                "timeframe": observation.timeframe,
                "availability": classify(observation, today),
                "history_start": observation.history_start or "",
                "history_end": observation.history_end or "",
                "sample_bars": observation.sample_bars,
                "adjustment": observation.adjustment,
                "timezone": observation.timezone,
                "note": observation.note,
                "index_proxy_candidate": asset.index_proxy_candidate or "",
            }
        )
    rows.sort(
        key=lambda row: (
            str(row["symbol"]),
            str(row["provider"]),
            str(row["timeframe"]),
        )
    )
    return rows


def render_csv(rows: list[dict[str, object]]) -> str:
    """Render the matrix as CSV."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def render_markdown(rows: list[dict[str, object]]) -> str:
    """Render a German summary. Index proxies stay marked as candidates."""
    counts: Counter[tuple[str, str, str]] = Counter()
    for row in rows:
        counts[
            (str(row["provider"]), str(row["timeframe"]), str(row["availability"]))
        ] += 1
    lines = [
        "# WP1 Capability Matrix",
        "",
        "Ergebnis der Provider-Smoke-Tests für die bereinigte Starterliste.",
        "Ein Index-ETF in `index_proxy_candidate` ist ein Kandidat.",
        "Das ist kein verbindliches Mapping.",
        "",
        "Entfernt, weil das Listing nicht eindeutig war: "
        + ", ".join(sorted(removed_symbols()))
        + ".",
        "",
        "## Anzahl nach Provider, Timeframe und Status",
        "",
        "| Provider | Timeframe | Status | Anzahl |",
        "| --- | --- | --- | --- |",
    ]
    for (provider, timeframe, status), count in sorted(counts.items()):
        lines.append(f"| {provider} | {timeframe} | {status} | {count} |")
    lines.extend(
        [
            "",
            "## Index-Kandidaten",
            "",
            "Diese Namen werden nicht als Asset-Mapping gespeichert.",
            "",
            "| Index | Kandidat |",
            "| --- | --- |",
        ]
    )
    seen: set[str] = set()
    for row in rows:
        symbol = str(row["symbol"])
        proxy = str(row["index_proxy_candidate"])
        if proxy and symbol not in seen:
            seen.add(symbol)
            lines.append(f"| {symbol} | {proxy} |")
    lines.append("")
    return "\n".join(lines)
