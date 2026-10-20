# Trading Research Platform – Technisches Gesamtkonzept & Zielarchitektur

Version 2.0 · 12.10.2026

## 1. Technologie

| Bereich | Festlegung |
| --- | --- |
| Frontend | React + TypeScript + Vite |
| Backend | Python + FastAPI |
| API | REST/JSON |
| State/Metadaten | SQLite |
| OHLCV | Parquet |
| Chart | TradingView Lightweight Charts |
| Backtest | eigene modulare Engine |
| Tests | pytest |
| Lint/Format | Ruff |
| Versionierung | Git |
| Config | pyproject.toml + Environment/Secrets |

## 2. Schichten

| Layer | Verantwortung |
| --- | --- |
| Frontend | UI, Navigation, UI-State, API |
| API | REST/DTO-Grenzen |
| Application | Use Cases/Orchestrierung |
| Domain | fachliche Objekte/Regeln |
| Analysis | Indikatoren/Features/Conditions/Signals |
| Strategy | Strategieentscheidungen über Context |
| Backtesting | Simulation/Orders/Execution/Portfolio/Performance |
| Data | Provider/Normalisierung/Validation/Updates |
| Persistence | SQLite/Parquet |

## 3. Projektstruktur

```text
trading-research-platform/
├─ backend/app/{api,application,domain,infrastructure}
│  ├─ domain/{assets,market_data,analysis,strategy,orders,execution,portfolio,backtesting,performance,watchlist,alerts}
│  └─ infrastructure/{providers,storage,logging}
├─ backend/tests/{unit,integration,regression}
├─ frontend/src/{app,components,features,services,types}
├─ data/{market,exports}
├─ docs/
└─ scripts/
```

## 4. Domain-Objekte

| Bereich | Objekte |
| --- | --- |
| Assets | Asset, SymbolMapping, Exchange, Calendar |
| Market Data | Bar, TimeSeries, DataRequest |
| Analysis | IndicatorSeries, Feature, Condition, Signal |
| Strategy | Strategy, StrategyContext, Decision |
| Orders | OrderIntent, Order, Fill |
| Execution | ExecutionPolicy, FillModel, CostModel |
| Portfolio | Account, Position, CashLedger |
| Backtesting | BacktestConfig, BacktestRun, BacktestResult |
| Performance | TradeMetrics, EquityCurve, Drawdown |
| Watchlist | Watchlist, WatchlistItem |
| Alerts | AlertRule, AlertEvent |

## 5. Datenarchitektur

Immutable asset_id; Provider Mapping getrennt: asset_id, provider, provider_symbol, exchange/market, timeframe, priority.

UTC intern; Adjustment-Status speichern.

OHLCV in Parquet; Metadaten/State/Trades/Portfolio in SQLite; Exports CSV.

Basic DQ V1: Timestamps, Duplikate, OHLC, offensichtliche Sprünge.

## 6. Provider-Architektur

Backtester → MarketDataService → Provider Resolver → Provider Adapter → normalisierte OHLCV

| Provider | Erkenntnis |
| --- | --- |
| Alpaca | starker US-/Crypto-Kandidat; historische Stock Bars mit Stundenintervallen |
| Twelve Data | globale Abdeckung; 1H/4H/1D; Free Basic 8 Credits/min, 800/day, 3 Märkte |
| yfinance | starker Daily-Fallback; Intraday historisch begrenzt |
| Alpha Vantage | 25 Requests/day Free Standard; kein alleiniger Provider |
| CoinGecko | Crypto-Abdeckung; nicht alleinige 5-Jahres-Kernquelle |
| FMP | möglicher weiterer Adapter; Free-Abdeckung prüfen |

Noch kein credential-basierter Test aller 92 Assets. Provider-Abstraktion ist entschieden; konkrete Symbolmatrix muss empirisch verifiziert werden.

## 7. Update Manager

Bestand prüfen → Provider/letzten Punkt bestimmen → nur fehlende Bereiche laden → normalisieren/validieren → atomar speichern → Quelle/Adjustment/Updatezeit speichern → Fehler isolieren.

## 8. Reproduzierbarkeit

Backtest Run-ID.

Speichern: Asset, Zeitraum, Timeframe, Strategieversion, Kostenprofil, Sizing, Execution Policy, Provider/Adjustment.

Keine stillen Providerwechsel.

## 9. Testing

Unit: SMA/RSI/MACD/Sizing/Fees.

Domain: Position/Cash/Order Lifecycle.

Execution: Next-open, SL/TP, Fees, Spread.

Integration: deterministische Strategien.

Data: OHLC/Duplikate/Reihenfolge.

Provider Contract, Regression, kritische UI/E2E.

Synthetische OHLC-Daten für exakte Simulationstests.

## 10. Zukunftsfähigkeit

Provider Interface → neue Datenquelle.

Repository Interface → SQLite heute, PostgreSQL später.

Strategy Interface → Python heute, Low-Code später.

Execution Policy → realistischeres Gap-Modell später.

Asset-/Portfolio-Abstraktion → Multi-Asset später.

REST → andere Clients später.
