# V2 · WP18 Asset-Universum

Stand: 21.10.2026. Grundlage: Masterplan V2 („30–50 curated assets, metadata flags“) und die Asset-Spezifikation V2, Abschnitte 1 und 3. Die Auswahl folgt der Entscheidung I4 aus WP00: Vorschlag nach der lokalen Datenqualität, Bestätigung durch den Nutzer. Die übrigen Assets bleiben gespeichert.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Umfang | 52 Titel. Daily liegt vor und umfasst mindestens etwa zehn Jahre, und das 4H-Mapping ist keine bekannte Lücke und keine Provider-Ablehnung. NDX und SPX bleiben trotz fehlendem 4H, weil sie Deep Assets sind |
| Flags | `research_enabled` und `optimization_enabled` gelten für dieselben 52. `deep_intraday_enabled` nur für NDX, BTC und SPX |
| Namen | Voller Anzeigename, wenn der gespeicherte Name noch das Symbol ist. Ein abweichender Name bleibt. Land ist die Listing-Region der Starterliste |
| Oberfläche | Optimierung, Testlauf im Builder und Backtest bieten nur das Universum an. Watchlist, Chart, Portfolio, Paper und Alerts bleiben bei allen Titeln |

Draußen, weiter gespeichert: BAYN und CBK (Daily fehlgeschlagen), DEMO, Indizes ohne 4H (CAC40, DJI, FTSE100, HSI, NIKKEI225, RUT, STOXX50), deutsche Titel ohne 4H (EVD, RENK, SIE) sowie ADA, BNB, XRP und die kürzeren Historien ARM, COIN, CRWD, DUOL, NIO, PLTR, SE, SNOW, SOL, SPOT.

Abgeleitete Regeln:

- Ein erneutes Öffnen setzt die Flags der 52 erneut. Assets außerhalb der Liste werden nicht umgeschrieben.
- Die API-Liste `GET /assets?research=true` liefert nur das Universum. Ein Backtest über die API auf einen anderen gespeicherten Titel bleibt möglich. Health und Capability kommen in WP20 und WP21.
- ISIN, WKN, Börse und Sektor werden hier nicht erfunden.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Stammdaten | `domain/assets/asset.py` | die drei Flags |
| Liste | `domain/assets/universe.py` | die 52 bestätigten Titel |
| Speicherung | `infrastructure/storage/schema.py`, `assets.py`, `universe.py` | Schema v14, Namen und Flags beim Öffnen |
| API | `api/dto.py`, `api/app.py`, `application/research.py` | Flags an der Antwort, `research=true` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Abruf | `services/market.ts` | `listAssets(true)` für die Recherche |
| Oberfläche | `OptimizerPanel.tsx`, `BuilderPage.tsx`, `BacktestPage.tsx` | nur das Universum, Hinweis auf Watchlist und Chart |

## Später

- Minuten- und Deep-Daten für NDX, BTC und SPX bleiben WP19.
- Data Health bleibt WP20.
- Die Capability-Matrix bleibt WP21.
- Die Watchlist-Überarbeitung bleibt WP22.

## Tests

- Backend: `uv run pytest -q`. Neu sind die 52 Titel, die Migration v13 nach v14, das einmalige Umbenennen und die gefilterte Asset-Liste.
- Frontend: `npm test -- --run`, `npm run build`.
- V1 unverändert. Ein Titel außerhalb des Universums bleibt abrufbar.
