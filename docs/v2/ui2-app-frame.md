# V2 · UI2 App-Rahmen und Navigation

Stand: 31.10.2026. Zweites Paket der neuen Reihenfolge aus `wp00-baseline.md`, Abschnitt 7. Übernimmt WP30 „Workspaces/Navigation: reduce navigation bloat, no free UI builder“.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Layout | Pillen-Leiste oben wie Vorschau B, als schwebende Milchglas-Leiste. Beim Überfahren öffnet ein Menü mit Unterseiten und später Vorauswahlen und Filtern |
| Bereiche | Dashboard, Watchlist, Chart, Strategie-Builder, Portfolio, Alerts, Einstellungen |
| Unterseiten | Strategie-Builder: Bearbeiten, Backtest, Optimierung, Experimente. Portfolio: Portfolio, Paper Trading. Einstellungen: Allgemein, Datenupdate, Datenqualität |
| Workspace | Umschalter Research / FinVault oben links. FinVault zeigt Dashboard, Watchlist und Chart mit denselben Daten |
| Seitenkopf | jede Seite hat denselben Kopf: Bereich, Titel, Untertitel, Aktionen rechts, Tabs der Unterseiten |
| Status | API-Status als Punkt und das letzte Datenupdate kompakt oben rechts. Ein Klick führt zum Datenupdate |
| Nicht in UI2 | Befehlspalette (Strg+K) und eine eigene Mobil-Ansicht |

Abgeleitete Regeln:

- Die Navigation liegt als Daten in `app/navigation.ts`. Ein Test stellt sicher, dass jede Route genau einmal erreichbar ist.
- Ein Menü öffnet bei Hover und bei Tastaturfokus. Nach einem Mausklick schließt es wieder.
- Ein Bereich ohne Unterseiten bekommt kein Menü. Ausnahme Chart: dort stehen die fünf zuletzt geöffneten Titel als erste Vorauswahl.
- Im Workspace FinVault führt eine Research-Adresse zurück zum Dashboard. Die Wahl bleibt im Browser gespeichert (`trp.workspace`).
- Der Modus-Umschalter System/Hell/Dunkel liegt unter Einstellungen > Allgemein. Oben rechts wechselt ein Knopf direkt zwischen Hell und Dunkel.
- Unter 1500 px Breite fällt der Name neben dem Logo weg. Unter 1300 px rückt die Navigation in eine zweite Zeile.

## Routen

| Pfad | Seite | Bereich |
|---|---|---|
| `/` | Dashboard | Dashboard |
| `/watchlist` | Watchlist | Watchlist |
| `/chart` | Chart, Titel über `?asset=` | Chart |
| `/builder` | Bearbeiten | Strategie-Builder |
| `/backtesting` | Backtest | Strategie-Builder |
| `/optimization` | Optimierung | Strategie-Builder |
| `/experiments` | Experimente | Strategie-Builder |
| `/portfolio` | Portfolio | Portfolio |
| `/paper` | Paper Trading | Portfolio |
| `/alerts` | Alerts | Alerts |
| `/settings` | Allgemein | Einstellungen |
| `/settings/data-update` | Datenupdate | Einstellungen |
| `/settings/data-health` | Datenqualität | Einstellungen |

Die bisherigen Pfade bleiben gültig. Neu sind `/optimization`, `/experiments` und die beiden Unterseiten der Einstellungen. Die Tabs im Builder entfallen. Die Optimierung liest die im Builder geöffnete Version wie bisher aus dem Browser.

## V2-Themen zu Oberfläche, Watchlist und Chart

Aus `docs/source/01`, `03` und `05`:

| Thema | Paket | Stand |
|---|---|---|
| Navigation entschlacken, kein freier UI-Builder | UI2 (WP30) | umgesetzt |
| Workspaces | UI2 (WP30) | Workspace ist Research oder FinVault |
| Asset-Name und Symbol im Chart | WP25 | im Seitenkopf des Charts umgesetzt |
| Watchlist: Taxonomie (Typ, Börse, Land, Sektor, Branche), eigene Labels, Sammlungen, Gruppierung nach Typ, Filter mit UND/ODER/NICHT, Sparklines mit Zeitrahmen, Tabellen-Fächer oder Karten | WP22 | Kacheln, Heatmap, Taxonomie, Sammlungen und eigene Labels umgesetzt. Filter und gespeicherte Ansichten folgen im Menü der Watchlist |
| Calculated Columns: Titel, Eingaben, Ausdruck, Ausgabetypen | WP23 | offen |
| Chart: Fadenkreuz, Vollbild, Autoscale, Log- und Prozentskala, Indikatoren, Trades, SL/TP, gespeicherte Layouts, PNG, Daten- und Konfig-Export. Ohne Zeichenwerkzeuge, News und Multi-Chart-Sync | WP25 | offen, kommt nach WP23 und vor FV1 |
| Backtest-Ansicht, Research Cockpit | WP26, WP29 | in der Research-Reihe |

## Dateien

| Datei | Inhalt |
|---|---|
| `frontend/src/app/navigation.ts` | Bereiche, Unterseiten, Workspace-Filter |
| `frontend/src/app/workspace.ts` | Workspace-Wahl und Speicherung |
| `frontend/src/app/recent.ts` | zuletzt geöffnete Charts |
| `frontend/src/app/routes.tsx` | alle Routen in Navigationsreihenfolge |
| `frontend/src/app/shell.css` | Leiste, Menüs, Status, Seitenkopf, Tabs |
| `frontend/src/components/AppShell.tsx` | Leiste mit Logo, Workspace, Navigation, Status und Modusknopf |
| `frontend/src/components/PageHeader.tsx` | einheitlicher Seitenkopf |
| `frontend/src/components/HeaderStatus.tsx` | API-Status und letztes Datenupdate, ersetzt `ApiStatus.tsx` |
| `frontend/src/features/builder/OptimizationPage.tsx`, `ExperimentsPage.tsx`, `ExperimentList.tsx`, `optimizerFormat.ts` | Optimierung und Experimente als eigene Seiten |
| `frontend/src/features/settings/SettingsPage.tsx`, `DataUpdatePage.tsx`, `DataHealthPage.tsx`, `errors.ts` | Einstellungen in drei Seiten |
| `frontend/src/features/chart/ChartPage.tsx`, `chartData.ts` | Auswahl über die Adresse, letzte Charts |
| übrige Seiten | Seitenkopf statt eigener Überschrift |
| `backend/app/application/overview.py`, `backend/app/api/dto.py` | `/settings` liefert `last_update` |

## Tests

| Bereich | Ergebnis |
|---|---|
| `npm test -- --run` | 55 passed (48 bisher, 7 neu für Navigation, Workspace, letzte Charts, Chartwahl und Status) |
| `npm run build` | erfolgreich, nur der bekannte Hinweis zur Chunk-Größe |
| `uv run pytest -q` | 366 passed, der Settings-Test prüft `last_update` |
| Browser | Menüs, Tabs, Experimente bearbeiten, Einstellungen, Modus, FinVault-Umschalter und Sperre, letzte Charts, Umbruch bei schmaler Breite |
