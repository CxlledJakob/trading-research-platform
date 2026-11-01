# V2 · WP22 Watchlist 2.0

Stand: 01.11.2026. Viertes Paket der Reihenfolge aus `wp00-baseline.md`, Abschnitt 7. WP22 kommt in drei Schritten mit je einem Commit:

1. Taxonomie, Gruppen, Kacheln, Sparklines, Kennzahlen und die Seite Heatmap. Umgesetzt, dieses Dokument.
2. Sammlungen und eigene Labels. Umgesetzt, dieses Dokument.
3. Filter mit UND, ODER, NICHT und gespeicherte Ansichten im Menü Watchlist.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Vorbild | Entwurf D überarbeitet: Kachelraster über die volle Breite, Fokus-Karte rechts nur bei Auswahl |
| Auswahl | Klick auf eine Kachel öffnet die Fokus-Karte (Raster `1.6fr / 380px`, Karte fixiert). ✕, Esc oder ein zweiter Klick auf dieselbe Kachel schließt sie |
| Heatmap | eigene Seite `/watchlist/heatmap`, erreichbar über das Menü Watchlist und die Tabs der Seite |
| Gruppen | Typ, Börse, Land, Sektor. Kopf mit Anzahl und „Ø x % in Zeitraum“. Gruppen ohne Wert („Ohne Sektor“) stehen zuletzt |
| Zeiträume | 5T, 1M, 3M, 6M, 1J, 3J. In der Leiste stehen anfangs 5T, 1M, 3M, 1J, 3J. Das Zahnrad wählt die Zeiträume der Leiste und die Felder der Kachel |
| Voreinstellungen | Trade setzt 1M, Invest setzt 1J |
| Sparklines | 1M bis 3J aus Tageskerzen, 5T aus 4H-Kerzen, sonst aus Tageskerzen. Höchstens 120 Punkte |
| Performance | 1W, 1M, 3M, YTD, 1J. Bezug ist der letzte Schluss am oder vor dem Stichtag, YTD der letzte Schluss vor dem 1. Januar (UTC) |
| Auto-Labels | Auf- oder Abwärtstrend, über oder unter SMA 200, Golden oder Death Cross in den letzten 10 Kerzen, RSI über 70 oder unter 30 (Warnfarbe) |
| Taxonomie | Startwerte für 78 Symbole, je Asset einmal angewendet. Vorhandene Werte bleiben. STOXX50 hat das Land EU |
| Bearbeiten | in der Fokus-Karte über `PUT /assets/{id}/taxonomy`. Das Land braucht zwei Buchstaben |
| Farben | Gewinn grün, Verlust rot, RSI-Extreme gelb. Eigene Labels: Blau, Pink, Gelb, Violett, Grau |
| Sammlungen | Umschalten in der Werkzeugleiste, auf Watchlist und Heatmap gleich. „Alle Titel“ ist der Ausgang und selbst keine Sammlung. Ein Titel kann in mehreren Sammlungen liegen. Anlegen, umbenennen und löschen im Menü, Zugehörigkeit in der Fokus-Karte |
| Eigene Labels | Name und eine der fünf Farben, eindeutig ohne Rücksicht auf Großschreibung. Chip auf der Kachel und in der Fokus-Karte, getrennt von den Auto-Labels. × nimmt das Label nur von diesem Titel, „löschen“ entfernt es überall |

Abgeleitete Regeln:

- Kennzahlen, Labels und Sparklines rechnet das Backend. Das Frontend bildet nur den Gruppen-Durchschnitt als Anzeige.
- Der Watchlist-Cache speichert Kennzahlen und Sparklines mit Version 2. Einträge der Version 1 werden beim nächsten Aufruf neu gerechnet.
- Ansicht (Zeitraum, Leiste, Gruppe, Felder) liegt im Browser unter `trp.watchlist`.

## API

| Aufruf | Inhalt |
|---|---|
| `GET /watchlist?range=1m` | bisherige Felder plus Typ, Land, Börse, Sektor, Branche, Abstand zur SMA 200, Performance, Labels und Sparkline des Zeitraums. Unbekannter Zeitraum ergibt 422 |
| `PUT /assets/{asset_id}/taxonomy` | setzt Land, Börse, Sektor und Branche. Leere Werte werden gelöscht. Unbekanntes Asset 404, ungültige Werte 422 |
| `POST /watch-labels`, `PUT /watch-labels/{id}`, `DELETE /watch-labels/{id}` | eigenes Label mit Name und Farbe. Der Name ist eindeutig. Löschen nimmt es von allen Titeln |
| `PUT /assets/{asset_id}/labels` | ersetzt die Labels eines Titels. Unbekanntes Label ergibt 422 |
| `POST /collections`, `PUT /collections/{id}`, `DELETE /collections/{id}` | Sammlung mit Namen. Löschen lässt die Titel stehen |
| `PUT /assets/{asset_id}/collections` | ersetzt die Sammlungen eines Titels |

Schema-Version 17. Version 16 merkt mit `assets.taxonomy_seeded`, ob die Startwerte angewendet sind. Version 17 speichert Labels, Sammlungen und ihre Zugehörigkeit.

## Dateien

| Datei | Inhalt |
|---|---|
| `backend/app/domain/assets/taxonomy.py` | Startwerte der Taxonomie |
| `backend/app/domain/watchlist/insights.py` | Performance, Abstand SMA 200, Auto-Labels, Sparklines |
| `backend/app/domain/watchlist/marks.py`, `backend/app/infrastructure/storage/marks.py` | eigene Labels und Sammlungen |
| `backend/app/infrastructure/storage/taxonomy.py` | wendet die Startwerte einmal je Asset an |
| `backend/app/infrastructure/storage/schema.py`, `database.py`, `assets.py`, `store.py`, `bars.py` | Schema 16, Merker, Zeitstempel der Schlusskurse |
| `backend/app/application/watchlist_cache.py`, `research.py` | Cache Version 2, `watchlist_board`, `update_taxonomy` |
| `backend/app/api/dto.py`, `app.py` | Antworten, `range`, Taxonomie-Endpunkt |
| `frontend/src/features/watchlist/boardView.ts` | Gruppen, Zeiträume, Voreinstellungen, Farben, Ansicht |
| `frontend/src/features/watchlist/useWatchBoard.ts` | Laden, Suche, Auswahl, Ansicht speichern |
| `frontend/src/features/watchlist/BoardParts.tsx`, `WatchToolbar.tsx`, `FocusCard.tsx` | Kacheln, Werkzeugleiste mit Zahnrad, Fokus-Karte |
| `frontend/src/features/watchlist/WatchlistPage.tsx`, `HeatmapPage.tsx`, `watchlist.css` | beide Seiten |
| `frontend/src/app/navigation.ts`, `routes.tsx` | Menü Watchlist mit Watchlist und Heatmap |

## Daten

| Befund | Wirkung |
|---|---|
| 79 Assets, alle mit Taxonomie | Gruppen ohne Lücken außer DEMO |
| 4H-Kerzen nur für BTC, ETH, SOL, DOGE und DEMO | die übrigen zeigen 5T aus Tageskerzen, die Fokus-Karte nennt die Quelle |
| BAYN und CBK ohne Kerzen | Kachel ohne Kurs und Sparkline |
| erster Aufruf nach Änderung rund 7,5 s, danach rund 0,1 s | Cache wirkt |

## Tests

| Bereich | Ergebnis |
|---|---|
| `uv run pytest -q` | 384 passed |
| `uv run ruff check app tests`, `ruff format --check` | ohne Befund |
| `npx vitest run` | 65 passed |
| `npm run build` | erfolgreich, nur der bekannte Hinweis zur Chunk-Größe |
| Browser | Schritt 1: Watchlist hell, Heatmap dunkel, Fokus-Karte, Suche, Gruppen, Presets, Zahnrad, Taxonomie. Schritt 2: Sammlung anlegen, leere Sammlung zeigt den Hinweis |
