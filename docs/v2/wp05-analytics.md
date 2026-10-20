# V2 · WP05 Analytics Layer

Stand: 20.10.2026. Paket `backend/app/domain/analytics/`. Grundlage: Fachkonzept V2 („Metrics: Return/Net Profit, Max DD, CAGR, Sharpe/Sortino/Calmar, Profit Factor, Win Rate, Expectancy, Trade Count, Exposure/Holding Time“; „Benchmark: Buy & Hold, optional Benchmark Index“) und Master Context V2 („Avg Win/Loss“). Die Liste entspricht `Metric` aus WP02. Die V1-Kennzahlen in `TradeMetrics` bleiben unverändert.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Annualisierung und risikofreier Zins | Tagesrenditen der Equity-Kurve; 252 Tage pro Jahr für Aktie, ETF und Index, 365 für Krypto. Risikofreier Zins als Einstellung je Lauf, Standard 0 (`Experiment.risk_free_rate`). Stichproben-Standardabweichung |
| Basis der Trade-Kennzahlen | Trades als Positionszyklen aus WP03. Die V1-Kennzahlen auf Lot-Basis bestehen daneben weiter |
| Buy & Hold | Läuft wie eine Strategie durch dieselbe Engine: Kauf mit ganzem Kapital am ersten Close, Fill zum Open der zweiten Bar, gleiche Kosten, Verkauf am letzten Close |
| Exposure | Anteil der Daily-Bars, an deren Close eine Position offen ist |

## Definitionen

| Kennzahl | Rechnung | Ohne Wert (`None`) |
|---|---|---|
| Net Profit, Return | Endkapital − Startkapital; geteilt durch Startkapital | – |
| Max Drawdown | größter Rückgang vom Hoch als Anteil (V1-Wert) | – |
| CAGR | (Ende ÷ Start)^(1 ÷ Jahre) − 1; Jahre = Kalenderzeit erste bis letzte Bar ÷ 365,25. Endkapital ≤ 0 ergibt −1 | Lauf ohne Zeitspanne |
| Sharpe | Mittel der Überrenditen ÷ Stichproben-Standardabweichung × √Tage. Überrendite = Tagesrendite − Zins ÷ Tage | weniger als 2 Renditen, flache Kurve |
| Sortino | Mittel der Überrenditen ÷ √(Summe der negativen Überrenditen² ÷ alle Tage) × √Tage | keine negative Überrendite |
| Calmar | CAGR ÷ Max Drawdown | kein Drawdown |
| Profit Factor | Summe Gewinner ÷ Summe Verlierer, netto | kein Verlierer |
| Win Rate, Expectancy, Avg Win, Avg Loss | je geschlossenem Trade, netto nach Gebühren; Avg Loss ist negativ | keine Trades bzw. keine Gewinner/Verlierer |
| Trade Count | Anzahl geschlossener Trades | – |
| Holding Time | mittlere Dauer geschlossener Trades in Tagen | keine Trades |
| Exposure | Bars mit offener Position am Close ÷ alle Bars; der Zwangsverkauf am letzten Close zählt nicht als Schließen | – |

## Bausteine

| Typ | Datei | Inhalt |
|---|---|---|
| `RunMetrics`, `run_metrics()` | `analytics/metrics.py` | Alle Kennzahlen eines Laufs; `values()` liefert sie je `Metric` für Ziel und Bedingungen (WP11) |
| `BuyAndHold`, `buy_and_hold()` | `analytics/benchmark.py` | Benchmark-Lauf mit Ergebnis, Report und Kennzahlen. Ein Index-Benchmark ist Buy & Hold auf dessen Bars |
| `compare()`, `BenchmarkComparison` | `analytics/benchmark.py` | Überrendite und Über-CAGR des Laufs gegenüber dem Benchmark. Renditen sind Anteile, daher auch bei anderer Währung vergleichbar |
| `Experiment.risk_free_rate` | `research/experiment.py` | Standard 0, erlaubt von 0 bis unter 1 |

## Bewusst später

- Auswahl der 5–8 Standardkennzahlen und das Ausklappen der übrigen gehören zur Backtest UI 2.0 (WP26).
- Kosten für einen Index-Benchmark legt der Aufrufer fest; die Anbindung an Experimente und die API folgt mit WP17 und WP26.
- Speicherung der Kennzahlen; die Datenbank bleibt bei Schema v5.

## Tests

`backend/tests/unit/test_analytics.py` (7 Tests), dazu 1 Test für den Zins in `test_research_domain.py`. Die gesamte Backend-Suite: 244 passed.
