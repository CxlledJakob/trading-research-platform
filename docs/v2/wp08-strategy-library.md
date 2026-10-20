# V2 · WP08 Strategy Library und Versionierung

Stand: 20.10.2026. Grundlage: Masterplan V2 („Library, Versions, Clone/New Version“), Fachkonzept V2 Abschnitt 3 und das Domänenobjekt `StrategyVersion` aus WP02. Die Bibliothek speichert Builder-Strategien mit unveränderlichen Versionen; die Oberfläche ist eine aufklappbare Seitenleiste im Builder.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Python-Strategien | Nur lesend gelistet (Name, Beschreibung, Parameter). Ihre Version folgt dem Code; Klonen und neue Versionen gibt es nur für Builder-Strategien |
| Läufe und Versionen | Ein Lauf aus einer gespeicherten, unveränderten Version merkt sich Strategie und Versionsnummer. Ein ungespeicherter oder geänderter Entwurf läuft weiter mit Programmtext und ohne Versionsbezug |
| Aufräumen | Archivieren blendet aus und lässt sich rückgängig machen. Versionen und Läufe bleiben |
| Ort | Aufklappbare Seitenleiste im Builder |
| Version ohne Änderung | Wird abgelehnt: „no change against version N“ |

Abgeleitete Regeln, offen festgelegt:

- Gespeichert wird nur ein gültiges Programm. Die Prüfung ist dieselbe wie bei „Prüfen“.
- Eine archivierte Strategie nimmt keine neue Version an; erst wiederherstellen. Klonen und Testläufe gehen weiter, damit alte Läufe nachvollziehbar bleiben.
- Klonen startet eine neue Strategie mit v1 und der Notiz „Kopie von <Name> v<n>“. Die Seitenleiste klont die neueste Version.
- Der Name gehört zur Strategie, die Notiz zur Version. Namen müssen nicht eindeutig sein; die `strategy_id` unterscheidet.
- „Unverändert“ heißt: gleicher kanonischer Programmtext und gleiche Parameterdefinitionen als Text.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Schema v7 | `infrastructure/storage/schema.py`, `database.py` | Tabellen `strategies` und `strategy_versions` (Schlüssel `strategy_id` + `version`), Spalten `backtest_runs.library_strategy_id` und `library_version`. Die Migration läuft jetzt über eine geordnete Blockliste: jeder Block nennt die Version, mit der er kam |
| Speicherung | `infrastructure/storage/strategies.py` | `create` legt Strategie und v1 in einer Transaktion an; `add_version` hängt nur die nächste Nummer an; keine Methode schreibt eine Version um |
| Anwendungsfall | `application/library.py` | `overview`, `get`, `create`, `add_version`, `clone`, `set_archived`, `program`. Baut je Version eine `StrategyVersion` (WP02) zur Prüfung |
| Builder | `application/builder.py` | `space()`, `parameter_text()` und `parameter_inputs()` für die gespeicherten Parameterdefinitionen |
| Backtest | `application/research.py` | `library_strategy_id` + `library_version` statt Programm; beide oder keins. Der Lauf trägt weiterhin den Programmtext |
| API | `api/dto.py`, `api/app.py` | `GET /library?archived=`, `POST /library`, `GET /library/{id}`, `POST /library/{id}/versions`, `/clone`, `/archive`, `/restore`. `RunSummaryResponse` mit `library_strategy_id` und `library_version` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Service | `services/library.ts` | Aufrufe der Bibliothek |
| Modell | `features/builder/builderModel.ts` | `Origin` (Strategie, Version, geändert), im `localStorage` neben dem Entwurf; `draftFromVersion`, `originLabel`; der Testlauf nennt die Version nur bei unverändertem Entwurf |
| Seitenleiste | `features/builder/LibraryPanel.tsx` | Strategien mit neuester Version, aufklappbare Versionsliste mit Notiz und „Öffnen“, Klonen, Archivieren, Wiederherstellen, „Archivierte zeigen“, Python-Strategien nur lesend |
| Builder | `features/builder/BuilderPage.tsx`, `builder.css` | Kopfzeile zeigt Herkunft und „geändert“; „Als neue Strategie speichern“, „Als v<n+1> speichern“; Umschalter für die Seitenleiste |
| Backtesting | `features/backtest/BacktestPage.tsx` | Verknüpfte Läufe heißen „<Name> v<n>“ |

Ein importierter Entwurf und die Vorlage haben keine Herkunft. Öffnen einer Version bei geändertem Entwurf fragt nach.

## Festgehaltene Entscheidungen für später

- Script-Strategien als „eine Python-Datei = eine Strategie“ mit automatischem Formular im Backtesting: später. Bis dahin wird eine neue Python-Strategie wie in V1 registriert.
- Optische Umstellung: ein Design-Fundament (Farben, Typografie, Abstände, gemeinsame Bausteine) vor den UI-Paketen ab WP22; Navigation, Seitenaufbau und Feinschliff mit WP30.
- Erzeugen einer Strategie aus einem Paper (PDF) steht im V4+-Backlog als „AI Strategy Generation“.

## Bewusst später

- Umbenennen einer Strategie und Vergleich zweier Versionen.
- Versionen und Experimente verknüpfen (WP17).

## Tests

- `backend/tests/integration/test_library_api.py`, 6 Tests: Python-Strategien nur lesend, Versionen hängen an und bleiben fest, „keine Änderung“, ungültige Programme und leere Namen abgelehnt, Klonen, Archivieren und Wiederherstellen, Lauf aus gespeicherter Version mit Verknüpfung sowie abgelehnte Mischformen.
- `backend/tests/integration/test_storage.py`: Migrationen enden bei Version 7; neuer Test v6 → v7.
- `frontend/src/features/builder/builderModel.test.ts`: 3 neue Tests (Herkunft, Version als Entwurf, Lauf mit Versionsbezug).
- Gesamt: Backend 275 passed, Frontend 32 passed, Build erfolgreich.
