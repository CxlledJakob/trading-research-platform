# V2 · WP19 Deep Research Data

Stand: 21.10.2026. Grundlage: Masterplan V2 („Deep Research Data | Nasdaq, BTC, S&P500“), Asset-Spezifikation V2 Abschnitt 2 und die Entscheidungen I2 und I5 aus WP00. Der Backtest bleibt beim Daily-Signal, 4H bleibt Intrabar.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Titel | Nasdaq-100, Bitcoin und S&P 500. Das sind die drei Titel mit `deep_intraday_enabled` |
| Zeitzone | Der Import verlangt eine IANA-Zeitzone. Sommerzeit wird umgerechnet. Gespeichert wird UTC |
| Herkunft | `csv:mt5:<broker>`. Der Brokername kommt beim Import mit |
| Umfang | 5-Minuten-CSV, sichtbar im bestehenden Chart |
| Kennzeichnung | `raw`, eigene Quelle, getrennt von der Daily-Serie |

Abgeleitete Regeln:

- Ein Titel ohne `deep_intraday_enabled` wird abgelehnt.
- Dieselbe Quelle ersetzt gleiche Zeitstempel und behält die übrigen Kerzen. Eine andere Quelle wird abgelehnt.
- Die Zeit in der Datei ist die Öffnungszeit der Kerze. Sie muss auf einem 5-Minuten-Raster liegen. Lücken bleiben erlaubt.
- Eine lokale Zeit, die es in der Zeitzone nicht gibt, wird abgelehnt. Dieselbe lokale Zeit zweimal ist die doppelte Stunde bei der Umstellung.
- Volumen kommt aus der echten Volumenspalte. Tick-Volumen wird ignoriert. Fehlt die Spalte, ist das Volumen 0.
- Ohne Kopfzeile gilt die MetaTrader-Reihenfolge mit neun Spalten. Eine kürzere Zeile mit sieben Spalten nimmt die letzte Spalte als Volumen.
- `GET /assets/{id}/bars?timeframe=5min` liest die raw-Serie, auch wenn die Daily-Serie des Index split-adjusted ist.
- Das Datenupdate holt weiterhin nur Daily und 4H. 4H-Lücken bleiben WP21, Data Health bleibt WP20.
- Eine Datei über 64 MiB wird abgelehnt.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Zeitrahmen | `domain/market_data/bar.py` | `5min` |
| Parser | `infrastructure/mt5_csv.py` | MetaTrader-CSV, IANA-Zeitzone, UTC |
| Import | `application/minute_import.py` | nur Deep Assets, Zusammenführen, Update-Zeile |
| Speicherung | `infrastructure/storage/schema.py`, `database.py` | Schema v15, `series_updates` erlaubt `5min` |
| API | `api/app.py`, `api/dto.py`, `application/research.py` | `POST /assets/{id}/bars/import`, Lesen als raw |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Abruf | `services/market.ts` | Import und Zeitrahmen `5min` |
| Chart | `ChartPage.tsx`, `chartData.ts`, `chart.css` | Option und Import nur für Deep Assets |

## Später

- 1-Stunden-Kerzen und ein automatischer Download sind nicht Teil dieses Pakets.
- Data Health bleibt WP20.
- Die Capability-Matrix und die fehlenden 4H-Mappings bleiben WP21.
- Replay bleibt WP27.

## Tests

- Backend: `uv run pytest -q`. Neu sind der Parser inklusive Sommerzeit, die Migration v14 nach v15 und der Import über die API.
- Frontend: `npm test -- --run`, `npm run build`.
- V1 unverändert. Daily und 4H bleiben die Backtest-Zeitrahmen.
