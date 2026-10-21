# V2 · WP17 Experiment-Verwaltung

Stand: 21.10.2026. Grundlage: Masterplan V2 („persist/compare/promote candidates“) und Fachkonzept V2 Abschnitt 10. Ein Experiment ist der festgehaltene Stand eines fertigen Laufs. Die Zahlen sind eine Momentaufnahme. Name, Notiz und Tags bleiben änderbar.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Was festgehalten wird | Der empfohlene Kandidat, das Such-Setup und die Robustheit, die schon gespeichert ist: Holdout, Walk-Forward, Monte Carlo, Edge. Fehlende Tests bleiben leer. Sichern ist auch vorher möglich |
| Fenster | Ein Lauf über den ganzen Zeitraum wird als Gesamtperiode gespeichert, nicht als 60/20/20. Ein Split-Lauf bleibt 60/20/20. Die Anteile sind fest |
| Vergleich | Tabelle auf dem Tab Optimierung. Keine neue Seite |
| Benchmark | Buy & Hold desselben Assets, nur als Name. Die Rendite rechnet dieses Paket nicht |

Abgeleitete Regeln:

- Der Lauf muss fertig sein und einen empfohlenen Kandidaten haben. Derselbe Lauf lässt sich nur einmal sichern.
- Die Momentaufnahme liest die Datenlage beim Sichern (Quelle, Adjustment, Intrabar). Sie legt keinen Backtest an.
- Ein späterer Lauf ändert die gespeicherten Zahlen nicht. Ein zweites Sichern wird abgelehnt.
- Bei 60/20/20 reicht der gespeicherte Zeitraum bis zum Ende des gesperrten Tests. Die Suche selbst sah nur das Train.
- Holdout nur, wenn er zum empfohlenen Kandidaten gehört. Walk-Forward nur als Mittelwert eines fertigen Laufs. Monte Carlo nur die Verlustwahrscheinlichkeit, Edge nur den Anteil. Nichts davon heißt „signifikant“.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Typ | `domain/research/experiment.py` | `full_period` neben der festen 60/20/20-Regel |
| Anwendungsfall | `application/experiments.py` | Sichern, Lesen, Name/Notiz/Tags ändern |
| Speicherung | `infrastructure/storage/schema.py`, `experiments.py` | Schema v13, Tabelle `experiments`, ein Lauf genau einmal |
| API | `api/dto.py`, `api/app.py` | `GET/POST /experiments`, `GET/POST /experiments/{id}` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Typen | `services/optimizer.ts` | `Experiment`, `listExperiments`, `saveExperiment`, `updateExperiment` |
| Oberfläche | `features/builder/OptimizerPanel.tsx`, `builder.css` | Button „Als Experiment sichern“, Vergleichstabelle, Name, Notiz, Tags |

## Später

- Asset-Universum bleibt WP18.
- Die Buy-&-Hold-Rendite bleibt WP26.
- Das Research Cockpit bleibt WP29.

## Tests

- Backend: `uv run pytest -q`. Neu sind die erlaubte Gesamtperiode, die Migration v12 nach v13 und der API-Lauf, der einen fertigen Lauf einmal sichert.
- Frontend: `npm test -- --run`, `npm run build`.
- V1 unverändert. Sichern schreibt keinen Backtest-Lauf.
