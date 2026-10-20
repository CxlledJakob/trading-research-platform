# V2 · WP03 Execution Refactor

Stand: 20.10.2026. Die Ausführungsregeln von `next_open_stop_price_v1` liegen jetzt in `ExecutionCore` (`backend/app/domain/backtesting/core.py`). `run_backtest` ist ein dünner Treiber darüber. Die Fills sind Fill für Fill identisch mit V1; das belegen die Golden-Tests aus WP00, die Pins und die 13 Backtrader-Fälle aus WP01.

## Entscheidung

| Frage | Entscheidung |
|---|---|
| Was ist ein Trade? | Ein Positionszyklus von flach bis flach. Zukäufe und Teilverkäufe gehören zum selben Trade. Das V1-Lot-Journal bleibt als Detail, die V1-Kennzahlen (`trades`, `wins`, `profit_factor` …) zählen weiter Journal-Einträge |

## Bausteine

| Typ | Datei | Regeln |
|---|---|---|
| `ExecutionCore` | `backtesting/core.py` | Je Daily-Bar: Gap-Stop, dann die Entscheidung vom Vortag zum Open, dann Stop und Target auf 4H oder Daily, dann der Trail-Nachzug. `submit` legt Orders an, `close_at_end` verkauft zum letzten Close. Der Kern ist für den Optimizer (WP09) und das Replay (WP27) wiederverwendbar |
| `OrderTicket`, `OrderStatus` | `orders/model.py` | Lebenszyklus `WORKING` → `FILLED`, `REJECTED` oder `CANCELLED`. Endzustände haben Schlusszeit, Ablehnung und Storno einen Grund, gefüllte Orders ihre Fill-IDs. `amendments` zählt Preis- oder Mengenänderungen, etwa durch den Trail |
| Order-Gruppen | `core.py` | Entry, Stop, Target, Exit und End eines Zyklus teilen eine `group_id`. Ein Stop- oder Target-Fill storniert das Gegenstück mit Grund `one cancels other`. Weitere Gründe: `position closed`, `run ended`, `protection replaced`, `no position` |
| IDs | `core.py` | `o-n`, `f-n`, `g-n`, `t-n` je Lauf fortlaufend und deterministisch. `Order.order_id` und `Fill.fill_id` sind neue Felder mit leerem Standardwert |
| `BacktestResult.orders` | `backtesting/engine.py` | Neues Feld mit Standardwert `()`, alle Tickets in Anlagereihenfolge |
| `Position`, `position()` | `portfolio/position.py` | Sicht auf das Konto: Menge, gewichteter Einstandspreis, Einstand, realisiertes und bei gegebenem Kurs offenes Ergebnis. Das Konto bleibt die Quelle |
| `Trade`, `build_trades()` | `portfolio/trades.py` | Fill-IDs von Ein- und Ausstieg, Zeiten, Menge, Durchschnittspreise, Brutto, Gebühren, Netto, Exit-Rolle, MFE und MAE je Stück. Offene Zyklen haben kein Ergebnis |
| `PerformanceReport.trades` | `performance/report.py` | Neues Feld mit Standardwert `()`, aus `build_report` befüllt |

MFE und MAE stammen aus Daily-Bars: die Einstiegs-Bar ganz, weitere Bars bis vor die Ausstiegs-Bar ganz, die Ausstiegs-Bar nur mit dem Ausstiegspreis. Damit sind beide Werte Untergrenzen, wenn ein Ausstieg innerhalb einer Bar liegt.

## Bewusst später

- Speicherung von Orders und Trades; die Datenbank bleibt bei Schema v5. Die Anzeige folgt mit Backtest UI 2.0 (WP26).
- Trade-Kennzahlen (Expectancy, Haltedauer, MFE/MAE-Auswertung) im Analytics Layer (WP05).
- Kosten- und Sizing-Modell in WP04.

## Tests

`backend/tests/unit/test_execution_lifecycle.py` (11 Tests) und `backend/tests/unit/test_trades.py` (4 Tests). Die gesamte Backend-Suite: 227 passed, Frontend 21 passed, Build grün. Die Golden-Fills, `test_backtest_pin` und die Backtrader-Fälle sind unverändert grün.
