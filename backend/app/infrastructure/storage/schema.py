"""SQLite schema for asset master data, provider mappings, and update state."""

SCHEMA_VERSION = 2

SCHEMA_SQL = """
CREATE TABLE assets (
    asset_id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    asset_type TEXT NOT NULL CHECK (
        asset_type IN ('STOCK', 'INDEX', 'ETF', 'CRYPTO')
    ),
    currency TEXT NOT NULL CHECK (length(currency) = 3),
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    isin TEXT UNIQUE,
    wkn TEXT,
    country TEXT,
    exchange TEXT,
    sector TEXT,
    industry TEXT
);

CREATE TABLE symbol_mappings (
    asset_id TEXT NOT NULL REFERENCES assets(asset_id),
    provider TEXT NOT NULL,
    provider_symbol TEXT NOT NULL,
    market TEXT NOT NULL,
    timeframe TEXT NOT NULL CHECK (timeframe IN ('1day', '4h')),
    priority INTEGER NOT NULL CHECK (priority >= 1),
    PRIMARY KEY (asset_id, provider, market, timeframe)
);
"""

SERIES_UPDATES_SQL = """
CREATE TABLE IF NOT EXISTS series_updates (
    asset_id TEXT NOT NULL REFERENCES assets(asset_id),
    timeframe TEXT NOT NULL CHECK (timeframe IN ('1day', '4h')),
    adjustment TEXT NOT NULL CHECK (adjustment IN ('raw', 'split', 'other')),
    source TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    bar_count INTEGER NOT NULL CHECK (bar_count >= 0),
    status TEXT NOT NULL CHECK (status IN ('updated', 'failed', 'skipped')),
    error TEXT NOT NULL,
    PRIMARY KEY (asset_id, timeframe, adjustment)
);
"""
