# Trading Research Platform — Cursor Master Context
Version 2.0 — 12.10.2026

## Product
Lokale professionelle Trading-Research-Plattform. Prioritäten: Swing Trading, Strategieentwicklung, Backtesting. Zusätzlich Aktienanalyse, längerfristiges Trading/Investing, Watchlist, Chart, Portfolio, manuelles Paper Trading, Alerts.

## V1
Windows, Single User, lokal, free-first. Daily + 4H. 92 Assets. Python-Strategien. 1 Asset/Backtest. 10.000 € Default. Compounding aktiv. Buy/Sell, SL, TP, Trailing, Partial Exit, Re-Entry, Pyramiding. Kein Short. Keine Limit-/Stop-Entries. Konfigurierbare Fees/Spread/Slippage. SMA50/100/200, RSI, MACD. Performance/Equity/Drawdown/Journal/CSV. Chart, Watchlist, manuelles Multi-Asset-Portfolio, manuelles Paper Trading, Alerts.

## V2
1H, Low-Code-Builder, Scanner, Custom Watchlist, Multi-Asset-Backtest, automatisiertes Multi-Asset-Strategy-Paper-Trading, besseres Gap-/Execution-Modell, Optimierung, Walk-Forward, Monte Carlo, weitere Provider.

## V3
Cloud, Multi-User, KI-Strategiegenerierung, persönliches historisches Echtgeld-Portfolio.

## Nie
Broker API, echtes Live Trading, Live-Data-Infrastruktur.

## Architecture
Frontend React + TypeScript + Vite.
Backend Python + FastAPI.
REST/JSON.
SQLite für State/Metadaten.
Parquet für OHLCV.
TradingView Lightweight Charts.
Eigene modulare Backtest Engine.

Pipeline:
Market Data → Indicators/Features → Conditions/Rules → Signals → Strategy → Order Intent → Execution → Portfolio → Results

UI enthält keine Businesslogik.

## Asset/Data
Immutable asset_id.
Provider Mapping: asset_id, provider, provider_symbol, exchange/market, timeframe, priority.
UTC intern. Adjustment Status speichern. Basic Validation V1.

## Backtest Semantics
- chronologisch
- kein Look-ahead
- Signal != Fill
- Daily close signal → next available Daily open
- SL/TP innerhalb Bar
- 4H für Intrabar-Auflösung
- Gap V1: Fill zum Stop-Preis
- SL+TP gleicher 4H-Bar unklar: konservativ schlechteres Ereignis zuerst
- offene Position am letzten Tag: Endstichtag schließen + markieren

## Tests
Unit, Domain, Execution, Integration, Data Validation, Provider Contract, Regression, kritische UI/E2E. Synthetische OHLC-Daten verwenden.

## Work Packages
WP0 Development Baseline
WP1 Data Provider POC
WP2 Core Domain
WP3 Storage
WP4 Provider Adapter
WP5 Data Update Manager
WP6 Analysis Engine
WP7 Execution & Costs
WP8 Portfolio Engine
WP9 Backtest Engine
WP10 Strategy API
WP11 Results
WP12 FastAPI
WP13 React Shell
WP14 Chart
WP15 Watchlist
WP16 Backtest UI
WP17 Portfolio/Paper Trading
WP18 Alerts
WP19 Hardening
WP20 V1 Release

## Cursor Rules
1. Nur aktuelles WP implementieren.
2. V2/V3 nicht vorziehen.
3. Tests mit Code.
4. Keine Businesslogik im Frontend.
5. Keine Providerdetails in Domain/Backtest.
6. Keine Semantik stillschweigend ändern.
7. Tests nicht löschen/abschwächen.
8. Keine unnötigen Groß-Refactorings.
9. Nach jedem WP Änderungen, Tests, offene Punkte melden.

## Grundsatz
Eine fehlende Datenquelle ist akzeptabel. Eine unklare oder falsche Backtest-Semantik ist nicht akzeptabel.
