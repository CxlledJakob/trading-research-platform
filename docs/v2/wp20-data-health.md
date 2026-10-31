# V2 · WP20 Data Health

Stand: 21.10.2026. Grundlage: Masterplan V2 („coverage, OHLC, gaps, UTC, adjustments, mapping“) und die Asset-Spezifikation V2, Abschnitte 6 und 7. Der Bericht sperrt keinen Backtest und keine Optimierung. Die Capability-Matrix bleibt WP21.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Sollzahl | Wochentage für Aktien, ETFs und Indizes. Alle Kalendertage für Crypto. Eine Abweichung ist ein Hinweis, weil Feiertage so aussehen |
| Zeitrahmen | Eine Sollzahl gibt es nur für Daily. 4H und 5 Minuten melden Anzahl, Spanne, Frische, OHLC, Reihenfolge, Duplikate, UTC und Adjustment |
| Wirkung | Bericht unter Einstellungen. Backtest und Optimierung bleiben erreichbar |
| Frische | Daily älter als 5 Kalendertage ist ein Hinweis. Crypto älter als 2 Tage ist ein Hinweis. Alter allein ist kein Fehler |

Abgeleitete Regeln:

- Zehn Jahre Daily sind 3652 Tage zwischen erster und letzter Kerze. Eine kürzere Spanne ist ein Hinweis.
- Ein Update, der eine Kerze wegen OHLC ablehnt, ist ein Fehler. BAYN und CBK bleiben dabei „high must cover open and close“.
- „no symbol mapping“ und eine Provider-Ablehnung erscheinen hier nicht. Das ist WP21.
- Eine leere Serie mit Status „updated“ ist ein Hinweis.
- 5-Minuten-Kerzen sind raw. Die Quelle `csv:mt5:<broker>` gilt als zugeordnet.
- Jede gespeicherte Serie ist native. Abgeleitete Serien gibt es nicht.
- Der Bericht wird beim Abruf gerechnet und nicht gespeichert. Das Schema bleibt v15. Die Prüfung liest die Serien, ohne jede Kerze neu aufzubauen.
- Fehler stehen vor Hinweisen, danach die Serien in Ordnung.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Prüfung | `domain/market_data/health.py` | Status, Wochentage, Frische |
| Bericht | `application/data_health.py` | liest Bars und Update-Zeilen |
| API | `api/app.py`, `api/dto.py` | `GET /data-health` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Abruf | `services/overview.ts` | `getDataHealth` |
| Oberfläche | `SettingsPage.tsx`, `dashboard.css` | Tabelle Datenqualität |

## Später

- Fehlende 4H-Mappings und Provider-Ablehnungen bleiben WP21.
- Die Ableitung der Research-Eligibility aus Health und Capability bleibt WP21.
- Das Research Cockpit bleibt WP29.

## Tests

- Backend: `uv run pytest -q`. Neu sind Wochentage, Crypto-Kalendertage, Frische, der abgelehnte OHLC-Fall und ein Backtest, der trotz Hinweis läuft.
- Frontend: `npm test -- --run`, `npm run build`.
- V1 unverändert. Die OHLC-Prüfung der Kerzen bleibt streng.
