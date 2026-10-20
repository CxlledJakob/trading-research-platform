# V2 · WP10 Intelligent Optimizer

Stand: 20.10.2026. Grundlage: Masterplan V2 („Intelligent Optimizer: TPE/Bayesian-like Search, Worker“), Fachkonzept V2 Abschnitt 4 und der Grid Optimizer aus WP09. Neben dem Raster gibt es jetzt eine intelligente Suche: Sie testet nur ein Budget an Kandidaten und lenkt die Suche zu guten Bereichen.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Umsetzung | Eigener TPE-Sampler nach dem Vorbild von Optuna (Standard-TPE, unabhängig je Parameter). Optuna bleibt Vorlage, keine Abhängigkeit. Diese Entscheidung ersetzt den Vorschlag „Optuna mit festem Seed“ aus WP00 |
| Budget | Standard 100 Kandidaten, einstellbar von 2 bis 5000 |
| Seed | Wählbar: „Fester Seed“ (Standard 0) oder „Zufälliger Seed (wird gespeichert)“. Der gezogene Seed steht am Lauf |
| Budget ≥ Raster | Dann läuft das ganze Raster; Vorschau und Ergebnis nennen das |

Übernommen von Optuna:

- Die ersten 10 Kandidaten sind zufällig.
- Die guten Kandidaten sind die besten `min(ceil(0,1 · n), 25)`, der Rest die schlechten. Kandidaten ohne Kennzahl oder mit Fehler zählen als schlechteste.
- Je Parameter eine Dichte für gut und eine für schlecht, mit Prior-Gewicht 1. Aus der guten Dichte werden 24 Werte gezogen; es gewinnt der Wert mit dem größten Verhältnis gut zu schlecht.
- Kernbreite: größerer Abstand zum Nachbarn, begrenzt zwischen Spanne / min(100, n + 1) und Spanne. Der Prior ist ein breiter Kern in der Mitte.

Angepasst an das endliche Raster der Plattform:

- Zahlen werden über ihre Position im Raster gesucht. Jeder Kern ist eine diskretisierte, auf das Raster abgeschnittene Normalverteilung; so liegt jeder Vorschlag genau auf dem Raster der Version.
- Ja/Nein-Parameter nutzen Häufigkeiten plus gleichmäßigen Prior.
- Jeder Kandidat ist neu. Ein schon getesteter Vorschlag wird bis zu 32-mal neu gezogen, danach kommt ein zufälliger neuer Kandidat.
- Die Suche läuft in Paketen von 8 Kandidaten. Ein Paket wird parallel gerechnet, danach lernt der Sampler aus allen Ergebnissen des Pakets in Kandidatenreihenfolge. Damit ergibt derselbe Seed bei 1 Worker und bei 8 Workern dieselbe Suche.
- Ohne Seed zieht der Server einen Seed zwischen 0 und 2³¹ − 1.

Alles andere bleibt wie in WP09: Datenbasis, Suchbereich, Grenze 5000, Ranking und Top 5, Speicherung, „Als Backtest öffnen“. Läufe aus WP09 lesen sich weiter als Raster-Läufe. Ein Schema-Wechsel ist nicht nötig; Verfahren, Budget und Seed stehen in der Konfiguration des Laufs.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Sampler | `domain/research/tpe.py` | `TpeSampler(space, seed)` mit `propose(history, taken, count)`; `good_count` |
| Suche | `application/search.py` | `GridSearch` (ganzes Raster in einem Paket) und `TpeSearch` (Pakete von 8, `tell` mit den Ergebnissen) |
| Anwendungsfall | `application/optimizer.py` | `GridInput` mit `algorithm`, `budget`, `seed`; Prüfung des Budgets, Rückfall auf das Raster, Seed ziehen; `GridRunner` rechnet Paket für Paket mit einem Pool je Lauf |
| API | `api/dto.py` | Anfrage: `algorithm` (`grid` oder `tpe`), `budget`, `seed`. Vorschau: `grid_size`, `algorithm`, `requested_algorithm`. Lauf zusätzlich: `seed`, `random_seed` |

Regeln der Prüfung: Beim Raster ist kein Budget erlaubt. Bei TPE muss das Budget zwischen 2 und 5000 liegen, der Seed darf nicht negativ sein, und der Suchraum braucht mindestens 2 Kandidaten.

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Typen | `services/optimizer.ts` | `Algorithm`, neue Felder in Anfrage, Vorschau und Lauf |
| Modell | `features/builder/optimizerModel.ts` | `ALGORITHMS`, `SEED_MODES`, `DEFAULT_BUDGET`; `gridBody` sendet Budget und Seed nur bei TPE; `previewText`, `algorithmText` |
| Oberfläche | `features/builder/OptimizerPanel.tsx` | Abschnitt „Suchverfahren“: „Raster (alle Kombinationen)“ oder „Intelligent (TPE)“, Budget, Seed-Modus und Seed. Vorschau, Ergebnis und Liste zeigen Verfahren und Seed |

## Später

- Gewichtetes Ziel, harte Bedingungen und Empfehlung (WP11).
- Train/Validation/Test mit gesperrtem Holdout (WP12).
- Abhängige Parameter (Multivariate-TPE) und Abbruch eines laufenden Laufs.

## Tests

- Backend 307 (`uv run pytest -q`), davon neu `tests/unit/test_tpe.py` (5) und 4 API-Tests in `tests/integration/test_optimizer_api.py`: Budget reproduzierbar, zufälliger Seed gespeichert, Budget ≥ Raster läuft als Raster, Ergebnis gleich bei 1 und 2 Workern.
- Frontend 38 (`npm test -- --run`), davon 2 neue Modell-Tests; `npm run build` ohne Fehler.
- V1 unverändert: Golden-Tests grün.
- Live: MACD-Beispiel auf dem ersten Asset, Budget 20 von 162, zufälliger Seed, Lauf fertig mit 20 Kandidaten.
