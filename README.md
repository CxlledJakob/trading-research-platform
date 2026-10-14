# Trading Research Platform

Lokale Entwicklungsbasis für eine professionelle Trading-Research-Plattform.
Dieses Repository steht auf der Development Baseline (WP0).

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

`.env` wird nicht versioniert. Vorhandene Umgebungsvariablen haben Vorrang vor Einträgen in der Datei. Provider-Zugangsdaten sind in WP0 noch nicht vorgesehen; sie kommen erst mit dem Provider-Nachweis in WP1.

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

WP0 liefert die Werkzeugkette, die Ordnerstruktur, Logging, die lokale Konfiguration und einen Smoke-Test. Fachobjekte, Provider, FastAPI-Endpunkte und die React-Anwendung folgen in den späteren Workpackages.
