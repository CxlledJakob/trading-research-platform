# V2 · WP14 Walk-Forward

Stand: 21.10.2026. Grundlage: Masterplan V2 („Walk-Forward: separate robustness test“), Fachkonzept V2 Abschnitt 5 („Walk-Forward als separater Robustness-Test nach normaler Optimierung“) und Zielarchitektur Abschnitt 8. Der Test aus WP12 bleibt gesperrt.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Verfahren | Jede Falte sucht neu, mit demselben Raster oder derselben TPE-Suche (Budget und Seed des Laufs). Danach handelt nur das folgende Out-of-Sample mit den gewählten Parametern. Der ursprüngliche Lauf bleibt unverändert |
| Fenster | Rollierend und fest, nicht einstellbar. Drei Falten. Das Out-of-Sample ist ein Fünftel der Bars, abgerundet; der Rest ist das In-Sample, also etwa doppelt so lang. Ein Rest bleibt im In-Sample. Kürzer als 10 Tagesbars wird abgelehnt |
| Auswahl | Plateau-Regel auf dem Train der Falte, dieselbe wie im Modus ohne Validation. Keine innere 60/20-Aufteilung. Kandidaten mit Fehler zählen nicht |
| Abschnitt | Bei 60/20/20 nur Train und Validation. Der gesperrte Test bleibt außen vor. Ein Lauf ohne Holdout nutzt den ganzen Zeitraum |

Abgeleitete Regeln, offen festgelegt:

- Die Suche einer Falte sieht nur ihre In-Sample-Bars. Das Out-of-Sample bekommt diese Bars als Warmup; Orders beginnen am ersten Out-of-Sample-Bar. Kennzahlen zählen nur dieses Fenster.
- Der Out-of-Sample-Score reiht dieses eine Ergebnis in die In-Sample-Kandidaten derselben Falte ein, 0 für den schlechtesten und 1 für den besten. Der Mittelwert zählt nur Falten mit einem Ergebnis.
- Eine Falte ohne gültigen Kandidaten bleibt in der Tabelle und fällt aus dem Mittelwert.
- Der Lauf speichert das Ergebnis einmal (Schema v10). Ein zweiter Klick liefert es wieder. Ein abgebrochener Lauf lässt sich erneut starten. Ein Neustart des Servers markiert einen laufenden Walk-Forward als unterbrochen.
- Der Walk-Forward ersetzt den Holdout nicht und öffnet ihn nicht.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Fenster | `domain/research/walkforward.py` | `walk_forward_windows` |
| Ausführung | `application/optimizer.py` | `walk_forward`: drei Suchen auf dem Hintergrund-Thread, je Falte ein Out-of-Sample |
| Speicherung | `infrastructure/storage/schema.py`, `optimizations.py` | Schema v10: `walk_status`, `walk_progress`, `walk_result`, `walk_error` |
| API | `api/dto.py`, `api/app.py` | `walk_forward` am Lauf. `POST /optimizations/{id}/walk-forward` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Typen | `services/optimizer.ts` | `WalkForward`, `openWalkForward` |
| Oberfläche | `features/builder/OptimizerPanel.tsx`, `builder.css` | Button „Walk-Forward prüfen“, Fortschritt, Tabelle je Falte und der mittlere Out-of-Sample-Score |

## Später

- Monte Carlo und der Edge-Test bleiben eigene Robustheitsprüfungen.
- Eine zusammengesetzte Equity über die drei Fenster ist nicht Teil dieses Laufs.

## Tests

- Backend: `uv run pytest -q`. Neu sind `tests/unit/test_walkforward.py`, der API-Lauf außerhalb des Holdouts, die Ablehnung eines kurzen Abschnitts, der TPE-Lauf über den ganzen Zeitraum und die Migration v9 nach v10.
- Frontend: `npm test -- --run`, `npm run build`.
- V1 unverändert: die Golden-Tests bleiben grün. Die Kandidaten des ursprünglichen Laufs bleiben die der ersten Suche.
