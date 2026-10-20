# Trading Research Platform – Master-Projektplan & Cursor Work Packages

Version 2.0 · 12.10.2026

## 1. Vorgehensmodell

Work-Package-basierte Umsetzung. Cursor implementiert niemals die gesamte Plattform auf einmal. Funktionalität und Tests entstehen gemeinsam.

## 2. Work Packages

| WP | Name | Inhalt |
| --- | --- | --- |
| WP0 | Development Baseline | Git, Python, pyproject, Environment, Ruff, pytest, Grundstruktur |
| WP1 | Data Provider POC | Capability-/Symbol-/Timeframe-Matrix + echte Smoke Tests |
| WP2 | Core Domain | Asset, Time, Timeframe, Bar, Money, Quantity, IDs |
| WP3 | Storage | SQLite + Repositories + Parquet |
| WP4 | Provider Adapter | Interface, Adapter, Normalisierung, Validation |
| WP5 | Data Update Manager | Initial + inkrementelle Updates |
| WP6 | Analysis Engine | SMA50/100/200, RSI, MACD, Trend, Conditions |
| WP7 | Execution & Costs | Orders, Fills, Fees, Spread, Slippage |
| WP8 | Portfolio Engine | Cash, Positionen, P&L, Sizing |
| WP9 | Backtest Engine | chronologische Simulation |
| WP10 | Strategy API | Python Interface, Context, Beispiele |
| WP11 | Results | Metrics, Equity, Drawdown, Journal, CSV |
| WP12 | FastAPI | Use Cases, REST DTOs |
| WP13 | React Shell | Layout, Navigation, API Client |
| WP14 | Chart | Candles, Indikatoren, Trades |
| WP15 | Watchlist | V1 Assets + Kennzahlen |
| WP16 | Backtest UI | One-Page + Result View |
| WP17 | Portfolio/Paper Trading | manuelle Multi-Asset-Trades |
| WP18 | Alerts | Preis-/Indikatorbedingungen + AND/OR |
| WP19 | Hardening | Integration, Fehlerfälle, Logs, Performance |
| WP20 | V1 Release | Setup, Dokumentation, Smoke Tests, Freeze |

## 3. Phasen

| Phase | WPs |
| --- | --- |
| 0 – Baseline | WP0–1 |
| 1 – Data Foundation | WP2–5 |
| 2 – Trading Core | WP6–11 |
| 3 – API | WP12 |
| 4 – UI | WP13–16 |
| 5 – Features | WP17–18 |
| 6 – Release | WP19–20 |

## 4. Standard Cursor Handoff

Ziel

Voraussetzungen/Inputs

Inhalt

Nicht-Ziele

Abhängigkeiten

Technische Randbedingungen

Akzeptanzkriterien/DoD

Tests

Abschlussbericht

## 5. Cursor-Regeln

Nur aktuelles WP implementieren.

Keine V2/V3-Funktionen vorziehen.

Tests gemeinsam mit Code.

Keine Businesslogik im Frontend.

Keine Providerdetails in Domain/Backtest.

Keine Semantik stillschweigend ändern.

Tests nicht löschen/abschwächen.

Keine unnötigen Groß-Refactorings.

Nach jedem WP Änderungen, Tests, offene Punkte melden.

## 6. WP0 Detail

Git-Repo

Python-Version festlegen/dokumentieren

pyproject.toml

reproduzierbare Environment

Ruff

pytest

backend/frontend/data/docs/scripts

Secret-Konfiguration

Logging-Basis

Start/Test/Quality Commands

Smoke-Test

## 7. WP1 Detail

92 Assets prüfen.

Daily + 4H.

US, Deutschland, Europa, Japan, Hongkong, Crypto exemplarisch.

Historie, Adjustment, Timezone, Symbol, Limits, Free Tier.

AVAILABLE/PARTIAL/UNAVAILABLE je Asset/Timeframe.

Index-Ersatz durch ETF explizit markieren.

Keine Vollabdeckung behaupten, bevor real getestet.

## 8. Release-Freeze

V1 wird erst freigegeben, wenn Kernfunktionen, Tests, lokale Reproduzierbarkeit und Datenabdeckung nachweisbar sind.
