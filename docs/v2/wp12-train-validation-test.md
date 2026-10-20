# V2 · WP12 Train / Validation / Test

Stand: 20.10.2026. Grundlage: Masterplan V2 („Train/Validation/Test: 60/20/20, holdout locking“), Fachkonzept V2 Abschnitt 4, Zielarchitektur Abschnitt 8 („Test wird technisch erst nach Optimizer/Kandidatenauswahl freigegeben“) und die Entscheidung aus WP00: chronologisch nach Tagesbars, Indikatoren dürfen frühere Bars als Warmup lesen, Trades entstehen nur im Abschnitt. Der Optimizer sieht nur Train. Die Validation wählt den empfohlenen Kandidaten. Der Test bleibt gesperrt, bis er ausdrücklich geöffnet wird.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Gesamtzeitraum | Bleibt als Extra-Option „Gesamter Zeitraum (ohne Holdout-Schutz)“. Standard ist 60/20/20. Ohne Holdout gibt es keine Validation und keinen Test; die Empfehlung bleibt die Nachbar-Regel aus WP11 |
| Holdout | Button „Holdout prüfen“ nur für den empfohlenen Kandidaten. Das Ergebnis wird einmal gespeichert. Die anderen Kandidaten bleiben gesperrt |

Abgeleitete Regeln, offen festgelegt:

- Train sind die ersten 60 % der Tagesbars, abgerundet. Validation läuft bis 80 %, der Rest ist Test, damit ein Rest im Test bleibt. 10 Bars werden 6/2/2, 11 Bars 6/2/3. Train braucht zwei Bars, Validation und Test je eine; kürzer als 4 Bars wird abgelehnt.
- Die Suche läuft nur auf dem Train und bekommt keine Bars aus Validation oder Test. Danach werden die Top 5 auf der Validation bewertet. Der Train ist dabei Warmup: die Strategie sieht ihn, Orders beginnen erst am ersten Validation-Bar. Kennzahlen zählen nur die Validation.
- Der Train selbst hat kein Warmup. „Als Backtest öffnen“ liest genau das Train-Fenster und stimmt mit den Train-Kennzahlen überein.
- Empfohlen wird unter den Top 5, die auf Train und auf Validation alle Bedingungen erfüllen, der beste Validation-Score. Bei Gleichstand bleibt der bessere Train-Rang. Fehlt ein Wert, gilt die Bedingung als nicht erfüllt.
- Der Test wird mit Train und Validation als Warmup bewertet, nur für diesen einen Kandidaten, und nur auf Knopfdruck nach einem fertigen Lauf. Ein zweiter Klick liefert das gespeicherte Ergebnis.
- Die Fenster stehen in der Konfiguration des Laufs, der Holdout in eigenen Spalten (Schema v9). Neue Bars verschieben einen gespeicherten Lauf nicht. Läufe vor WP12 haben kein Split und behalten die Nachbar-Empfehlung.
- Ein Lauf über den gesamten Zeitraum speichert kein Split. Sein Holdout-Knopf wird abgelehnt.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Aufteilung | `domain/research/split.py` | `split_counts` |
| Ausführung | `domain/backtesting/engine.py` | `trade_from`: frühere Bars bleiben sichtbar, Orders beginnen erst dort. Ohne Angabe bleibt der Lauf wie bisher |
| Auswahl | `domain/research/scoring.py` | `recommend_validation` |
| Worker | `application/grid_worker.py` | `Plan.section`: Kennzahlen nur ab diesem Bar |
| Anwendungsfall | `application/optimizer.py` | Split in der Vorschau und der Konfiguration; nach der Suche die Top 5 auf der Validation; `holdout` |
| Speicherung | `infrastructure/storage/schema.py`, `optimizations.py` | Schema v9: `validation_metrics`, `validation_error`, `oos_candidate`, `oos_metrics`, `oos_error` |
| API | `api/dto.py`, `api/app.py` | Vorschau und Lauf: `split`. Kandidat: Validation-Score. Lauf: `oos`. `POST /optimizations/{id}/holdout` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Typen | `services/optimizer.ts` | `SplitInfo`, `HoldoutResult`, `openHoldout` |
| Oberfläche | `features/builder/OptimizerPanel.tsx`, `builder.css` | Datenbasis „Train / Validation / Test (60/20/20)“, Vorschau mit Validation und gesperrtem Test, Spalte Validation, Empfehlung nach Validation-Score, Button „Holdout prüfen“ und das gespeicherte Ergebnis |

## Später

- Heatmaps und Projektionen (WP13).
- Walk-Forward, Monte Carlo und Edge-Test bleiben eigene Robustheitsprüfungen.

## Tests

- Backend: `uv run pytest -q`. Neu sind `tests/unit/test_split.py`, die Validation-Auswahl in `tests/unit/test_scoring.py`, der Warmup-Lauf in `tests/unit/test_backtest.py`, der Holdout-API-Test und die Migration v8 nach v9.
- Frontend: `npm test -- --run`, `npm run build`.
- V1 unverändert: Golden-Tests grün. `trade_from` ändert einen Lauf ohne diese Angabe nicht.
