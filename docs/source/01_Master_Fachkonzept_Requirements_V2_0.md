# Trading Research Platform – Master-Fachkonzept & Requirements V2

Fachliches Zielbild, Anforderungen, Scope und Versionierung

Version 3.0 · 19.10.2026

> Textabschrift von `01_Master_Fachkonzept_Requirements_V2_0.docx`. Maßgeblich ist die Word-Datei.

## 1. Vision

V2 professionalisiert V1 zu einer lokalen Research-Plattform für Swing Trading, systematische Strategieentwicklung, Backtesting, Optimierung und Robustheitsprüfung. TradingView ist Referenz und Inspiration, nicht vollständiges Zielbild. USP: Daten → Strategie → Backtest → Optimierung → Validation → Out-of-Sample → Robustheit → Experiment.
- V1 bleibt Basis; kein Komplettumbau.
- Windows-first, lokal, Single User, free-first.
- Kein Live-Trading, keine Broker-API, keine Live-Daten-Infrastruktur, Cloud, Mobile oder Social Trading in V2.
- KI/ML nicht V2.
- Backtrader ist Referenz/Ideenquelle für die eigene Engine, nicht Plattformkern.

## 2. V2/V3/V4 Scope

| V2 | V3 | V4+ |
|---|---|---|
| UI/UX, Workspaces, Dashboard | Multi-Asset Strategy Backtesting | KI/ML |
| Watchlist, Labels, Calculated Columns, Scanner | Automatisiertes Strategy Paper Trading | AI Strategy Generation |
| Chart/Backtest 2.0 | Multi-Currency Portfolio | Cloud/Multi-User |
| Strategy Library/Builder | größere Optimizer/Research Features | Advanced Research |
| Optimizer, OOS, Walk-Forward, Monte Carlo |  |  |
| Replay, Alerts, Data Health, Experiments |  |  |

## 3. Strategy Builder

GUI wie ein Power-Automate-Flow; intern verschachtelter Logikbaum/AST bzw. Strategy IR. Code-Strategien bleiben möglich.

| Kategorie | V2 |
|---|---|
| Conditions | Price, Volume, Indicator, Cross, Boolean |
| Vergleiche | >, <, >=, <=, ==, !=, Cross Above/Below |
| Logic | AND, OR, NOT |
| Control Flow | IF / ELSE; Schleifen nur bei klarer, sicherer fachlicher Notwendigkeit |
| Actions | BUY, SELL, CLOSE, SL, TP |
| Komplexität | keine harte technische Grenze; Nutzer hält Strategien überschaubar |

## 4. Optimierung

- Grid Search als transparente Basis.
- Zweiter Algorithmus: TPE/Bayesian-like intelligenter Suchansatz.
- Optimierung als Objective unter Constraints.
- Standard 60 % Train / 20 % Validation / 20 % Test; nicht konfigurierbar in V2.
- Optimizer sieht ausschließlich Train.
- Validation dient Kandidatenauswahl; Test bleibt Holdout.
- Ausgabe: Top 5 + Recommended Candidate.
- Recommended Candidate ist nicht zwingend der höchste Profit.
- 1–2 Parameter: Heatmap; 3+ Parameter: Tabellen/Ranking/Projektionen.
- Suchräume explizit, endlich und UI-seitig kontrolliert.

## 5. Robustheit und Edge

- Walk-Forward als separater Robustness-Test nach normaler Optimierung.
- Monte Carlo V2: Trade-sequence Bootstrap/Reshuffling, z. B. 5.000 Simulationen.
- Outputs: Endkapital-, Drawdown- und Verlustverteilungen, Quantile, Wahrscheinlichkeiten.
- Zusätzlicher Edge-/Zufallstest gegen eine geeignete Nullhypothese; konkrete statistische Methodik als eigenes WP definieren. Nicht jeden Resampling-Wert als Signifikanztest bezeichnen.

## 6. Watchlist, Labels, Scanner

| Konzept | Regel |
|---|---|
| Asset Taxonomy | Asset Type, Exchange, Country, Sector, Industry etc. |
| User Labels | mehrere frei definierte Tags, Name/Farbe/optional Icon |
| System/Auto Labels | automatisch erzeugte technische/semantische Labels, getrennt |
| Watchlists | eigene Collections |
| Scanner | separate dynamische Condition-/Strategy-Abfrage |

- Default-Gruppierung Asset Type; Alternativen Exchange/Country/Sector.
- AND/OR/NOT-Filter.
- Sparklines mit wählbarem Zeitraum.
- Calculated Columns: Titel, Input(s), Expression, Output Number/Percent/Boolean/Category/Status/Signal/Text.
- UI darf strukturierte Tabelle mit Kompartimenten oder Card/Kachel-Ansatz sein; Entscheidung nach Informationsdichte/Scanbarkeit.

## 7. Chart und Backtest

- Chart: Crosshair, Fullscreen, Autoscale, Log-/%-Skala, Indikatoren, Trades, SL/TP, Asset Name + Symbol.
- Chart Layout speichern; PNG und Daten-/Konfigurations-Export.
- Keine Drawing Tools, News, Earnings, Corporate Actions oder Multi-Chart-Synchronisierung in V2.
- Backtest Default 5–8 Kernmetriken; Advanced Metrics ausklappbar.
- Metrics: Return/Net Profit, Max DD, CAGR, Sharpe/Sortino/Calmar, Profit Factor, Win Rate, Expectancy, Trade Count, Exposure/Holding Time.
- Benchmark: Buy & Hold, optional Benchmark Index.
- Mehrere Runs und Optimizer-Kandidaten vergleichbar.

## 8. Historical Replay

- Historischen Startpunkt wählen; Play/Pause/Step/Speed.
- Buy/Sell/Close/SL/TP direkt am Chart.
- Zukunft vollständig verborgen; keine Future Data in Indikatoren/Logik.
- Timeframe innerhalb einer Session fix.
- Replay Sessions speichern.
- Gemeinsamer Execution-Kern mit Backtest und später Paper Trading.

## 9. Alerts

- Price, Indicator, Technical Condition, Strategy Signal.
- Active/Inactive, last trigger, history, optional cooldown.
- V2 keine Actions/Trades.

## 10. Research Cockpit & Experimente

- Dashboard: Scanner-Treffer, letzte Research Runs, Optimizer-Highlights, Strategien/Versionen, Alerts, Data Health.
- Experiment speichert Strategy Version, Parameter, Asset/Universe, Zeitraum, Timeframe, Kosten, Datenkontext, Optimizer-Konfiguration, Ergebnisse, Benchmark, Notes/Tags.
- Experimente müssen technisch nicht immutable sein; Runs sollen aber nachvollziehbar und vergleichbar bleiben.

## 11. Data Health & Universe

- V2 ca. 30–50 kuratierte, liquide Assets; keine User-added Assets.
- Daily möglichst 10 Jahre; 4H ca. 3–5 Jahre; 1H gezielt.
- Deep Research: Nasdaq, Bitcoin, S&P 500; Minute soweit kostenlos/belastbar.
- Checks: Coverage, Freshness, Bar Count, OHLC, Chronologie, Duplikate, Gaps, Timeframe, UTC, Adjustment, Provider Mapping.
- Status OK/WARNING/ERROR/NOT_AVAILABLE.
- Kein stiller Providerwechsel während Research Run.

## 12. Engine-Zielbild nach Backtrader-Review

Strategy → Signal → Order Intent → Order → Execution → Fill → Position → Trade → Analytics.
- Order/Fill/Position/Trade sauber trennen.
- Sizer von Strategy entkoppeln.
- Cost Model für Commission, Spread, Slippage.
- Bracket-/Linked-Order-Konzept prüfen.
- Analyzer-/Observer-Idee als modulare Analytics-/Time-Series-Schicht nutzen.
- Benchmarking und Research-Run-Logging integrieren.
- Optimizer parallelisierbar machen.
- Nicht übernehmen: Cerebro als Architektur, Backtrader Strategy API, UI/Plotting, Broker Integrationen.

## 13. Definition of Done

- V1-Semantik geschützt.
- Builder validiert Regeln.
- Optimizer bounded und holdout-sicher.
- Top 5 + Recommended Candidate.
- OOS, Walk-Forward, Monte Carlo und Edge-Test nachvollziehbar.
- Replay zukunftsblind.
- Watchlist/Scanner/Data Health praktisch nutzbar.
- Experimente dokumentiert und vergleichbar.
- Tests schützen V1.
