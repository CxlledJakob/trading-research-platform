# V2 · UI3 Seiten im neuen Design

Stand: 31.10.2026. Drittes Paket der neuen Reihenfolge aus `wp00-baseline.md`, Abschnitt 7. Alle Seiten nutzen jetzt die Grundbausteine aus UI1. Funktionen, Daten und API bleiben gleich.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Vorbild | Vorschau B: Kennzahlen als Karten, die erste mit Verlauf. Inhalte in Glas-Karten mit Kopfzeile aus Titel und Aktionen |
| Zahlen | rechtsbündig mit gleich breiten Ziffern. Gewinn grün, Verlust rot |
| Status | als Chip: in Ordnung grün, Hinweis gelb, Fehler rot, neutral grau |
| Tabellen | randlos in der Karte (`ui-panel-flush`). Breite Tabellen scrollen in ihrer Karte, die Seite bleibt fest |
| Formulare | Felder mit einheitlicher Höhe, runde Knöpfe, Absenden im Verlauf Blau-Pink |
| Builder | behält seine kompakte Dichte. Werkzeugleiste, Bibliothek, Ablauf, Seitenspalte und Dialoge werden Glas-Karten |

Abgeleitete Regeln:

- Grundstile für Überschriften, Knöpfe, Felder, Tabellen und Links liegen in `design/base.css` unter `:where(.page)`. Sie haben damit keine Spezifität, und jede Seiten-CSS überschreibt sie.
- Seiten-CSS enthält nur noch Layout und Besonderheiten. Doppelte Feld- und Tabellenstile sind entfernt.
- Die Watchlist liegt in einer deckenden Karte, damit fixierte Kopfzeile und erste Spalte beim Scrollen lesbar bleiben.
- Links im Kartenkopf erscheinen nur, wenn das Ziel im aktuellen Workspace erlaubt ist.

## Seiten

| Seite | Aufbau |
|---|---|
| Dashboard | Kennzahlen Portfolio, Paper Trading, Assets. Karten Relevante Assets, Letzte Backtests, Alerts. Symbol führt zum Chart |
| Watchlist | Tabelle in deckender Karte mit eigenem Scrollbereich |
| Chart | Karte mit Auswahl und Import, Karte mit Legende und Chart |
| Bearbeiten | Werkzeugleiste, Bibliothek, Ablauf und Seitenspalte als Karten |
| Backtest | Karten „Lauf einrichten“ und „Gespeicherte Läufe“. Ergebnis als Kennzahlen Gewinn, Endkapital, Max. Drawdown, Trades, danach Karten Lauf (mit CSV-Links), Equity, Chart, Journal |
| Optimierung | jede Formulargruppe, das Ergebnis, der Suchraum und die früheren Läufe als Karte |
| Experimente | Liste als Karte |
| Portfolio, Paper Trading | Kennzahlen Guthaben, Gesamtwert, Positionen. Karten Positionen, Trade, Euro-Kurse, Trades |
| Alerts | Karte Neue Regel, daneben Regeln (Status als Chip, „Prüfen“ im Kopf) und Auslösungen |
| Allgemein | Karten Darstellung, Provider (Schlüssel als Chip), Kostenprofile |
| Datenupdate | Kennzahlen Letztes Update, Aktualisiert, Fehlgeschlagen, Übersprungen. Karte Fehler |
| Datenqualität | Kennzahlen Fehler, Hinweise, In Ordnung. Karte Serien mit Status-Chip |

## Dateien

| Datei | Inhalt |
|---|---|
| `frontend/src/design/base.css` | Grundstile der Seiten |
| `frontend/src/design/components.css` | Karte mit Kopf, Kennzahl, Raster, Formularzeile, leere Zustände |
| `frontend/src/design/Panel.tsx` | `Panel` und `Kpi` |
| `frontend/src/main.tsx` | lädt `base.css` |
| `frontend/src/features/*/` | Seiten auf die Bausteine umgestellt, Seiten-CSS bereinigt |

## Tests

| Bereich | Ergebnis |
|---|---|
| `npm test -- --run` | 55 passed |
| `npm run build` | erfolgreich, nur der bekannte Hinweis zur Chunk-Größe |
| `uv run pytest -q` | nicht nötig, Backend unverändert |
| Browser | alle Seiten hell, Dashboard und Watchlist dunkel. Lauf wählen im Backtest, Bedingung hinzufügen in Alerts, Tab-Wechsel im Portfolio, Optimierung öffnen, Experiment auswählen, Sortieren und Scrollen in der Watchlist |
