# Trading Research Platform – Master-Projektplan & Cursor Work Packages V2

Granularer Work-Package-Plan für Cursor

Version 3.0 · 19.10.2026

> Textabschrift von `03_Master_Projektplan_Cursor_Workpackages_V2_0.docx`. Maßgeblich ist die Word-Datei.

## 1. Regeln

- Cursor implementiert nie die komplette Plattform auf einmal.
- Nur aktuelles WP.
- Tests gemeinsam mit Code.
- Keine V3/V4-Funktionen vorziehen.
- Keine stillen Semantikänderungen.
- Keine unnötigen Groß-Refactorings.
- Nach jedem WP: Änderungen, Tests, bekannte Probleme, nächster Schritt.

## 2. Work Packages

| WP | Name | Scope |
|---|---|---|
| 00 | V2 Baseline & V1 Freeze | V1 Zustand, Tests, Known Issues, Branch/Baseline |
| 01 | Backtrader Review/PoC | Konzeptvergleich und 5 definierte Vergleichsfälle |
| 02 | Research Domain | Experiment, StrategyVersion, ParameterSpace, Objective, Constraint, Benchmark |
| 03 | Execution Refactor | Order/Fill/Position/Trade Lifecycle |
| 04 | Sizing & Cost Model | Sizer, Commission, Spread, Slippage |
| 05 | Analytics Layer | Kernmetriken, Advanced Metrics, Benchmark Analyzer |
| 06 | Strategy IR/Condition Engine | AST/IR, Conditions, Logic, Actions, Validation |
| 07 | Strategy Builder UI | Power-Automate-ähnlicher Flow, IF/ELSE |
| 08 | Strategy Library/Versioning | Library, Versions, Clone/New Version |
| 09 | Grid Optimizer | bounded parameter spaces, candidate execution, Top 5 |
| 10 | Intelligent Optimizer | TPE/Bayesian-like Search, Worker |
| 11 | Objective & Constraints | weighted score, hard constraints, recommendation |
| 12 | Train/Validation/Test | 60/20/20, holdout locking |
| 13 | Optimization Visuals | tables, heatmaps, 3+ dimension views |
| 14 | Walk-Forward | separate robustness test |
| 15 | Monte Carlo | trade bootstrap, distributions |
| 16 | Edge/Null Test | randomization/permutation baseline |
| 17 | Experiment Management | persist/compare/promote candidates |
| 18 | V2 Asset Universe | 30–50 curated assets, metadata flags |
| 19 | Deep Research Data | Nasdaq, BTC, S&P500 |
| 20 | Data Health | coverage, OHLC, gaps, UTC, adjustments, mapping |
| 21 | Provider Capability | matrix, explicit unavailable, no silent switching |
| 22 | Watchlist 2.0 | taxonomy, labels, grouping, filters, sparklines |
| 23 | Calculated Columns | expressions, input/output types |
| 24 | Scanner | shared Condition Engine, dynamic candidate list |
| 25 | Chart 2.0 | scales, fullscreen, layout save, PNG/export |
| 26 | Backtest UI 2.0 | metrics, benchmark, run comparison |
| 27 | Historical Replay | blind replay clock, manual orders, sessions |
| 28 | Alerts 2.0 | price/indicator/technical/strategy, history |
| 29 | Research Cockpit | actionable dashboard |
| 30 | Workspaces/Navigation | reduce navigation bloat, no free UI builder |
| 31 | Long Research Jobs | progress, persistence, cancellation |
| 32 | Integration/Regression | cross-module and V1 tests |
| 33 | Hardening/Performance | cache, Parquet, workers, errors |
| 34 | Documentation/Release | README, architecture, smoke tests, freeze |

## 3. Main Dependencies

- 00 → 01–05.
- 02/03/04/05 → Builder, Optimizer, Replay, Backtest UI.
- 06 → 07, 22, 23, 24, 28.
- 09 → 10, 11, 12, 13.
- 12 → 14, 15, 16.
- 18–21 → research eligibility.
- 17 integrates 09–16.
- 27 depends on 03/04/05 + 25.
- 29 depends on 22/24/17/28/20.
- 32–34 last.

## 4. Acceptance Gates

| Gate | Required |
|---|---|
| Engine | V1 cases unchanged; lifecycle tested |
| Builder | valid deterministic IR |
| Optimizer | bounded, reproducible, train-only |
| OOS | test inaccessible until final |
| Robustness | walk-forward + Monte Carlo + edge baseline |
| Data | health/capability visible |
| Replay | future blocked architecturally |
| UI | watchlist/scanner/chart/backtest/dashboard usable |
| Research | experiments persisted/comparable |
| Release | critical tests green |

## 5. V3/V4 Backlog

| V3 | V4+ |
|---|---|
| Multi-Asset Strategy Backtesting | AI/ML |
| Automated Strategy Paper Trading | AI Strategy Generation |
| Multi-Currency Portfolio | Cloud/Multi-User |
| larger optimizer/research | Advanced Research |
| expanded portfolio analytics | advanced Monte Carlo/statistics |
