# Trading Research Platform – Cursor Master Context V2
Version 3.0 · 19.10.2026

## Mission
Lokale Windows-first Trading Research Platform. V1 bleibt Basis. V2 professionalisiert Research, Strategieentwicklung, Backtesting, Optimierung, OOS, Robustheit, Replay, Watchlist/Scanner, Data Health und UI.

**Workflow:** Data → Strategy → Backtest → Optimization → Validation → OOS → Robustness → Experiment.

## V1 Baseline
- React + TypeScript + Vite
- Python + FastAPI
- REST/JSON
- SQLite + Parquet
- Lightweight Charts
- pytest/Ruff/Git
- eigene modulare Backtest Engine
- UTC intern
- Provider Mapping getrennt
- Daily + 4H
- long-only
- next-open entry
- SL/TP/trailing/partial exit/re-entry/pyramiding
- configurable fees/spread/slippage
- fixed €, % account, risk %, fixed units
- no taxes
- no live trading/broker API

Known issues: BAYN/CBK OHLC validation; 13 missing 4H mappings; ADA/BNB/XRP provider rejection; global request lock; button-triggered alert endpoint; broad ticker-centric watchlist.

## V2 Rules
- Correctness > feature count
- deterministic
- no look-ahead
- future-blind Replay
- no business logic in frontend
- reusable domain rules
- provider-independent engine
- V1 regression protected
- local/free-first
- no AI/ML, cloud, mobile, live trading, broker API in V2

## Strategy Builder
GUI: Power-Automate-like flow.
Internal: nested logic tree / AST / Strategy IR.

Conditions: Price, Volume, Indicator, Cross, Boolean.
Operators: >, <, >=, <=, ==, !=, Cross Above/Below.
Logic: AND, OR, NOT.
Control: IF/ELSE. Loops only if safe/deterministic and clearly useful.
Actions: BUY, SELL, CLOSE, SL, TP.
No hard technical complexity limit.
Python strategies remain supported.
Builder is not Pine Script.

## Engine
Target lifecycle:

`Market Data → Clock → Strategy → Signal → Order Intent → Order → Execution → Fill → Position → Trade → Analytics`

Strategy must not directly mutate portfolio state.
Sizing and execution are separate.
Backtest, Replay and later Paper Trading share the core.

## Backtrader Review
Use Backtrader as conceptual benchmark, not as platform foundation.
Study:
- order lifecycle
- broker state
- sizers
- commission
- slippage
- bracket/linked orders
- analyzers/observers
- multi-timeframe/resampling
- benchmark
- optimizer execution/parallelization

Do not blindly adopt Cerebro, Strategy API, UI/plotting or broker integrations.

PoC cases:
1. Buy/Sell
2. SL/TP
3. trailing
4. 4H intrabar
5. commission/slippage

Our own semantics remain authoritative.

## Optimizer
V2 algorithms:
- Grid Search
- TPE/Bayesian-like

Mathematical model:

`maximize Objective(parameters) subject to Constraints`

Objective can combine return/risk/quality metrics with transparent weights.
Constraints can include max drawdown, minimum/maximum trade count, minimum return, etc.

Output:
- Top 5
- Recommended Candidate
- parameter set
- metrics
- objective score
- constraint status

Visualization:
- 1 parameter: ranking
- 2 parameters: heatmap
- 3+: tables/ranking/projections

## OOS
Standard split:
- 60% Train
- 20% Validation
- 20% Test

Optimizer only sees Train.
Validation selects.
Test remains untouched until final OOS.
Percentages are not configurable in V2.

## Robustness
Walk-Forward = separate post-optimization test.

Monte Carlo = trade-sequence Bootstrap/Reshuffling, target ~5,000 simulations where feasible.
Outputs:
- equity distribution
- max drawdown distribution
- loss probability
- percentiles
- worst/best quantiles

Add a transparent edge/null-hypothesis test. Do not call every randomization a significance test.

## Watchlist
Separate:
- Asset Taxonomy: Asset Type, Exchange, Country, Sector, Industry
- User Labels: AI, US, Welle 2, Aufwärtstrend, Oversold, etc.
- Watchlists: user collections
- Scanner: dynamic query

Default grouping Asset Type. Alternative groupings possible.
Filters support AND/OR/NOT.
Sparklines have selectable timeframe.
Calculated Columns support title, inputs, expression and output types: number, %, boolean, category/status, signal/text.
UI may use structured table compartments or cards/tiles depending on information density.

## Scanner
Separate from Watchlist.
- choose universe
- apply conditions/strategy rules
- auto-evaluate after data update
- show only matches
- show useful metrics/labels/sparkline
- no trade actions

## Chart
Keep V1 chart.
V2:
- crosshair
- fullscreen
- autoscale
- log/percentage scale
- asset name + symbol
- indicators/trades/SL/TP
- saved layouts
- PNG screenshot
- data/config export

No drawing tools/news/earnings/corporate actions/multi-chart sync.

## Backtest UI
Default 5–8 key metrics.
Advanced metrics:
Return, Net Profit, Max DD, CAGR, Sharpe, Sortino, Calmar, Profit Factor, Win Rate, Expectancy, Avg Win/Loss, Trade Count, Exposure, Holding Time.
Benchmark:
- Buy & Hold
- optional index
Support:
- equity
- trade chart
- journal
- CSV
- multi-run comparison
- optimizer candidate comparison

## Historical Replay
- historical start
- play/pause/step/speed
- Buy/Sell/Close/SL/TP on chart
- future data architecturally inaccessible
- fixed timeframe per session
- save sessions
- automated strategy paper trading deferred to V3/V4

## Alerts
Price, Indicator, Technical Condition, Strategy Signal.
Persist:
- active/inactive
- last trigger
- history
- optional cooldown
No actions in V2.

## Research Cockpit
Actionable dashboard:
- scanner highlights
- recent runs
- optimizer highlights
- strategy versions
- alerts
- Data Health
- comparisons

## Experiments
Persist:
- experiment id
- strategy/version
- asset/universe
- provider/data context
- timeframe
- train/validation/test
- parameters
- optimizer config
- objective/constraints
- costs/slippage/sizing
- results
- benchmark
- OOS/robustness
- notes/tags

Experiments do not need technical immutability in V2, but old results should not be semantically overwritten.

## Data
V2 universe: ~30–50 assets.
Daily: ~10 years target.
4H: ~3–5 years target.
1H: targeted.
Minute: only Deep Assets:
1. Nasdaq
2. Bitcoin
3. S&P 500

Data Health:
- coverage
- freshness
- bar count
- OHLC
- chronology
- duplicates
- gaps
- timeframe
- UTC
- adjustment
- provider mapping
- incremental update

States:
OK / WARNING / ERROR / NOT_AVAILABLE

Provider policy:
- free path for selected crypto
- free path for indices/ETFs
- free path for US stocks
- capability matrix
- no silent provider switch during research run
- unavailable means NOT_AVAILABLE

## Persistence
Keep SQLite + Parquet.
Prefer additive schema.
Potential V2 tables:
strategy_versions, experiments, research_runs, optimizer_jobs, optimizer_candidates, alerts/history, replay_sessions, labels, watchlists, calculated_columns, data_health, capabilities, benchmarks.

## Long Jobs
Optimizer/Research use job IDs and persisted results.
Do not block UI on one HTTP request.
Progress/status/error required.
Cancellation only when safe.

## Testing
Required:
- V1 regression
- Order/Fills
- Costs/Sizing
- Strategy IR/Builder
- optimizer bounds
- holdout protection
- deterministic output
- no look-ahead
- replay future isolation
- Data Health
- API/UI/E2E critical paths

## Cursor Rules
1. Only current WP.
2. Read existing architecture first.
3. Never silently change semantics.
4. Tests with implementation.
5. Never delete/weaken tests.
6. No V3/V4 features.
7. No unnecessary rewrite.
8. No business logic in React.
9. No provider details in domain.
10. Preserve V1 compatibility.
11. Report changed files/tests/issues/next WP.
12. Escalate conflicts instead of inventing silent compromises.

## Work Packages
00 Baseline/V1 Freeze
01 Backtrader Review/PoC
02 Research Domain
03 Execution Refactor
04 Sizing/Costs
05 Analytics
06 Strategy IR
07 Builder
08 Strategy Library/Versioning
09 Grid Optimizer
10 Intelligent Optimizer
11 Objective/Constraints
12 Train/Validation/Test
13 Optimization Visuals
14 Walk-Forward
15 Monte Carlo
16 Edge/Null Test
17 Experiments
18 Asset Universe
19 Deep Research Data
20 Data Health
21 Provider Capability
22 Watchlist
23 Calculated Columns
24 Scanner
25 Chart
26 Backtest UI
27 Replay
28 Alerts
29 Research Cockpit
30 Workspaces
31 Long Research Jobs
32 Integration/Regression
33 Hardening
34 Documentation/Release

## V3
Multi-Asset Strategy Backtesting; automated strategy-driven paper trading; Multi-Currency Portfolio; larger optimizer/research.

## V4+
AI/ML; AI Strategy Generation; Cloud/Multi-User; advanced statistics and Monte Carlo.

## V2 Definition of Done
V1 stable; Builder valid; Optimizer bounded/reproducible; holdout protected; Top 5 + Recommended; OOS/Walk-Forward/Monte Carlo/edge test; experiments; Watchlist/Scanner; polished Chart/Backtest; future-blind Replay; Alerts; Data Health; Research Cockpit; critical tests green.
