import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { ApiError } from "../../services/client";
import { getAnalysis, getBars, listAssets, type AssetSummary, type Timeframe } from "../../services/market";
import { buildChartModel, type ChartModel } from "./chartData";
import { PriceChart } from "./PriceChart";
import "./chart.css";

export function ChartPage() {
  const [searchParams] = useSearchParams();
  const requestedAsset = searchParams.get("asset") ?? "";
  const [assets, setAssets] = useState<AssetSummary[]>([]);
  const [assetId, setAssetId] = useState("");
  const [timeframe, setTimeframe] = useState<Timeframe>("1day");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [model, setModel] = useState<ChartModel | null>(null);
  const [message, setMessage] = useState("Assets werden geladen.");

  useEffect(() => {
    let active = true;
    listAssets()
      .then((loaded) => {
        if (!active) {
          return;
        }
        setAssets(loaded);
        setAssetId((current) => {
          const requested = loaded.find((asset) => asset.asset_id === requestedAsset);
          if (requested) {
            return requested.asset_id;
          }
          return current || loaded[0]?.asset_id || "";
        });
        if (loaded.length === 0) {
          setMessage("Keine Assets gespeichert. Das Datenupdate füllt den Bestand.");
        }
      })
      .catch(() => {
        if (active) {
          setMessage("Die API antwortet nicht.");
        }
      });
    return () => {
      active = false;
    };
  }, [requestedAsset]);

  useEffect(() => {
    if (!assetId) {
      return;
    }
    if (start && end && start > end) {
      setModel(null);
      setMessage("Das Von-Datum liegt nach dem Bis-Datum.");
      return;
    }
    let active = true;
    setMessage("Chart wird geladen.");
    Promise.all([
      getBars(assetId, timeframe, start, end),
      getAnalysis(assetId, timeframe, start, end),
    ])
      .then(([bars, analysis]) => {
        if (!active) {
          return;
        }
        const next = buildChartModel(bars.bars, analysis.points, timeframe);
        setModel(next.candles.length === 0 ? null : next);
        setMessage(next.candles.length === 0 ? "Für diese Auswahl sind keine Bars gespeichert." : "");
      })
      .catch((error: unknown) => {
        if (!active) {
          return;
        }
        setModel(null);
        setMessage(
          error instanceof ApiError && error.status === 404
            ? "Für diese Auswahl sind keine Bars gespeichert."
            : "Die API antwortet nicht.",
        );
      });
    return () => {
      active = false;
    };
  }, [assetId, timeframe, start, end]);

  return (
    <section className="page chart-page">
      <h1>Chart</h1>
      <form className="chart-controls">
        <label>
          Asset
          <select value={assetId} onChange={(event) => setAssetId(event.target.value)}>
            {assets.length === 0 ? <option value="">Keine Assets</option> : null}
            {assets.map((asset) => (
              <option key={asset.asset_id} value={asset.asset_id}>
                {asset.symbol} · {asset.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Zeitrahmen
          <select
            value={timeframe}
            onChange={(event) => setTimeframe(event.target.value as Timeframe)}
          >
            <option value="1day">Daily</option>
            <option value="4h">4 Stunden</option>
          </select>
        </label>
        <label>
          Von
          <input type="date" value={start} onChange={(event) => setStart(event.target.value)} />
        </label>
        <label>
          Bis
          <input type="date" value={end} onChange={(event) => setEnd(event.target.value)} />
        </label>
      </form>
      <p className="chart-note">
        Die Zeitachse zeigt die gespeicherte UTC-Zeit. Eine Tageskerze liegt auf ihrer Sitzungsmarke.
      </p>
      <ul className="chart-legend">
        <li>
          <span className="swatch swatch-sma50" /> SMA 50
        </li>
        <li>
          <span className="swatch swatch-sma100" /> SMA 100
        </li>
        <li>
          <span className="swatch swatch-sma200" /> SMA 200
        </li>
        <li>RSI und MACD liegen unter dem Kurs.</li>
      </ul>
      {message ? <p className="chart-message">{message}</p> : null}
      {model ? <PriceChart model={model} timeframe={timeframe} /> : null}
    </section>
  );
}
