# V2 · WP09 Grid Optimizer

Stand: 20.10.2026. Grundlage: Masterplan V2 („Grid Optimizer“), Fachkonzept V2 Abschnitt 4 und die Bausteine `ParameterSpace`, `Metric`, `Direction` und `TRAIN_FRACTION` aus WP02 bis WP04. Der Optimizer probiert jede Kombination eines Parameterrasters einer gespeicherten Builder-Version auf einem Asset und zeigt die besten fünf.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Ranking | Eine wählbare Kennzahl mit Richtung. Kandidaten ohne Wert stehen hinten; bei Gleichstand gilt die Kandidatennummer |
| Datenbasis | Wählbar: „Nur Train (erste 60 %, Holdout geschützt)“ oder „Gesamter Zeitraum (ohne Holdout-Schutz)“ |
| Strategie | Nur gespeicherte Versionen aus der Bibliothek |
| Suchbereich | Je Parameter einengbar (Min, Max, Schritt, an/aus) innerhalb des Rasters der Version |
| Grenze | Höchstens 5000 Kandidaten je Lauf |
| Parallelität | Mehrere Prozesse mit niedriger Priorität; Standard ist die Hälfte der logischen Kerne, höchstens 8. Auf dem Ryzen 7 3700X sind das 8 |
| Speicherung | Eine kompakte Zeile je Kandidat: Werte und Kennzahlen als JSON. Journal, Equity und CSV entstehen erst beim „Als Backtest öffnen“ |
| Ort | Untertab „Optimierung“ im Builder neben „Bearbeiten“; die Bibliothek bleibt Seitenleiste im Tab „Bearbeiten“ |

Abgeleitete Regeln, offen festgelegt:

- Der Train-Anteil sind die ersten 60 % der Tagesbars des gewählten Zeitraums, abgerundet, mindestens 2. Er endet 1 µs vor dem ersten Holdout-Bar; so fallen auch die 4h-Bars des letzten Train-Tages hinein und keine danach.
- Ohne „Bis“ endet der gesamte Zeitraum einen Tag nach dem letzten Tagesbar minus 1 µs. Ohne „Von“ beginnt er am ersten Tagesbar.
- Der Lauf speichert den wirksamen Zeitraum. „Als Backtest öffnen“ liest genau diese Bars, auch wenn später neue Daten dazukommen; der Holdout bleibt damit unberührt.
- Ein abgeschalteter Parameter behält seinen Standardwert. Ein Ja/Nein-Parameter kennt nur an/aus. Liegt der Standardwert außerhalb des eingeengten Rasters, wird das neue Minimum zum Standardwert.
- Ein Suchraum braucht mindestens 2 Kandidaten.
- Kennzahlen werden mit 12 signifikanten Stellen gespeichert, gerechnet wie in WP04 (`run_metrics`, risikofreier Zins 0). Ein Fehler eines Kandidaten wird an seiner Zeile gespeichert; der Lauf geht weiter.
- Läufe stehen in einer Warteschlange und laufen nacheinander. Ein Neustart des Servers markiert offene Läufe als fehlgeschlagen („Durch einen Neustart des Servers abgebrochen“); bereits gespeicherte Kandidaten bleiben lesbar.
- Die Anzahl der Worker lässt sich mit `TRP_OPTIMIZER_WORKERS` festlegen.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Schema v8 | `infrastructure/storage/schema.py`, `database.py` | Tabellen `optimizer_jobs` (Version, Asset, Datenbasis, wirksamer Zeitraum, Konfiguration, Status, Fortschritt) und `optimizer_candidates` (Schlüssel Lauf + Kandidat) |
| Speicherung | `infrastructure/storage/optimizations.py` | Lauf anlegen, lesen, auflisten; Kandidaten in Paketen von 25 mit Fortschritt in einer Transaktion; Abschluss; `interrupt_unfinished` |
| Domäne | `domain/research/grid.py` | `train_count`, `narrow`, `check_size`, `rank`, `MAX_CANDIDATES` |
| Worker | `application/grid_worker.py` | `Plan` mit Bars, Programmtext, Raum, Sizer und Kosten; je Prozess einmal übergeben; niedrige Priorität (Windows `BELOW_NORMAL`, sonst `nice`) |
| Anwendungsfall | `application/optimizer.py` | `GridRunner` (Hintergrund-Thread mit eigener Datenbankverbindung, Prozess-Pool, bei 1 Worker im selben Prozess) und `Optimizer` mit `check`, `start`, `jobs`, `job` (Top 5), `backtest` |
| Builder | `application/builder.py` | `build` nimmt optional Parameterwerte; `parameter_set` und `values_json` für Werte als JSON |
| Backtest | `application/research.py` | `parameter_values` für Builder-Läufe; `backtest_bars` und `build_costs` öffentlich, damit Suche und Einzellauf dieselben Bars und Kosten nutzen |
| API | `api/dto.py`, `api/app.py` | `POST /optimizations/check`, `POST /optimizations`, `GET /optimizations`, `GET /optimizations/{id}`, `POST /optimizations/{id}/candidates/{n}/backtest` |

Ein geöffneter Kandidat ist ein normaler Lauf mit Verknüpfung zur Bibliotheksversion. Sein Programmtext enthält die Werte des Kandidaten.

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Service | `services/optimizer.ts` | Aufrufe und Typen |
| Modell | `features/builder/optimizerModel.ts` | Kennzahlen mit deutschen Namen und Standardrichtung, Suchbereich aus der Version, Anfrage, Anzeige von Werten, Fortschritt und Fehlern |
| Tab | `features/builder/OptimizerPanel.tsx` | Strategie und Version (Standard: die geöffnete, unveränderte Version), Asset, Zeitraum, Datenbasis, Größe, Kosten, Kennzahl und Richtung, Suchbereich; „Kandidaten prüfen“ zeigt Anzahl, Zeitraum und Holdout-Beginn; Fortschritt mit Abfrage alle 1,5 s; Top 5 mit „Als Backtest öffnen“; frühere Läufe |
| Builder | `features/builder/BuilderPage.tsx`, `builder.css` | Untertabs „Bearbeiten“ und „Optimierung“ |

## Beispielstrategien

„Beispiele hinzufügen“ (Bibliothek und leerer Optimierungs-Tab, `POST /library/examples`, `application/examples.py`) legt drei Builder-Strategien an, sofern ihr Name noch frei ist:

| Strategie | Indikatoren und Ausstieg | Parameter | Kandidaten |
|---|---|---|---|
| Beispiel: SMA-Trendfolge | Kreuz zweier SMA, Stop als Abstand unter dem Schlusskurs | `schnell`, `langsam` (Ganzzahl), `stop_abstand` (Dezimal) | 140 |
| Beispiel: RSI-Rebound | RSI unter Einstieg, Ausstieg über Schwelle, Kursziel, fester Stop 10 % | `periode`, `einstieg`, `ausstieg`, `ziel` (für die Optimierung aus) | 75 |
| Beispiel: MACD mit Trendfilter | MACD über Signal, wahlweise nur über EMA, Trailing-Stop | `schnell`, `langsam`, `signal` (fest), `trend`, `trendfilter` (Ja/Nein), `trail` | 162 |

Sie sind Lernmaterial und keine Empfehlung.

## Eingaben ohne Browser-Popups

Speichern (Name, Notiz), Klonen (Name) und die Rückfragen „Vorlage laden“ und „Änderungen verwerfen“ laufen über Felder in der Seite. Die Vorschau in Cursor zeigt `window.prompt` und `window.confirm` nicht an.

## Laufzeit

Ein AAPL-Lauf über rund 11.500 Tagesbars braucht etwa 3 s. Mit 8 Workern ergibt das grob 0,4 s je Kandidat: 100 Kandidaten in unter einer Minute, 5000 Kandidaten in rund einer halben Stunde. Die Messung mit echten Daten im Pool steht noch aus.

## Bewusst später

- Abbrechen eines laufenden Optimierungslaufs, Löschen alter Läufe.
- Mehrere Kennzahlen, Nebenbedingungen und Holdout-Prüfung der Top 5 (WP10 und folgende).

## Tests

- `backend/tests/unit/test_grid.py`, 15 Tests: Train-Anteil, Einengen auf dem Raster, Standardwert, abgeschaltete Parameter, abgelehnte Bereiche, Grenze 5000, Ranking in beide Richtungen mit fehlenden Werten.
- `backend/tests/integration/test_optimizer_api.py`, 6 Tests: Vorschau mit Train- und Gesamtzeitraum, abgelehnte Bereiche und Grenze, Lauf mit Top 5 und „Als Backtest öffnen“ mit gleichem Nettogewinn, Minimieren, zwei Worker-Prozesse mit gleichem Ergebnis wie im selben Prozess, Neustart markiert offene Läufe.
- `backend/tests/integration/test_storage.py`: Migrationen enden bei Version 8; neuer Test v7 → v8.
- `frontend/src/features/builder/optimizerModel.test.ts`, 4 Tests.
- Gesamt: Backend 298 passed, Frontend 36 passed, Build erfolgreich.

