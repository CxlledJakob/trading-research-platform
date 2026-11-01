# V2 · WP00 Baseline und V1-Freeze

Stand: 20.10.2026. Grundlage sind die V2-Dokumente unter `docs/source/` (Version 3.0 vom 19.10.2026). Der vollständige V1-Bericht steht in `docs/v1-stand.md`.

## 1. Freeze

| Punkt | Stand |
|---|---|
| V1-Commit | `f4c7763` |
| Tag | `v1.0.0` (annotiert, gepusht) |
| `main` | per Fast-Forward auf `f4c7763`, damit enthält `main` die Commits von PR #1 |
| V2-Branch | `cursor/v2-wp00-baseline`, abgezweigt von `main` |
| Ausführungspolitik | `next_open_stop_price_v1` |
| SQLite-Schema | Version 5 |

V2 ändert das Schema nur additiv. V1-Code bleibt erreichbar über `git checkout v1.0.0`.

## 2. Testbasis

| Bereich | Ergebnis am 20.10.2026 |
|---|---|
| Backend `uv run pytest -q` | 165 passed (161 aus V1, 4 neu in WP00) |
| Ruff format und check | sauber |
| Frontend `npm test -- --run` | 21 passed |
| Frontend `npm run build` | erfolgreich |

### Golden-Tests der V1-Engine

`backend/tests/regression/test_v1_golden_fills.py` hält jeden Fill dreier Läufe fest: Rolle, Zeitpunkt, Referenzpreis, Fill-Preis, Menge, Gebühr. Dazu kommen Endstand des Kontos, Kennzahlen, Intrabar-Auflösung und Ablehnungen. Die erwarteten Werte stehen in `backend/tests/regression/golden/v1_fills.json` und stammen aus dem Code von `v1.0.0`.

| Szenario | Prüft |
|---|---|
| `sma_cross_account_percent` | Einstieg und Ausstieg am nächsten Open, Kontoprozent mit Compounding, Kosten mit Minimum, Maximum, Spread und Slippage |
| `swing_risk_stop_target_trail` | Risikoprozent, Stop, Ziel, Trailing, 4H-Auflösung ab Tag 80 und Daily davor, Schlussverkauf |
| `ladder_pyramid_partial_target` | Pyramiding, nachträglich gesetzter Schutz, Ziel mit Teilmenge, Teilausstieg, Einstieg mit festem Betrag |

Die Serie entsteht aus einem ganzzahligen Generator ohne Fließkomma. Ein zusätzlicher Test prüft, dass alle Fill-Rollen außer `trailing` vorkommen. `trailing` ist in V1 definiert, wird von der Engine aber nicht vergeben: ein nachgezogener Stop füllt als `stop`.

Diese Tests sind die Abnahme für WP03 und WP04. Eine Abweichung ist eine Semantikänderung und braucht eine ausdrückliche Entscheidung. Die JSON-Datei wird nicht neu erzeugt, um einen Test grün zu machen.

## 3. Known Issues aus V1

Quelle: Master Context V2, Abschnitt „V1 Baseline“, und Asset-Spezifikation V2, Abschnitt 9.

| Problem | Umgang in V2 | WP |
|---|---|---|
| BAYN und CBK Daily scheitern an „high must cover open and close“ | Validierung bleibt streng. Status ERROR in Data Health | 20 |
| 13 Assets ohne 4H-Mapping (BAYN, CAC40, DJI, EVD, FTSE100, HSI, NDX, NIKKEI225, RENK, RUT, SIE, SPX, STOXX50) | Capability Gap, Status NOT_AVAILABLE | 21 |
| Twelve Data lehnt 4H für ADA, BNB, XRP ab (404) | explizit als Provider-Ablehnung führen | 21 |
| Globaler Request-Lock serialisiert alle Requests | bleibt für normale Requests. Lange Läufe werden Jobs | 09, 31 |
| Alerts werden per Button ausgewertet | Alerts 2.0 | 28 |
| Watchlist ist eine breite Tabelle aller Assets | Watchlist 2.0 | 22 |
| Asset-Namen sind gleich den Symbolen | echte Namen im V2-Universum | 18 |
| Laufzeit: Decimal, Kopie der Kerzenhistorie je Kerze, SMA wird je Kerze neu berechnet | Optimierung ohne Semantikänderung, gesichert durch die Golden-Tests | 03, 33 |

## 4. Entscheidungen vom 20.10.2026

| Nr. | Frage | Entscheidung |
|---|---|---|
| B1 | V1-Freeze in Git | PR #1 nach `main`, Tag `v1.0.0`, V2 auf neuem Branch |
| B2 | Quelldokumente | Umbenennungen übernommen, Index in `docs/source/README.md`, Markdown-Abschriften der V2-Word-Dateien. Die Word-Datei ist maßgeblich |
| I1 | Lange Jobs | minimaler Job-Runner (job_id, Status, Fortschritt, gespeichertes Ergebnis) kommt mit WP09. WP31 ergänzt Abbruch und Oberfläche |
| I2 | Signal-Timeframe | Daily-Signal bleibt die einzige Backtest-Semantik, 4H bleibt Intrabar. 1H und kleiner dienen Daten, Chart und Replay. Zusätzlich: für drei ausgewählte Titel Daten bis 5 Minuten, eingespielt über CSV-Import |
| I3 | SELL | V2 bleibt long-only. SELL reduziert oder schließt eine Long-Position |
| I4 | Universum | Vorschlag nach Datenqualität in WP18, Bestätigung durch den Nutzer. Übrige Assets bleiben mit `research_enabled = false` erhalten |
| I5 | Deep Research Index-Intraday | Suche nach einer belastbaren kostenlosen Quelle für Daten bis 5 Minuten, zum Beispiel ein Export aus MetaTrader 5 |

## 5. Offene Punkte

Diese Punkte werden zu Beginn des jeweiligen WP geklärt.

| WP | Punkt | Vorschlag |
|---|---|---|
| 19 | Welche drei Titel bekommen Daten bis 5 Minuten? | die Deep Assets: Nasdaq-100, Bitcoin, S&P 500 |
| 19 | Zeitzone eines MetaTrader-5-Exports | MT5 exportiert in Serverzeit des Brokers, oft UTC+2 oder UTC+3 mit Sommerzeit. Der Import verlangt eine angegebene Zeitzone und speichert UTC |
| 19 | Herkunft im Datenkontext | CSV-Serien bekommen eine eigene Quelle, zum Beispiel `csv:mt5:<broker>`, damit kein stiller Providerwechsel entsteht |
| 10 | TPE selbst bauen oder Optuna nutzen | Optuna mit festem Seed |
| 12 | Aufteilung 60/20/20 | chronologisch nach Daily-Kerzen. Indikatoren dürfen frühere Kerzen als Warmup lesen, Trades entstehen nur im Abschnitt |
| 16 | Methode des Edge-Tests | offen. Möglicher Stoff: die V3-Research-Spezifikation des Nutzers |
| 20 | Erwartete Kerzen für Coverage und Gaps | Börsenkalender über `exchange_calendars` oder Wochentag-Regel mit Status WARNING |
| 27 | Konto im Replay | eigenes virtuelles Konto in Instrumentwährung, getrennt von den manuellen Euro-Konten |
| 30 | Bedeutung von „Workspace“ | offen |

## 6. Hinweise zu den Dokumenten

- Die V2-Dokumente tragen intern „Version 3.0“. Das ist die Fassung der Dokumente. Die Produktversion ist V2.
- Der Master Context nennt bei V1 „fixed €“. V1 rechnet feste Beträge in der Instrumentwährung. V2 behält das bei.

## 7. Neue Reihenfolge ab 31.10.2026

WP00 bis WP20 sind umgesetzt. Die Oberfläche kommt jetzt vor den übrigen Research-Paketen. Die Nummern aus dem Projektplan bleiben erhalten. Die neuen Pakete heißen UI1 bis UI3 und FV1.

| Schritt | Paket | Inhalt |
|---|---|---|
| 1 | UI1 Design-Grundlage | Branding und Design-Identität mit Wiedererkennungswert, Farben, Schrift, Abstände, Grundbausteine (Buttons, Tabellen, Karten, Tabs, Status). Grundlage sind Referenzbilder des Nutzers |
| 2 | UI2 App-Rahmen und Navigation | neue Navigation mit Gruppen, Platz für den Umschalter „Research-Plattform / FinVault“. Übernimmt WP30. Umgesetzt, siehe `ui2-app-frame.md` |
| 3 | UI3 Seiten im neuen Design | alle Seiten auf die Grundbausteine. Dashboard und Chart behalten ihre Funktionen. Umgesetzt, siehe `ui3-pages.md` |
| 4 | WP22 Watchlist 2.0 | Tabelle mit Preis, Veränderung zum Vortag, Trendpfeilen, RSI, Moving Averages mit Währung, Gruppen, Filter, Sparklines, wählbare Spalten. Schritt 1 und 2 von 3 umgesetzt, siehe `wp22-watchlist.md` |
| 5 | WP23 Calculated Columns | eigene Indikatoren als Spalten der Watchlist |
| 6 | WP25 Chart 2.0 | Skalen, Vollbild, Autoscale, gespeicherte Layouts, PNG- und Daten-Export. Vor FV1, damit FinVault den neuen Chart bekommt |
| 7 | FV1 FinVault-Anbindung | Umschalter in der App, FinVault zeigt Watchlist, Dashboard und Chart |
| 8 | WP21, WP24, WP26 bis WP29, WP31 bis WP34 | Research-Pakete in der bisherigen Reihenfolge |

### FinVault

FinVault ist heute ein Obsidian-Vault mit Flows und Python-Skripten. Daraus soll eine App werden.

| Phase | Stand |
|---|---|
| 1 | FinVault übernimmt Backend, Watchlist, Dashboard und Chart dieser Plattform vollständig |
| 2 | FinVault stellt intern auf die eigenen Titel aus dem Vault um |
| 3 | langfristig werden diese Plattform und FinVault (Vault plus App) zusammengeführt |

Der technische Weg der Übernahme wird zu Beginn von FV1 entschieden. Damit ist auch der offene Punkt „Workspace“ aus Abschnitt 5 eingegrenzt: ein Workspace ist die Wahl zwischen Research-Plattform und FinVault.

## 8. Nächster Schritt

WP01 Backtrader Review und PoC: Konzeptvergleich und die fünf Vergleichsfälle Buy/Sell, SL/TP, Trailing, 4H-Intrabar sowie Commission/Slippage. Backtrader läuft dabei nur als PoC-Abhängigkeit außerhalb des Kerns.
