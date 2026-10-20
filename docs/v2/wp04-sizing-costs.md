# V2 · WP04 Sizing & Cost Model

Stand: 20.10.2026. Grundlage: Fachkonzept V2 Abschnitt 12 („Sizer von Strategy entkoppeln“, „Cost Model für Commission, Spread, Slippage“), Technisches Gesamtkonzept V2 Abschnitt 4 (Fill mit Commission, Spread, Slippage) und die Folgerungen aus dem WP01-Review. Die V1-Formeln für Sizing, Provision, Spread und Slippage bleiben unverändert; die Golden-Fills aus WP00 und die Backtrader-Fälle aus WP01 sind unverändert grün.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Was gilt, wenn Strategie und Lauf eine Größe liefern? | Die Größe der Strategie (`Decision.enter`) gilt, sonst der Lauf-Sizer. V1-Strategien laufen unverändert |
| Woher kommt der Stop für Risiko-% über den Lauf-Sizer? | Aus der Protection der Kaufentscheidung, sonst aus der wartenden Protection. Ist nur ein Trail gesetzt, gilt beim Einstieg aus flacher Position der Trail-Stop am Einstiegs-Open. Ohne Stop wird der Kauf mit Grund abgelehnt |

## Bausteine

| Typ | Datei | Regeln |
|---|---|---|
| `Sizer` | `portfolio/sizer.py` | Sizing des Laufs ohne Stop: Methode, Compounding, Stückzahl, Betrag, Prozent. `instruction(stop)` erzeugt beim Einstieg ein V1-`Sizing`. Die Prüfregeln sind die von V1 |
| `Decision.buy` | `strategy/api.py` | Kauf ohne Größe. Neues Feld mit Standardwert `False` |
| `run_backtest(..., sizer=)` | `backtesting/engine.py`, `core.py` | Lauf-Sizer, optional. Ein Kauf ohne Größe und ohne Sizer wird abgelehnt: `buy without a size needs a run sizer` |
| `Experiment.sizing` | `research/experiment.py` | Typ jetzt `Sizer`; der Stop gehört zur Strategie, nicht zum Experiment |
| `Fill.spread`, `Fill.slippage` | `orders/model.py`, `execution/pricing.py` | Je Fill Referenzpreis × Satz × Menge. Beide stecken schon im Fill-Preis und im Notional; `fee` bleibt die Provision |
| `CostSummary`, `cost_summary()` | `performance/report.py` | Summe von Provision, Spread und Slippage über alle Fills, dazu `total`. Neues Feld `PerformanceReport.costs` |

Die V1-Regeln, die WP01 als ausdrücklich zu dokumentieren benannt hat, gelten weiter. Spread und Slippage wirken voll auf jeden Fill, auch auf Stop, Ziel und End-Fill, jeweils gegen den Trader. Sie sind nicht auf die Kerzenspanne begrenzt. Ein Stop durch eine Gap füllt zum Stop-Preis. Die Provision ist `max(Minimum, fix + Prozent × Notional)`, begrenzt durch ein optionales Maximum und null ab einer Freigrenze.

## Bewusst später

- Die API und die bestehenden V1-Strategien geben die Größe weiter selbst mit; der Builder (WP06/07) nutzt `Decision.buy` mit dem Sizer des Experiments.
- Speicherung der Kostenaufteilung und Anzeige mit Backtest UI 2.0 (WP26); die Datenbank bleibt bei Schema v5.
- Kostenkennzahlen im Verhältnis zu Ergebnis und Umsatz im Analytics Layer (WP05).

## Tests

`backend/tests/unit/test_sizing_costs.py`, 9 Tests. `test_research_domain.py` nutzt jetzt `Sizer`. Die gesamte Backend-Suite: 236 passed.
