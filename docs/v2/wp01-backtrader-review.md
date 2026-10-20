# V2 · WP01 Backtrader Review und PoC

Stand: 20.10.2026. Geprüft wurde Backtrader 1.9.78.123 unter Python 3.12, installiert nur in der Abhängigkeitsgruppe `poc`. Grundlage sind das Technische Gesamtkonzept V2, Abschnitt 13, und der Master Context V2, Abschnitt „Backtrader Review“. Unsere fachliche Semantik bleibt führend. Backtrader-Code, Cerebro und die Backtrader-API werden nicht Teil von `backend/app`; ein Test prüft das.

Die Aussagen zu Backtrader stammen aus dem Quelltext von `backtrader/brokers/bbroker.py` und `backtrader/strategy.py` der installierten Version und aus den Läufen des PoC.

## 1. PoC

| Datei | Inhalt |
|---|---|
| `scripts/backtrader_poc/cases.py` | 13 Teilfälle in den fünf geforderten Gruppen, mit erwarteter Einordnung und Ursache |
| `scripts/backtrader_poc/ours.py` | Lauf über `run_backtest` der V1-Engine |
| `scripts/backtrader_poc/theirs.py` | Lauf über Cerebro mit eigenem Listen-Feed, Bracket-Orders, StopTrail und einer CommInfo nach V1-Formel |
| `scripts/backtrader_poc/compare.py` | gemeinsames Fill-Format, Vergleich mit Toleranz 1e-6 |
| `scripts/backtrader_poc/report.py`, `scripts/run_backtrader_poc.py` | Tabelle `docs/v2/wp01-backtrader-cases.md` |
| `backend/tests/unit/test_backtrader_poc.py` | 19 Tests; ohne installiertes Backtrader werden sie übersprungen |

Ergebnis: 8 von 13 Teilfällen stimmen Fill für Fill überein, 5 weichen ab. Jede Abweichung hat eine benannte Ursache, keine ist ein Fehler in der V1-Engine.

| Gruppe | Übereinstimmung | Abweichung |
|---|---|---|
| Buy/Sell | Signal am Schluss, Fill zum nächsten Open | keine |
| SL/TP | Stop und Ziel innerhalb der Kerze; Stop gewinnt bei Doppeltreffer | Gap durch den Stop (2c), Treffer in der Einstiegskerze (2e) |
| Trailing | – | Nachziehen nach Hoch gegen Schluss, Startpunkt (3) |
| 4H-Intrabar | 4H-Auflösung und Daily-Fallback | keine |
| Commission/Slippage | Provision nach V1-Formel, Slippage auf Market und Stop | Slippage auf Zielen (5c), Begrenzung auf die Kerzenspanne im Standard (5d) |

## 2. Semantische Unterschiede

**Gap durch den Stop (2c).** V1 füllt zum Stop-Preis, auch wenn das Open darunter liegt. Backtrader füllt zum Open. Die V1-Regel ist für Long-Positionen optimistisch: im Fall 2c 90 statt 85. Die V2-Dokumente verlangen, die V1-Gap-Regel beizubehalten. WP03 ändert sie deshalb nicht.

**Schutz in der Einstiegskerze (2e).** V1 prüft Stop und Ziel ab dem Einstiegs-Fill in derselben Kerze. Backtrader aktiviert Bracket-Kinder über `_toactivate` erst im nächsten Broker-Zyklus, also ab der nächsten Kerze. V1 ist hier konservativer, weil ein Stop am Einstiegstag sichtbar wird.

**Doppeltreffer in einer Kerze (2d, 4b).** Beide wählen den Stop, aus verschiedenen Gründen. V1 hat eine feste Regel. Backtrader arbeitet die offenen Orders in Einreichungsreihenfolge ab; `buy_bracket` reicht den Stop vor dem Limit ein. Mit anderer Reihenfolge gewinnt in Backtrader das Ziel.

**Trailing (3).** V1 startet beim Einstiegs-Open minus Abstand und zieht nach jedem Tageshoch nach. Backtrader `StopTrail` startet beim Schluss der Kerze, in der die Order entsteht, und zieht mit `trailadjust(pclose)` nach dem Schlusskurs nach. V1 stoppt dadurch früher und höher.

**Kosten (5c, 5d).** V1 verschlechtert jeden Fill um Spread und Slippage, auch Ziel-Fills. Backtrader füllt eine Limit-Order innerhalb der Kerze ohne Slippage und begrenzt Slippage im Standard (`slip_match=True`, `slip_out=False`) auf Hoch und Tief. Ein Spread fehlt in Backtrader; im PoC wird er der Slippage zugeschlagen. Der Broker-Parameter `slip_open` steht auf `False`, `set_slippage_perc` setzt ihn aber auf `True`.

**Laufende Position am Ende.** V1 verkauft am letzten Schluss und markiert das als `end`. Backtrader lässt die Position offen und bewertet sie nur. Die PoC-Fälle sind deshalb alle vor dem Ende flach.

**Zahlen.** Backtrader rechnet in `float`, V1 in `Decimal`. Im PoC liegen die Differenzen unter 1e-6. V2 bleibt bei `Decimal`.

## 3. Konzeptvergleich

| Thema | Backtrader | V1 | Folgerung für V2 | WP |
|---|---|---|---|---|
| Order Lifecycle | Status Created, Submitted, Accepted, Partial, Completed, Canceled, Expired, Margin, Rejected; Meldung über `notify_order` | Intent wird sofort zum Fill; Ablehnungen als Text in `rejections` | Order mit ID, Status und Zeitstempel je Statuswechsel; Ablehnung als Status mit Grund. Fill-Werte bleiben gleich | 03 |
| Broker State | ein veränderlicher Broker mit Cash, Positionen, offenen Orders | unveränderliches `Account` mit FIFO-Lots | unveränderliches Konto behalten; Position als abgeleitete Sicht (Menge, Durchschnittspreis, realisiert, unrealisiert) | 03 |
| Trade | `Trade` je Positionszyklus mit PnL und Dauer | Journal je geschlossenem Lot | Trade als Positionszyklus mit Verweisen auf Entry- und Exit-Fills; Lot-Journal bleibt für die bestehenden Kennzahlen | 03, 05 |
| Sizer | eigene Klasse `Sizer._getsizing`, vom Strategy-Code getrennt | die Strategie wählt `Sizing` in der `Decision` | Sizer pro Lauf konfigurieren; die Strategie liefert die Absicht. V1-Strategien behalten ihren Weg über einen Adapter | 04 |
| Commission | `CommInfoBase`: Prozent oder fix, Marge, Multiplikator, Zinsen | Fix, Prozent, Minimum, Maximum, Freigrenze | V1-Modell behalten, es ist für Privatanleger genauer. Provision, Spread und Slippage im Fill getrennt ausweisen | 04 |
| Slippage | globale Broker-Einstellung mit vier Schaltern | Spread und Slippage voll auf jedem Fill | V1-Regel behalten und je Fill getrennt speichern. Die Backtrader-Schalter zeigen, welche Regeln ausdrücklich dokumentiert sein müssen | 04 |
| Bracket / OCO | `buy_bracket`: Parent, Stop, Limit; Kinder ab nächster Kerze; OCO bricht die andere Order ab | `Protection` im Engine-Zustand | Order Group mit Rollen Entry, Stop, Target und Regel „aktiv ab Einstiegs-Fill in derselben Kerze“ (V1) | 03 |
| Analyzer / Observer | Analyzer rechnen am Ende (Sharpe, Drawdown, TradeAnalyzer); Observer zeichnen je Kerze auf | `build_report` nach dem Lauf | Analytics als einzelne, reine Funktionen über Fills und Equity-Reihe; jede Kennzahl einzeln testbar | 05 |
| Multi-Timeframe | `resampledata` und `replaydata` erzeugen größere Timeframes aus kleineren | Daily und 4H als getrennte native Serien | native Serien behalten. Abgeleitete Serien nur gekennzeichnet (Data Health „native/derived“) | 19, 20 |
| Benchmark | Observer `Benchmark` gegen eine zweite Datenreihe | fehlt | Buy & Hold derselben Serie als Standard, Index optional | 05 |
| Optimizer | `optstrategy` mit `multiprocessing`; `optdatas` lädt Daten einmal, `optreturn` gibt schlanke Ergebnisse zurück | fehlt | Daten einmal laden, unveränderlich an Worker geben, nur Kennzahlen zurückgeben. Unter Windows startet `spawn` jeden Worker neu, daher wenige langlebige Worker | 09, 10 |

## 4. Was nicht übernommen wird

- Cerebro als zentrale Steuerung. Unsere Use Cases bleiben in `application`, die Engine bleibt eine Funktion über unveränderliche Eingaben.
- Die Backtrader-Strategy-API mit Lines und Metaklassen. Strategien sehen weiter nur die Vergangenheit über `StrategyContext`.
- Plotting und Oberfläche.
- Broker- und Live-Anbindungen.
- `float` als Geldtyp.

## 5. Abnahme für WP03

- `backend/tests/regression/test_v1_golden_fills.py` und `test_backtest_pin.py` bleiben unverändert grün.
- Die Fälle dieses PoC behalten ihr Ergebnis. Ein Wechsel von „gleich“ zu „abweichend“ oder umgekehrt ist eine Semantikänderung.

## 6. Offener Punkt

Die V1-Gap-Regel ist im Long-Fall optimistisch (Fall 2c). Die V2-Dokumente legen fest, sie beizubehalten, und WP03 tut das. Ob V2 zusätzlich eine zweite, benannte Policy „Gap zum Open“ für Robustheitsvergleiche anbieten soll, legen die Dokumente nicht fest. Das bleibt eine Entscheidung des Nutzers.
