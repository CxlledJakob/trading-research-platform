# Frontend

React, TypeScript und Vite. Die Oberfläche enthält Navigation und den API-Client. Fachliche Berechnungen bleiben im Backend.

## Start

Im Verzeichnis `frontend`:

```text
npm install
npm run dev
```

Die Seite liegt auf `http://127.0.0.1:5173`. Der Client spricht `http://127.0.0.1:8000` an. `VITE_API_BASE` setzt eine andere API-Adresse.

Die API startet im Verzeichnis `backend`:

```text
uv run uvicorn app.api.app:create_default_app --factory --host 127.0.0.1 --port 8000
```

## Prüfung

```text
npm test
npm run build
```

Der Chart nutzt TradingView Lightweight Charts. SMA, RSI und MACD kommen aus der API. Die Watchlist zeigt die Daily-Kennzahlen der gespeicherten Assets. Die Backtest-Seite startet einen Lauf und zeigt Kennzahlen, Journal und die Trades auf dem Chart. Portfolio und Paper Trading sind zwei getrennte Euro-Konten mit manuellen Trades. Alerts prüfen Kurs und Indikatoren des letzten Daily-Bars. Das Dashboard zeigt Guthaben, relevante Assets, Backtests und Alerts. Die Einstellungen zeigen Provider, Datenupdate und Kostenprofile.
