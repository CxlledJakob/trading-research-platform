# Trading Research Platform – Technisches Gesamtkonzept & Zielarchitektur V2

Modulare Architektur, Execution, Research, Daten und UI

Version 3.0 · 19.10.2026

> Textabschrift von `02_Technisches_Gesamtkonzept_Zielarchitektur_V2_0.docx`. Maßgeblich ist die Word-Datei.

## 1. Stack

| Bereich | Festlegung |
|---|---|
| Frontend | React + TypeScript + Vite |
| Backend | Python + FastAPI |
| API | REST/JSON |
| State | SQLite |
| OHLCV | Parquet |
| Chart | TradingView Lightweight Charts |
| Backtest | eigene modulare Engine |
| Quality | pytest, Ruff, Git |
| Betrieb | lokal, Windows-first |

## 2. Schichten

| Layer | Verantwortung |
|---|---|
| Frontend | UI, Navigation, Workspaces, API state |
| API | REST DTOs |
| Application | Use Cases/Orchestrierung |
| Domain | Assets, Orders, Positions, Trades, Strategy IR, Experiments |
| Analysis | Indicators, Conditions, Signals, Calculated Columns |
| Strategy | Python + Builder/Compiler |
| Backtesting | Clock, Orders, Execution, Costs, Portfolio, Performance |
| Research | Optimizer, OOS, Walk-Forward, Monte Carlo, Benchmark |
| Data | Provider, Mapping, Capability, Validation, Updates, DQ |
| Persistence | SQLite/Parquet |

## 3. Execution Model

Backtest, Historical Replay und späteres Paper Trading teilen denselben Execution-Kern.
- Market data event → Simulation Clock.
- Strategy/Builder bewertet aktuellen Zustand.
- Signal → Order Intent.
- Order Factory/Validator erzeugt Order.
- Execution bestimmt Fill gemäß definierter Semantik.
- Fill aktualisiert Position/Cash.
- Trade Lifecycle aktualisiert offene/geschlossene Trades.
- Analytics sammelt Equity, Drawdown, Costs und Trade Statistics.

## 4. Domain Objects

| Objekt | Kernfelder |
|---|---|
| Order | id, asset, side, type, quantity, created_at, status, linked group |
| Fill | id, order_id, timestamp, price, quantity, commission, spread, slippage |
| Position | asset, quantity, avg price, realized/unrealized P&L |
| Trade | entry/exit refs, duration, P&L, MFE/MAE sofern verfügbar |
| Order Group | Bracket/OCO/linked relationship |

## 5. V1-Semantik schützen

- Chronologische Simulation.
- Daily close signal → next Daily open.
- 4H für Daily Intrabar SL/TP.
- V1 Gap-Regel beibehalten.
- Konservative Regel bei unaufgelöster SL/TP-Reihenfolge.
- Finale Positionen am letzten zulässigen Zeitpunkt schließen/markieren.
- Compounding konfigurierbar.
- Kein Look-ahead.

## 6. Strategy IR

| Node | Beispiele |
|---|---|
| Condition | Price, Volume, Indicator, Cross |
| Comparison | >, <, >=, <=, ==, != |
| Logic | AND, OR, NOT |
| Control | IF, ELSE |
| Action | BUY, SELL, CLOSE, SET_SL, SET_TP |
| Parameter | type, default, min, max, step, optimizer_enabled |

Keine freien while-Loops in der IR. Schleifen nur als klar definierte, deterministische Spezialform, falls später fachlich erforderlich.

## 7. Optimizer

| Komponente | Aufgabe |
|---|---|
| Parameter Space | bounded finite values |
| Objective | mathematische Zielgröße |
| Constraints | harte Grenzen |
| Algorithm | Grid + TPE/Bayesian-like |
| Executor | einzelnen Kandidaten deterministisch ausführen |
| Ranking | Top 5 + Recommended |
| Validation | Kandidatenauswahl |
| OOS | finaler Holdout |
| Robustness | Walk-Forward + Monte Carlo + Edge baseline |

Der Objective Score muss transparent und zusammen mit Gewichtungen/Constraints gespeichert werden.

## 8. OOS und Robustness

Standard 60/20/20. Test wird technisch erst nach Optimizer/Kandidatenauswahl freigegeben. Walk-Forward ist separater Robustness-Test. Monte Carlo nutzt Trade-Sequence Bootstrap/Reshuffling. Edge-Test baut eine explizite Nullverteilung auf.

## 9. Data Architecture

- Immutable Asset Master IDs.
- Provider Mapping getrennt.
- Capability Matrix pro Asset/Provider/Timeframe.
- UTC intern.
- Adjustment Status.
- Parquet für OHLCV; SQLite für State/Research.
- Data Health vor Research.
- Kein stiller Providerwechsel.
- Experiment speichert Daten-/Providerkontext.

## 10. Replay Architecture

Replay erhält einen historischen Data Feed und Replay Clock. Der Clock definiert die maximal sichtbare Zeit. Keine Komponente darf Daten nach current_replay_time anfordern. Timeframe ist pro Session fix.

## 11. Watchlist/Scanner

- Shared Condition Engine.
- Taxonomy = Systemmetadaten.
- Labels = Tags.
- Watchlists = Collections.
- Scanner = Query über Universe.
- Calculated Columns = Input/Expression/Output Type.

## 12. Alerts

Bar-basierte Alert Engine für Price, Indicator, Technical Condition und Strategy Signal. Persistiert Status und History. Keine Actions in V2.

## 13. Backtrader Review

Backtrader wird konzeptionell als Benchmark für Event-Driven Execution untersucht: Order Lifecycle, Broker State, Sizers, Commission, Slippage, Bracket/Linked Orders, Analyzer/Observer, Multi-Timeframe/Resampling, Benchmarking und Optimizer-Ausführung/Parallelisierung.
PoC: V1 Engine vs Backtrader mit Buy/Sell, SL/TP, Trailing, 4H Intrabar und Commission/Slippage. Unsere fachliche Semantik bleibt führend. Backtrader-Code/Cerebro/API werden nicht zum Kern.

## 14. Long Jobs

- Optimization/Research als Job mit job_id, status, progress, persisted result.
- UI darf nicht an einem langen HTTP Request hängen.
- Cancellation nur sicher und kontrolliert.
- Globaler Request-Lock wird nicht unnötig vorab entfernt; erst Job-Anforderungen entscheiden.

## 15. Testing

- V1 Regression.
- Order/Fills/Costs/Sizing.
- Builder → IR.
- Optimizer Bounds.
- Holdout Protection.
- Determinism.
- No-look-ahead.
- Replay Future Isolation.
- Data Health.
- API/UI/E2E Smoke.
