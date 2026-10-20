# V2 · WP13 Optimization Visuals

Stand: 20.10.2026. Grundlage: Masterplan V2 („Optimization Visuals: tables, heatmaps, 3+ dimension views“) und der Cursor-Kontext: ein Parameter als Ranking, zwei als Heatmap, ab drei Tabellen, Ranking und Projektionen. Der Farbwert ist der Train-Score aus WP11, von 0 bis 1. Die Validation und der Holdout bleiben in der Ergebnisliste darüber.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Projektion ab 3 Parametern | Je Parameter eine Rang-Ansicht mit dem besten gültigen Score je Wert, plus eine Heatmap, deren beide Achsen du wählst. Standard sind die ersten beiden variierten Parameter |
| Darstellung | HTML und CSS, ohne zusätzliche Chart-Bibliothek |

Abgeleitete Regeln, offen festgelegt:

- Variiert ist ein Parameter, der in den Ergebnissen mehr als einen Wert hat. Feste Parameter erscheinen nicht als Achse.
- Eine Zelle zeigt den besten gültigen Train-Score. Bei gleichem Score gilt die kleinere Kandidatennummer. Eine Zelle nur mit ungültigen Kandidaten ist grau. Eine ungetestete Zelle, typisch bei TPE, bleibt leer.
- Ein Kandidat mit Fehler zählt als ungültig.
- Ein Parameter: nur die Rang-Ansicht. Zwei Parameter: nur die Heatmap dieser beiden. Ab drei: Rang-Ansichten, wählbare Heatmap und die Tabelle aller Kandidaten, 25 je Seite.
- Ein Klick auf eine Zelle oder einen Balken zeigt den Kandidaten und „Als Backtest öffnen“. Die Top 5 und der empfohlene Kandidat bleiben wie bisher.
- Die Punkte kommen über `GET /optimizations/{id}/candidates`, einmal wenn der Lauf fertig ist, nicht bei jeder Fortschrittsabfrage. Der Score wird dabei neu aus den gespeicherten Kennzahlen gerechnet. Ein Schema-Wechsel ist nicht nötig.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Anwendungsfall | `application/optimizer.py` | `points`: alle Kandidaten, gültige zuerst, dann nach Score |
| API | `api/dto.py`, `api/app.py` | `PointResponse` und `GET /optimizations/{id}/candidates` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Modell | `features/builder/optimizerVisual.ts` | `variedNames`, `ranking`, `heatmap`, Seiten der Tabelle |
| Oberfläche | `features/builder/OptimizerCharts.tsx`, `OptimizerPanel.tsx`, `builder.css` | Rang-Balken, Heatmap, Achsenwahl, Tabelle |

## Später

- Kennzahl statt Score in der Zelle umschaltbar.
- Validation-Score in der Heatmap, sobald er für alle Kandidaten vorliegt.

## Tests

- Backend: `uv run pytest -q`, darunter `test_candidate_points_follow_the_score`.
- Frontend: `npm test -- --run`, darunter `optimizerVisual.test.ts`; `npm run build`.
- V1 unverändert: Golden-Tests grün.
