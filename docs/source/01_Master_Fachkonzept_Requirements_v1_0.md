# Trading Research Platform – Master-Fachkonzept & Requirements

Version 2.0 · 12.10.2026

## 1. Produktvision

Lokale professionelle Trading-Research-Plattform, nicht nur Backtester. Kern: Swing Trading, Strategieentwicklung und Backtesting; zusätzlich Aktienanalyse, längerfristiges Trading/Investing, Watchlists, Charts, Portfolio, manuelles Paper Trading und Alerts.

V1: Windows, Single User, lokal, free-first.

Kein Broker API, kein Live Trading, keine Live-Data-Infrastruktur.

Cloud/Multi-User/KI sind V3-Zukunftsscope.

## 2. V1-Funktionsumfang

| Bereich | Festlegung |
| --- | --- |
| Daten | Daily + 4H; 1H V2; mindestens 5 Jahre, 10 wenn sinnvoll |
| Backtest | 1 Asset pro Run; 10.000 € Default; Compounding aktiv/configurable |
| Strategien | Python; Buy/Sell, SL, TP, Trailing, Partial Exit, Re-Entry, Pyramiding |
| Nicht V1 | Short, Limit-Entries, Stop-Entries |
| Sizing | Fixed Units, Fixed Amount, Account-%, Risk-% |
| Kosten | Fix, %, Minimum, Free Threshold, Spread, Slippage; Steuern V2+ |
| Analyse | SMA50/100/200, RSI, MACD |
| Ergebnisse | Performance, Equity, Drawdown, Trade Journal, CSV |
| UI | Dashboard, Watchlist, Chart, Backtesting, Portfolio, Paper Trading, Alerts, Settings |
| Paper Trading | manuell, Multi-Asset |
| Portfolio | manuell, Multi-Asset |

## 3. Fachliche Pipeline

Market Data → Indicators/Features → Conditions/Rules → Signals → Strategy → Order Intent → Execution → Portfolio/Account → Results. Signal, Order und Fill bleiben getrennt.

## 4. Backtest-Semantik

Chronologisch, kein Look-ahead.

Daily-Close-Signal → nächstes Daily Open.

SL/TP innerhalb Bar; 4H löst Daily intrabar genauer auf.

Gap V1 vereinfacht: Fill zum Stop-Preis.

SL+TP im selben 4H-Bar und unklar: konservativ schlechteres Ereignis zuerst.

Offene Position am letzten Tag: standardmäßig Endstichtag schließen und markieren.

## 5. UI-Anforderungen

| Seite | Inhalt |
| --- | --- |
| Dashboard | Übersicht, relevante Assets, letzte Backtests, Alerts |
| Watchlist | Ticker, Preis, Tagesperformance, SMA50/100/200, ober/unter SMA200, Trend, RSI |
| Chart | Candles, frei wählbarer Zeitraum, Zoom/Pan, SMA50/100/200, RSI, MACD, Trades, Entry/Exit, SL/TP |
| Backtesting | One-Page-Konfiguration + Results, Metrics, Chart, Journal, CSV |
| Portfolio | manuelles Multi-Asset-Portfolio |
| Paper Trading | manuelles virtuelles Trading |
| Alerts | Preis-/Indikator-/Signalbedingungen |
| Settings | Provider, Datenupdate, Kostenprofile |

Keine manuellen Fibonacci-, Elliott-Wave- oder Trendlinien-Zeichenwerkzeuge in V1.

## 6. V2/V3

V2: 1H, Low-Code-Strategiebuilder, Scanner, Custom Watchlist, Multi-Asset-Backtest, automatisiertes Multi-Asset-Strategy-Paper-Trading, besseres Gap-Modell, Optimierung, Walk-Forward, Monte Carlo, weitere Provider.

V3: Cloud, Multi-User, KI-Strategiegenerierung, persönliches historisches Echtgeld-Portfolio.

## 7. V1 Definition of Done

Reproduzierbarer Start; dokumentierte Datenabdeckung; Daily+4H; korrekte Adjustments; getestete Indikatoren; deterministischer Backtest; Execution/Sizing/Costs; Performance/Equity/Drawdown/Journal/CSV; Chart; Portfolio; Paper Trading; Alerts; Critical Tests; Provider-Adapter.

## 8. Abgelöste ältere Punkte

Rohstoff-/Spezial-ETCs und Hebelprodukte nicht V1.

Short sowie Limit-/Stop-Entries nicht V1.

SMA50/100/200, RSI, MACD bereits V1.

Scanner V2; Watchlist V1.

Automatisiertes Multi-Asset-Paper-Trading V2.

Konkrete Providerwahl erst nach echtem Smoke-Test.
