# Trading Research Platform

Lokale Entwicklungsbasis für eine professionelle Trading-Research-Plattform.
Dieses Repository steht auf WP0 bis WP20: Baseline, Provider-Nachweis, Core Domain, Speicher, Provider-Adapter, Data-Update-Manager, Analysis Engine, Execution, Portfolio, Backtest, Strategy API, Ergebnisse, FastAPI, React-Shell, Chart, Watchlist, Backtest-Seite, manuelles Portfolio, Alerts, Hardening und V1-Release.

Zielplattform von V1 ist Windows, ein einzelner Nutzer, lokal. Die Befehle unten sind dieselben unter Windows, macOS und Linux.

## Voraussetzungen

- Python 3.12
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

Unter Windows kann uv so installiert werden:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

## Einrichtung

Im Verzeichnis `backend`:

```text
uv python install 3.12
uv sync
```

`uv sync` legt die virtuelle Umgebung an und installiert die in `uv.lock` festgeschriebenen Versionen.

## Konfiguration

Im Repository-Root die Vorlage kopieren:

```text
copy .env.example .env
```

Unter macOS und Linux entspricht das `cp .env.example .env`.

`.env` wird nicht versioniert. Vorhandene Umgebungsvariablen haben Vorrang vor Einträgen in der Datei. Der WP1-Nachweis liest daraus `TWELVEDATA_API_KEY`, `APCA_API_KEY_ID`, `APCA_API_SECRET_KEY` und `COINGECKO_DEMO_API_KEY`. Die Werte stehen nur in `.env`.

## WP1 Provider-Nachweis

Im Repository-Root, nachdem `uv sync --group poc` im Verzeichnis `backend` gelaufen ist:

```text
python -m scripts.run_provider_poc
```

Das Skript schreibt die Capability-Matrix nach `docs/wp1/`. Rohantworten und Zwischenergebnisse liegen unter `data/market/wp1/` und werden nicht versioniert. yfinance hat kein natives 4H-Intervall; dafür wird keine umgerechnete Serie als 4H ausgegeben.

## V2 · WP01 Backtrader-Vergleich

Ebenfalls nach `uv sync --group poc`, im Repository-Root:

```text
$env:PYTHONPATH = "backend"
backend/.venv/Scripts/python.exe -m scripts.run_backtrader_poc
```

Das Skript rechnet die Vergleichsfälle in der V1-Engine und in Backtrader und schreibt `docs/v2/wp01-backtrader-cases.md`. Die Bewertung steht in `docs/v2/wp01-backtrader-review.md`. Backtrader gehört nur zur Gruppe `poc`; `backend/app` importiert es nicht.

## WP2 Core Domain

Die Typen für Identität, Geld, Menge, Asset, Zeit, Timeframe und Bar liegen unter `backend/app/domain/`. Ein einzelnes Wertpapier rechnet in seiner eigenen Währung. Der Startwert dafür ist 10000 in dieser Währung. Ein Backtest bleibt in dieser Währung. Nur die manuellen Konten rechnen einen gespeicherten Euro-Kurs in Euro um.

## WP3 Storage

`open_storage` öffnet ein Datenverzeichnis. Die Stammdaten und die Provider-Symbol-Zuordnung liegen in `platform.sqlite`. OHLCV-Bars liegen als Parquet unter `market/{asset_id}/{timeframe}/{adjustment}.parquet`. Beides bleibt lokal und wird nicht versioniert. Die Starterliste schreibt `python -m scripts.seed_starter`, beschrieben unter WP20.

## WP4 Provider-Adapter

Die Adapter liegen unter `backend/app/infrastructure/providers/`. Aktien, ETFs und Indizes werden split-bereinigt gespeichert, der Status ist `split`. Dividenden bleiben im Kurs. Crypto bleibt `raw`, weil es dort keine Splits gibt. Twelve Data nutzt `adjust=splits`, Alpaca-Aktien `adjustment=split` auf dem IEX-Feed. yfinance speichert das split-bereinigte OHLC und ignoriert Adj Close, damit Dividenden im Kurs bleiben. Es liefert nur Daily. CoinGecko liefert keine vollständige OHLCV-Serie und wird abgelehnt. Eine Schwelle für auffällige Kurssprünge ist nicht festgelegt.

## WP5 Data-Update-Manager

`python -m scripts.run_data_update` lädt für jedes aktive Asset Daily und 4H nach. Eine leere Serie wird vollständig geholt. Eine vorhandene Serie wird ab dem letzten gespeicherten Bar nachgezogen; dieser Bar wird ersetzt, ältere Bars bleiben. Der Provider einer gespeicherten Serie wird nicht gewechselt. Fehler eines Assets halten die übrigen Updates nicht auf. Quelle, Adjustment und Updatezeit stehen in `series_updates`. Der Lauf respektiert die freien Abrufabstände und schreibt nach `data/`.

## WP6 Analysis Engine

`analyze` berechnet für eine Bar-Serie SMA 50, SMA 100, SMA 200, RSI 14 nach Wilder und MACD 12/26/9. Ein Wert benutzt nur den aktuellen Bar und ältere Bars. Solange die Periode nicht voll ist, bleibt der Wert leer. Der Trend ist aufwärts, wenn SMA 50 über SMA 200 liegt, abwärts wenn darunter, und seitwärts wenn beide gleich sind. Ob der Schlusskurs über oder unter SMA 200 liegt, ist ein eigenes Merkmal. Conditions vergleichen zwei Serien oder eine Serie mit einer Schwelle und erzeugen Signale. Ein Signal ist kein Auftrag.

## WP7 Execution und Kosten

Ein Signal wird nicht selbst gefüllt. Die Strategie erzeugt einen Order-Intent, die Execution macht daraus einen Fill. Einstieg, Ausstieg und Teilausstieg füllen zum nächsten Daily-Open. Stop und Trailing füllen zum Stop-Preis, auch wenn der Bar darüber hinaus eröffnet. Das Ziel füllt zum Zielpreis. Der Schluss am Testende füllt zum Schlusskurs dieses Bars. Spread und Slippage liegen als Anteil auf diesem Preis, vollständig und zu Ungunsten des Traders. Die Gebühr ist `max(Minimum, Fix + Prozent × Orderwert)`. Ab dem Free Threshold ist sie 0; ein Threshold von 0 schaltet das aus. Ein optionales Maximum deckelt die Gebühr.

`trade_republic` setzt 1,00 ohne Prozent, `ing` setzt 4,90 plus 0,25 Prozent und deckelt bei 69,90. Beide nutzen 0,05 Prozent Spread und 0,05 Prozent Slippage als Aufschlag für liquide Namen. Die Beträge sind in der Währung des Assets. Börsenplatzgebühren und Steuern sind nicht enthalten. Welches von zwei Ereignissen in einem Bar zuerst gilt, entscheidet der Backtest.

## WP8 Portfolio

Ein Konto führt Cash, offene Lots und den realisierten Kursgewinn in einer Währung. Jeder Kauf ist ein eigenes Lot. Ein Verkauf schließt das älteste Lot dieses Assets zuerst. Der Gewinn ist Verkaufspreis minus Lot-Preis. Gebühren bleiben im Cash und verändern den Lot-Preis nicht. Ein Verkauf über die offene Menge und ein Kauf ohne Deckung werden abgelehnt.

Die Positionsgröße kennt feste Stückzahl, festen Betrag, Account-Prozent und Risk-Prozent. Mit Compounding ist die Basis die aktuelle Equity, ohne Compounding das Startkapital. Account-Prozent gibt höchstens das vorhandene Cash aus und lässt die Gebühr im Betrag. Risk-Prozent rechnet `Menge = Basis × Prozent / (Einstieg − Stop)` und wird ohne Stop abgelehnt. Eine gemeinsame Equity über mehrere Währungen gibt es in V1 nicht.

## WP9 Backtest

`run_backtest` geht eine Daily-Serie chronologisch durch. Eine Entscheidung am Schluss wird zum nächsten Daily-Open gefüllt, nicht im selben Bar. Stop und Ziel werden danach innerhalb des Bars geprüft: auf den 4H-Bars, die zu diesem Tag gehören, und sonst auf dem Daily-Hoch und -Tief. Der Lauf speichert `4h`, `daily`, `mixed` oder `none`. Liegen Stop und Ziel im selben Bar, wird der Stop gefüllt, der zu Beginn des Bars aktiv war. Ein Trailing-Stop wird erst nach dem Bar aus dem Daily-Hoch nachgezogen. Ein Gap durch den Stop füllt zum Stop-Preis. Eine offene Position am letzten Tag wird zum Schlusskurs verkauft und als Ende markiert. Die Serie muss einen Provider und einen Adjustment-Status haben.

## WP10 Strategy API

Eine Strategie sieht `StrategyContext`: die Daily-Bars bis zum aktuellen Schluss, das Konto und den aktiven Schutz. Sie gibt eine `Decision` zurück. Der Backtest füllt sie zum nächsten Daily-Open. Periode, Stückzahl, Stop, Ziel und Trail sind Argumente der Strategie.

`SmaCross` kauft, wenn der Schluss die SMA von unten kreuzt, und verkauft, wenn er sie von oben kreuzt. Eine bestehende Position wird nicht aufgestockt. Nach dem Verkauf kann ein späteres Kreuz wieder kaufen. `ProtectedEntry` kauft einmal und setzt Stop, optionales Ziel und optionalen Trail. Eine Zielmenge verkauft nur diesen Teil.

## WP11 Ergebnisse

`build_report` macht aus einem Backtest die Tages-Equity, den Drawdown und das Trade-Journal. Der Gewinn im Journal ist der Kursunterschied. Die Gebühr eines Fills wird auf die geschlossenen Lots verteilt. Ein Gewinn-Trade hat ein positives Netto. Der Profit-Faktor entfällt, wenn es keinen Verlust-Trade gibt. `write_csvs` schreibt drei Dateien: Zusammenfassung, Journal und Equity. Die Zusammenfassung enthält die Laufdaten, mit denen der Test wiederholt werden kann. Die Ablage in SQLite macht der Use Case aus WP12, zusätzlich zu diesen Dateien.

## WP12 FastAPI

Die Use Cases liegen unter `backend/app/application/research.py`, die JSON-Grenze unter `backend/app/api/`. Beträge und Sätze sind Strings. Der Server spricht nur den lokalen Rechner an und hat keinen Login.

Im Verzeichnis `backend`:

```text
uv run uvicorn app.api.app:create_default_app --factory --host 127.0.0.1 --port 8000
```

Danach zeigt `http://127.0.0.1:8000/docs` die Endpunkte. Der Server öffnet `data/` im Repository. `TRP_DATA_DIR` setzt ein anderes Verzeichnis.

`GET /assets` und `GET /assets/{id}` lesen die Stammdaten. `GET /assets/{id}/bars` und `GET /assets/{id}/analysis` lesen die gespeicherte Serie im Adjustment des Asset-Typs und berechnen SMA, RSI und MACD. `GET /strategies` nennt `sma_cross` und `protected_entry`. `GET /cost-profiles?currency=EUR` nennt die Profile `zero`, `trade_republic` und `ing`. `POST /backtests` führt eine dieser Strategien auf den gespeicherten Daily-Bars aus, legt Lauf, Journal, Equity und Ablehnungen in SQLite ab und schreibt die drei CSVs nach `data/exports/`. `GET /backtests` listet die Läufe, `GET /backtests/{run_id}` liest einen Lauf vollständig. `GET /watchlist` zeigt die gespeicherten Assets. `GET /accounts/portfolio` und `GET /accounts/paper` lesen die manuellen Konten, `POST /accounts/{name}/trades` bucht einen Trade. `GET /fx-rates` und `POST /fx-rates` speichern den Euro-Kurs je Währung. `GET /alerts` liest Regeln und Auslösungen. `POST /alerts/rules` speichert eine Regel, `POST /alerts/evaluate` prüft sie gegen den letzten Daily-Bar. `GET /dashboard` und `GET /settings` lesen die Übersicht und die Einstellungen. `POST /data-update` stößt dasselbe Update an wie `python -m scripts.run_data_update`. Ein langer Lauf hält die API für diese Zeit fest.

## WP13 React-Shell

Die Oberfläche liegt unter `frontend/`. Navigation und API-Client sind da. Dashboard und Einstellungen sind erreichbar und zeigen noch ihren späteren Inhalt an. Beschriftungen sind deutsch. Fachliche Berechnungen bleiben im Backend.

Im Verzeichnis `frontend`:

```text
npm install
npm run dev
```

Die Seite liegt auf `http://127.0.0.1:5173` und spricht die API auf `http://127.0.0.1:8000` an. In der Leiste steht, ob die API antwortet. `VITE_API_BASE` setzt eine andere API-Adresse.

## WP14 Chart

Die Chart-Seite lädt Kerzen und die Indikatoren aus der API. SMA 50, SMA 100 und SMA 200 liegen auf dem Kurs. RSI und MACD liegen darunter. Zeitraum, Zoom und Verschieben übernimmt der Chart. Daily und 4 Stunden sind wählbar. Die Zeitachse zeigt die gespeicherte UTC-Zeit. Eine Tageskerze bleibt auf dem Datum ihrer Sitzungsmarke. Trades, Stop und Ziel liegen auf der Backtest-Seite und werden dort aus der Laufhistorie gewählt.

Im Repository-Root legt `python -m scripts.seed_demo_chart` eine inaktive Serie `DEMO` nach `data/`. Das ist eine feste synthetische Kursreihe, kein Marktkurs und nicht die Starterliste. Ein Datenupdate überspringt sie.

## WP15 Watchlist

Die Watchlist ist eine Tabelle der gespeicherten Assets. Jede Zeile zeigt Kurs, Änderung in der Währung, Änderung in Prozent, SMA 50/100/200 in derselben Währung, Trend, RSI und MACD vom letzten Daily-Bar. Die Änderung ist der letzte Schluss gegen den vorherigen Schluss. Fehlende Bars oder noch nicht berechnete Indikatoren lassen die Zelle leer. Spaltenauswahl und eigene Indikatoren je Asset folgen später. Das Symbol öffnet den Chart. Der letzte Zeilenstand wird unter `data/market/watchlist_cache.json` gemerkt und gilt, solange die Kursdatei unverändert ist.

## WP16 Backtest-Seite

Die Backtest-Seite konfiguriert einen Lauf auf einem Asset und zeigt das Ergebnis auf derselben Seite. Wählbar sind die registrierten Strategien, die vier V1-Größen, Compounding und ein Kostenprofil oder eigene Kosten. Die Historie lädt einen gespeicherten Lauf. Dazu gehören Kennzahlen, Equity, Journal und die drei CSV-Dateien. Der Daily-Chart dieses Laufs zeigt Kauf, Verkauf, Stop und Ziel. Ein Trail bleibt der gespeicherte Abstand. Die Chart-Seite selbst zeigt keine Trades.

## WP17 Portfolio und Paper Trading

Portfolio und Paper Trading sind zwei getrennte manuelle Konten. Jedes startet mit 10.000 €. Ein Kauf oder Verkauf bucht den Betrag in Euro. Für eine andere Währung gilt ein gespeicherter Euro-Kurs je Einheit. Der Kurs hat kein Datum und kommt von keinem Anbieter. Euro bleibt 1. Eine spätere Kursänderung bewertet offene Positionen neu und schreibt alte Buchungen nicht um. Der letzte Daily-Kurs ist der Marktkurs der Position. Der Backtest bleibt in der Währung des Wertpapiers.

## WP18 Alerts

Eine Alert-Regel gilt für ein gespeichertes Asset und den letzten Daily-Bar. Eine Bedingung vergleicht Kurs, SMA 50/100/200, RSI oder MACD mit einer Zahl oder mit einem anderen dieser Felder. Mehrere Bedingungen einer Regel gelten mit UND oder ODER. Ein noch nicht berechneter Indikator löst nicht aus. Prüfen schreibt höchstens ein Ereignis je Regel und Tag. Eine pausierte Regel wird übersprungen. Es gibt keine Live-Daten und keine Strategie-Signale.

## WP19 Hardening

Die API schreibt UTC-Logs und antwortet bei einem abgelehnten Request mit einem Text in `detail`. Ein unerwarteter Fehler bleibt im Log und wird nach außen als interner Fehler gemeldet. Ein fehlgeschlagenes Datenupdate wird protokolliert und stoppt die übrigen Serien nicht. Ein fester synthetischer SMA-Kreuz-Lauf hält seine Kennzahlen fest. Fünf Jahre Daily-Bars bleiben unter fünf Sekunden.

## WP20 V1-Release

Das Dashboard zeigt die Asset-Anzahl, die beiden Euro-Guthaben, Assets mit Position, Backtest oder Alert, die letzten Backtests und die letzten Auslösungen. Die Einstellungen zeigen Provider, ob ein Schlüssel gesetzt ist, das Datenupdate und die Euro-Kostenprofile. Der Schlüssel selbst wird nicht angezeigt.

`python -m scripts.seed_starter` legt die Starterliste aus WP1 nach `data/` und speichert je Serie ein Mapping aus der Capability-Matrix. Daily bevorzugt Yahoo. 4 Stunden nutzt Alpaca, sonst Twelve Data, und nur wenn der Nachweis verfügbar oder teilweise war. CoinGecko bleibt draußen. Ein Index-ETF-Kandidat wird nicht als Mapping gespeichert. Der Name eines Starter-Assets ist sein Symbol, weil die Liste keinen Firmennamen enthält. `python -m scripts.run_data_update` lädt die Serien. Das ist kein Nachweis, dass jedes Asset eine volle Historie hat. Yahoo hat kein natives 4-Stunden-Intervall.

## Qualitätsprüfung

Im Repository-Root:

```text
python -m scripts.lint
python -m scripts.run_tests
python -m scripts.check
```

`python -m scripts.check` führt Ruff-Check, Ruff-Format-Check und pytest aus. Die Skripte rufen `uv` im Verzeichnis `backend` auf. Aufruf immer aus dem Repository-Root. Wenn der Python-Befehl `python3` heißt, bleiben die Argumente dieselben.

Im Verzeichnis `frontend` prüfen `npm test` und `npm run build` den API-Client und die TypeScript-Oberfläche.

## Struktur

```text
backend/app/{api,application,domain,infrastructure}
backend/tests/{unit,integration,regression}
frontend/src/{app,components,features,services,types}
data/{market,exports}
docs/source/
scripts/
```

Marktdaten und Exporte unter `data/` bleiben lokal und werden nicht versioniert.

## Spezifikation

Die verbindlichen Dokumente liegen unter `docs/source/`. `docs/source/README.md` trennt die gültigen V2-Dokumente von den eingefrorenen V1-Dokumenten. V1 ist mit dem Tag `v1.0.0` eingefroren. Der Stand nach WP20 steht in `docs/v1-stand.md`: Technik und Fachlichkeit in den Abschnitten 2 bis 17, die Prüfliste für die eigene Bewertung in Abschnitt 18, der Stoff für eine V2-Planung in Abschnitt 19. Baseline, Known Issues und Entscheidungen für V2 stehen in `docs/v2/wp00-baseline.md`.

## Umfang von WP0

WP0 liefert die Werkzeugkette, die Ordnerstruktur, Logging, die lokale Konfiguration und einen Smoke-Test. Die Core-Domain-Typen aus WP2 liegen unter `backend/app/domain/`. SQLite und Parquet aus WP3 liegen unter `backend/app/infrastructure/storage/`. Die Provider-Adapter aus WP4 liegen unter `backend/app/infrastructure/providers/`. Der Data-Update-Manager aus WP5 liegt unter `backend/app/application/data_update.py`. Die Analysis Engine aus WP6 liegt unter `backend/app/domain/analysis/`. Orders und Fills aus WP7 liegen unter `backend/app/domain/orders/`, Kosten und Fill-Preise unter `backend/app/domain/execution/`. Das Portfolio aus WP8 liegt unter `backend/app/domain/portfolio/`. Der Backtest aus WP9 liegt unter `backend/app/domain/backtesting/`. Die Strategy API aus WP10 liegt unter `backend/app/domain/strategy/`. Die Ergebnisauswertung aus WP11 liegt unter `backend/app/domain/performance/`. Die FastAPI-Use-Cases aus WP12 liegen unter `backend/app/application/` und `backend/app/api/`. Die React-Shell aus WP13 liegt unter `frontend/`. Der Chart aus WP14 liegt unter `frontend/src/features/chart/`. Die Watchlist aus WP15 liegt unter `frontend/src/features/watchlist/` und `backend/app/domain/watchlist/`. Die Backtest-Seite aus WP16 liegt unter `frontend/src/features/backtest/`. Die manuellen Konten aus WP17 liegen unter `backend/app/domain/portfolio/manual.py` und `frontend/src/features/accounts/`. Die Alerts aus WP18 liegen unter `backend/app/domain/alerts/` und `frontend/src/features/alerts/`. Der feste Backtest-Lauf aus WP19 liegt unter `backend/tests/regression/`. Dashboard und Einstellungen aus WP20 liegen unter `frontend/src/features/dashboard/` und `frontend/src/features/settings/`. Die Starterliste legt `scripts/seed_starter.py` an.
