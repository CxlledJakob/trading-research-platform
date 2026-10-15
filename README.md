# Trading Research Platform

Lokale Entwicklungsbasis für eine professionelle Trading-Research-Plattform.
Dieses Repository steht auf WP0, dem Provider-Nachweis aus WP1, den Core-Domain-Typen aus WP2 und dem Speicher aus WP3.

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

## WP2 Core Domain

Die Typen für Identität, Geld, Menge, Asset, Zeit, Timeframe und Bar liegen unter `backend/app/domain/`. Ein einzelnes Wertpapier rechnet in seiner eigenen Währung. Der Startwert dafür ist 10000 in dieser Währung. Eine Umrechnung zwischen Währungen ist nicht Teil von V1.

## WP3 Storage

`open_storage` öffnet ein Datenverzeichnis. Die Stammdaten und die Provider-Symbol-Zuordnung liegen in `platform.sqlite`. OHLCV-Bars liegen als Parquet unter `market/{asset_id}/{timeframe}/{adjustment}.parquet`. Beides bleibt lokal und wird nicht versioniert. Die Starterliste wird hier nicht als Stammdaten eingespielt.

## Qualitätsprüfung

Im Repository-Root:

```text
python -m scripts.lint
python -m scripts.run_tests
python -m scripts.check
```

`python -m scripts.check` führt Ruff-Check, Ruff-Format-Check und pytest aus. Die Skripte rufen `uv` im Verzeichnis `backend` auf. Aufruf immer aus dem Repository-Root. Wenn der Python-Befehl `python3` heißt, bleiben die Argumente dieselben.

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

Die verbindlichen Dokumente der Version 2.0 liegen unter `docs/source/`.

## Umfang von WP0

WP0 liefert die Werkzeugkette, die Ordnerstruktur, Logging, die lokale Konfiguration und einen Smoke-Test. Die Core-Domain-Typen aus WP2 liegen unter `backend/app/domain/`. SQLite und Parquet aus WP3 liegen unter `backend/app/infrastructure/storage/`. Provider-Adapter, FastAPI-Endpunkte und die React-Anwendung folgen in den späteren Workpackages.
