# V2 · WP07 Strategy Builder UI

Stand: 20.10.2026. Neue Seite „Strategie-Builder“ (`/builder`). Grundlage: Fachkonzept V2 Abschnitt 3 und Technisches Gesamtkonzept V2 Abschnitt 6. Der Builder baut ein IR-Programm aus WP06. Jede Regel prüft das Backend; die Seite zeigt nur Bausteine, Pfade und Meldungen.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Testlauf | Prüfen und echten Backtest starten. Der Lauf erscheint in der normalen Liste und speichert den Programmtext |
| Entwurf | Bleibt im `localStorage` des Browsers; Export und Import als JSON-Datei |
| Werte-Eingabe | Strukturierte Dropdowns: Preis, Volumen, Indikator, Parameter, Zahl, Rechnung als verschachtelter Block |
| Ort | Eigene Seite mit Ablauf-Editor, Parameterliste, Problemmeldungen und kompaktem Testlauf. Das Ergebnis öffnet die Backtesting-Seite |

Abgeleitete Regeln, offen festgelegt:

- Ein Testlauf nutzt die Standardwerte der Parameter. Andere Werte gehören zur Optimierung (WP09 ff.).
- Die Größe kommt aus einem Lauf-Sizer (WP04) ohne eigenen Stop. Bei „Risiko“ stammt der Stop aus dem Stop-Loss des Programms. Ein Sizing-Stop im Builder-Request wird mit 422 abgelehnt.
- Schutzfelder des Laufs (`protection_*`, `strategy_period`) bleiben leer; der Schutz steht im Programm.
- `strategy_name` ist `builder`, `strategy_version` ist `ir1-<hash>` aus WP06.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Schema v6 | `infrastructure/storage/schema.py`, `database.py` | Neue Spalte `backtest_runs.strategy_source TEXT`. Jede ältere Version (0 bis 5) erhält sie bei der Migration; V1-Läufe behalten `NULL` |
| Speicherung | `infrastructure/storage/runs.py` | `RunSummary.strategy_source`: kanonisches JSON `{"parameters":{…},"program":{…}}` mit den Werten, mit denen der Lauf lief |
| Anwendungsfall | `application/builder.py` | `check()` liefert kanonischen Text und alle Probleme mit Pfad (`program` bei Formfehlern, `parameters[i]` bei Parameterfehlern, sonst die IR-Pfade). `build()` erzeugt die `IrStrategy`. `catalog()` listet Preisfelder, Indikatoren mit Argumenten und Standardwerten sowie Operatoren. `builder_sizer()` baut den Lauf-Sizer |
| Backtest | `application/research.py` | `BacktestInput.program` und `builder_parameters`. Der Builder-Zweig übergibt `sizer=` an die Engine; V1-Strategien laufen unverändert und lehnen ein Programm ab |
| API | `api/dto.py`, `api/app.py` | `GET /builder/catalog`, `POST /builder/check` (`valid`, `text`, `problems`). `POST /backtests` akzeptiert `strategy: "builder"` mit `program` und `builder_parameters`. `RunSummaryResponse.strategy_source` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Service | `services/builder.ts` | IR-Typen spiegeln den Codec; `getCatalog`, `checkProgram` |
| Modell | `features/builder/builderModel.ts` | Vorlage, Vorgaben je Baustein, Pfad-Hilfen für Probleme, Entwurf in `localStorage`, Export/Import, Request-Body des Testlaufs |
| Seite | `features/builder/BuilderPage.tsx`, `builder.css` | Vertikaler Ablauf aus Karten (Wenn mit Dann/Sonst, Kaufen, Teilverkauf, Schließen, Stop-Loss, Take-Profit), verschieben und entfernen, rekursive Bedingungen und Werte. Probleme erscheinen am Knoten und als Liste mit Pfad |
| Backtesting | `features/backtest/BacktestPage.tsx` | `?run=<id>` öffnet einen Lauf; Label „Builder“; das Programm des Laufs ist aufklappbar |
| Navigation | `app/routes.tsx` | Eintrag „Strategie-Builder“ nach „Backtesting“ |

Problemmeldungen kommen in der Sprache des Validators (Englisch), wie die übrigen API-Meldungen aus V1.

## Bewusst später

- Speichern von Strategien und Versionen im Backend (WP08); bis dahin trägt jeder Lauf seinen Programmtext.
- Testlauf mit anderen Parameterwerten als den Standards.
- Drag-and-drop im Ablauf; heute verschieben Pfeile.

## Tests

- `backend/tests/integration/test_builder_api.py`, 7 Tests: Katalog, Prüfung mit kanonischem Text, Problempfade für Form-, Parameter- und IR-Fehler, gespeicherter Builder-Lauf mit Programmtext, abgelehnte Requests (Sizing-Stop, unbekannter Parameter, fehlendes Programm, V1-Strategie mit Programm), V1-Lauf ohne Programmtext.
- `backend/tests/integration/test_storage.py`: Migrationen enden bei Version 6; neuer Test v5 → v6.
- `frontend/src/features/builder/builderModel.test.ts`, 8 Tests; `routes.test.ts` mit dem neuen Eintrag.
- Gesamt: Backend 268 passed, Frontend 29 passed, Build erfolgreich.
