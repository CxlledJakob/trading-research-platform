"""SQLite schema for asset master data, provider mappings, and update state."""

SCHEMA_VERSION = 18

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

RUNS_SQL = """
CREATE TABLE backtest_runs (
    run_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id),
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    timeframe TEXT NOT NULL CHECK (timeframe IN ('1day', '4h')),
    strategy_name TEXT NOT NULL,
    strategy_version TEXT NOT NULL,
    strategy_period INTEGER,
    protection_stop TEXT,
    protection_target TEXT,
    protection_trail TEXT,
    protection_target_quantity TEXT,
    execution_policy TEXT NOT NULL,
    source TEXT NOT NULL,
    adjustment TEXT NOT NULL CHECK (adjustment IN ('raw', 'split', 'other')),
    intrabar_resolution TEXT NOT NULL CHECK (
        intrabar_resolution IN ('4h', 'daily', 'mixed', 'none')
    ),
    sizing_method TEXT NOT NULL CHECK (
        sizing_method IN (
            'fixed_units', 'fixed_amount', 'account_percent', 'risk_percent'
        )
    ),
    sizing_compounding INTEGER NOT NULL CHECK (sizing_compounding IN (0, 1)),
    sizing_units TEXT,
    sizing_amount TEXT,
    sizing_percent TEXT,
    sizing_stop TEXT,
    sizing_methods TEXT NOT NULL,
    closed_at_end INTEGER NOT NULL CHECK (closed_at_end IN (0, 1)),
    currency TEXT NOT NULL CHECK (length(currency) = 3),
    starting TEXT NOT NULL,
    ending TEXT NOT NULL,
    net_profit TEXT NOT NULL,
    net_profit_fraction TEXT NOT NULL,
    realized TEXT NOT NULL,
    fees TEXT NOT NULL,
    trades INTEGER NOT NULL CHECK (trades >= 0),
    wins INTEGER NOT NULL CHECK (wins >= 0),
    losses INTEGER NOT NULL CHECK (losses >= 0),
    win_fraction TEXT,
    profit_factor TEXT,
    max_drawdown TEXT NOT NULL,
    max_drawdown_fraction TEXT NOT NULL,
    cost_fixed TEXT NOT NULL,
    cost_percent TEXT NOT NULL,
    cost_minimum TEXT NOT NULL,
    cost_maximum TEXT,
    cost_free_threshold TEXT NOT NULL,
    cost_spread TEXT NOT NULL,
    cost_slippage TEXT NOT NULL,
    csv_summary TEXT NOT NULL,
    csv_journal TEXT NOT NULL,
    csv_equity TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE backtest_journal (
    run_id TEXT NOT NULL REFERENCES backtest_runs(run_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    entry_time TEXT NOT NULL,
    entry_price TEXT NOT NULL,
    exit_time TEXT NOT NULL,
    exit_price TEXT NOT NULL,
    quantity TEXT NOT NULL,
    exit_role TEXT NOT NULL,
    gross_pnl TEXT NOT NULL,
    fees TEXT NOT NULL,
    net_pnl TEXT NOT NULL,
    PRIMARY KEY (run_id, position)
);

CREATE TABLE backtest_equity (
    run_id TEXT NOT NULL REFERENCES backtest_runs(run_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    timestamp TEXT NOT NULL,
    equity TEXT NOT NULL,
    drawdown TEXT NOT NULL,
    drawdown_fraction TEXT NOT NULL,
    PRIMARY KEY (run_id, position)
);

CREATE TABLE backtest_rejections (
    run_id TEXT NOT NULL REFERENCES backtest_runs(run_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    message TEXT NOT NULL,
    PRIMARY KEY (run_id, position)
);
"""

MANUAL_SQL = """
CREATE TABLE fx_rates (
    currency TEXT PRIMARY KEY CHECK (length(currency) = 3),
    eur_per_unit TEXT NOT NULL
);

CREATE TABLE manual_accounts (
    name TEXT PRIMARY KEY CHECK (name IN ('portfolio', 'paper')),
    cash TEXT NOT NULL
);

CREATE TABLE manual_lots (
    account TEXT NOT NULL REFERENCES manual_accounts(name),
    position INTEGER NOT NULL CHECK (position >= 0),
    asset_id TEXT NOT NULL REFERENCES assets(asset_id),
    quantity TEXT NOT NULL,
    price TEXT NOT NULL,
    price_currency TEXT NOT NULL,
    opened_at TEXT NOT NULL,
    PRIMARY KEY (account, position)
);

CREATE TABLE manual_trades (
    trade_id TEXT PRIMARY KEY,
    account TEXT NOT NULL REFERENCES manual_accounts(name),
    asset_id TEXT NOT NULL REFERENCES assets(asset_id),
    side TEXT NOT NULL CHECK (side IN ('buy', 'sell')),
    quantity TEXT NOT NULL,
    price TEXT NOT NULL,
    price_currency TEXT NOT NULL,
    fee TEXT NOT NULL,
    rate TEXT NOT NULL,
    cash_after TEXT NOT NULL,
    realized TEXT NOT NULL,
    traded_at TEXT NOT NULL
);

INSERT INTO fx_rates (currency, eur_per_unit) VALUES ('EUR', '1');
INSERT INTO manual_accounts (name, cash)
VALUES ('portfolio', '10000'), ('paper', '10000');
"""

RUN_SOURCE_SQL = """
ALTER TABLE backtest_runs ADD COLUMN strategy_source TEXT;
"""

LIBRARY_SQL = """
CREATE TABLE strategies (
    strategy_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('python', 'builder')),
    archived INTEGER NOT NULL CHECK (archived IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE strategy_versions (
    strategy_id TEXT NOT NULL REFERENCES strategies (strategy_id),
    version INTEGER NOT NULL CHECK (version >= 1),
    source TEXT NOT NULL,
    parameters TEXT NOT NULL,
    notes TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (strategy_id, version)
);

ALTER TABLE backtest_runs ADD COLUMN library_strategy_id TEXT;
ALTER TABLE backtest_runs ADD COLUMN library_version INTEGER;
"""

OPTIMIZER_SQL = """
CREATE TABLE optimizer_jobs (
    job_id TEXT PRIMARY KEY,
    strategy_id TEXT NOT NULL REFERENCES strategies (strategy_id),
    strategy_version INTEGER NOT NULL,
    asset_id TEXT NOT NULL REFERENCES assets (asset_id),
    data_mode TEXT NOT NULL CHECK (data_mode IN ('train', 'full')),
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    config TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('queued', 'running', 'done', 'failed')
    ),
    total INTEGER NOT NULL CHECK (total >= 1),
    done INTEGER NOT NULL CHECK (done >= 0),
    error TEXT,
    created_at TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE optimizer_candidates (
    job_id TEXT NOT NULL REFERENCES optimizer_jobs (job_id),
    candidate INTEGER NOT NULL CHECK (candidate >= 0),
    parameters TEXT NOT NULL,
    metrics TEXT,
    error TEXT,
    PRIMARY KEY (job_id, candidate)
);
"""

SPLIT_SQL = """
ALTER TABLE optimizer_candidates ADD COLUMN validation_metrics TEXT;
ALTER TABLE optimizer_candidates ADD COLUMN validation_error TEXT;
ALTER TABLE optimizer_jobs ADD COLUMN oos_candidate INTEGER;
ALTER TABLE optimizer_jobs ADD COLUMN oos_metrics TEXT;
ALTER TABLE optimizer_jobs ADD COLUMN oos_error TEXT;
"""

WALK_SQL = """
ALTER TABLE optimizer_jobs ADD COLUMN walk_status TEXT;
ALTER TABLE optimizer_jobs ADD COLUMN walk_progress INTEGER NOT NULL DEFAULT 0;
ALTER TABLE optimizer_jobs ADD COLUMN walk_result TEXT;
ALTER TABLE optimizer_jobs ADD COLUMN walk_error TEXT;
"""

MONTE_SQL = """
ALTER TABLE optimizer_jobs ADD COLUMN monte_candidate INTEGER;
ALTER TABLE optimizer_jobs ADD COLUMN monte_result TEXT;
ALTER TABLE optimizer_jobs ADD COLUMN monte_error TEXT;
"""

EDGE_SQL = """
ALTER TABLE optimizer_jobs ADD COLUMN edge_candidate INTEGER;
ALTER TABLE optimizer_jobs ADD COLUMN edge_result TEXT;
ALTER TABLE optimizer_jobs ADD COLUMN edge_error TEXT;
"""

EXPERIMENT_SQL = """
CREATE TABLE experiments (
    experiment_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL UNIQUE REFERENCES optimizer_jobs (job_id),
    name TEXT NOT NULL,
    notes TEXT NOT NULL,
    tags TEXT NOT NULL,
    created_at TEXT NOT NULL,
    record TEXT NOT NULL
);
"""

MINUTE_SQL = """
CREATE TABLE series_updates_v15 (
    asset_id TEXT NOT NULL REFERENCES assets(asset_id),
    timeframe TEXT NOT NULL CHECK (timeframe IN ('1day', '4h', '5min')),
    adjustment TEXT NOT NULL CHECK (adjustment IN ('raw', 'split', 'other')),
    source TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    bar_count INTEGER NOT NULL CHECK (bar_count >= 0),
    status TEXT NOT NULL CHECK (status IN ('updated', 'failed', 'skipped')),
    error TEXT NOT NULL,
    PRIMARY KEY (asset_id, timeframe, adjustment)
);
INSERT INTO series_updates_v15 (
    asset_id, timeframe, adjustment, source, updated_at, bar_count, status, error
)
SELECT
    asset_id, timeframe, adjustment, source, updated_at, bar_count, status, error
FROM series_updates;
DROP TABLE series_updates;
ALTER TABLE series_updates_v15 RENAME TO series_updates;
"""

UNIVERSE_SQL = """
ALTER TABLE assets ADD COLUMN research_enabled INTEGER NOT NULL DEFAULT 0
    CHECK (research_enabled IN (0, 1));
ALTER TABLE assets ADD COLUMN optimization_enabled INTEGER NOT NULL DEFAULT 0
    CHECK (optimization_enabled IN (0, 1));
ALTER TABLE assets ADD COLUMN deep_intraday_enabled INTEGER NOT NULL DEFAULT 0
    CHECK (deep_intraday_enabled IN (0, 1));
"""

TAXONOMY_SQL = """
ALTER TABLE assets ADD COLUMN taxonomy_seeded INTEGER NOT NULL DEFAULT 0
    CHECK (taxonomy_seeded IN (0, 1));
"""

MARKS_SQL = """
CREATE TABLE watch_labels (
    label_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    color TEXT NOT NULL CHECK (
        color IN ('blue', 'pink', 'yellow', 'violet', 'grey')
    ),
    position INTEGER NOT NULL CHECK (position >= 0)
);

CREATE TABLE watch_label_assets (
    label_id TEXT NOT NULL REFERENCES watch_labels(label_id) ON DELETE CASCADE,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    PRIMARY KEY (label_id, asset_id)
);

CREATE TABLE watch_collections (
    collection_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 0)
);

CREATE TABLE watch_collection_assets (
    collection_id TEXT NOT NULL
        REFERENCES watch_collections(collection_id) ON DELETE CASCADE,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    PRIMARY KEY (collection_id, asset_id)
);

CREATE UNIQUE INDEX watch_labels_name ON watch_labels(name COLLATE NOCASE);
CREATE UNIQUE INDEX watch_collections_name ON watch_collections(name COLLATE NOCASE);
"""

VIEWS_SQL = """
CREATE TABLE watch_views (
    view_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    grouping TEXT NOT NULL CHECK (
        grouping IN ('type', 'exchange', 'country', 'sector')
    ),
    range_key TEXT NOT NULL CHECK (
        range_key IN ('5d', '1m', '3m', '6m', '1y', '3y')
    ),
    position INTEGER NOT NULL CHECK (position >= 0)
);

CREATE UNIQUE INDEX watch_views_name ON watch_views(name COLLATE NOCASE);

CREATE TABLE watch_view_clauses (
    view_id TEXT NOT NULL REFERENCES watch_views(view_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    field TEXT NOT NULL,
    operator TEXT NOT NULL,
    value TEXT NOT NULL,
    negated INTEGER NOT NULL CHECK (negated IN (0, 1)),
    link TEXT NOT NULL CHECK (link IN ('and', 'or')),
    PRIMARY KEY (view_id, position)
);
"""

ALERTS_SQL = """
CREATE TABLE alert_rules (
    rule_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id),
    combiner TEXT NOT NULL CHECK (combiner IN ('and', 'or')),
    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE alert_conditions (
    rule_id TEXT NOT NULL REFERENCES alert_rules(rule_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    left_name TEXT NOT NULL,
    operator TEXT NOT NULL,
    right_value TEXT,
    right_name TEXT,
    PRIMARY KEY (rule_id, position),
    CHECK ((right_value IS NULL) <> (right_name IS NULL))
);

CREATE TABLE alert_events (
    event_id TEXT PRIMARY KEY,
    rule_id TEXT NOT NULL REFERENCES alert_rules(rule_id) ON DELETE CASCADE,
    asset_id TEXT NOT NULL,
    bar_time TEXT NOT NULL,
    UNIQUE (rule_id, bar_time)
);
"""
