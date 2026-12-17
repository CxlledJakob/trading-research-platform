import { useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";

import { rememberChart, useRecentCharts } from "../../app/recent";
import { PageHeader } from "../../components/PageHeader";
import { Panel } from "../../design/Panel";
import { SERIES } from "../../design/palette";
import { ApiError } from "../../services/client";
import {
  getAnalysis,
  getBars,
  importFiveMinute,
  listAssets,
  type AssetSummary,
  type Timeframe,
} from "../../services/market";
import { buildChartModel, chartTimeframes, chosenAsset, type ChartModel } from "./chartData";
import { exampleFor, parseChartScript, sketchFromScript, type ChartScript } from "./overlay";
import { PriceChart } from "./PriceChart";
import "./chart.css";

export function ChartPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedAsset = searchParams.get("asset") ?? "";
  const recent = useRecentCharts();
  const [assets, setAssets] = useState<AssetSummary[]>([]);
  const assetId = chosenAsset(assets, requestedAsset, recent);
  const [timeframe, setTimeframe] = useState<Timeframe>("1day");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [model, setModel] = useState<ChartModel | null>(null);
  const [message, setMessage] = useState("Assets werden geladen.");
  const [notice, setNotice] = useState("");
  const [zone, setZone] = useState("");
  const [broker, setBroker] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [reload, setReload] = useState(0);
  const [uploaded, setUploaded] = useState<ChartScript | null>(null);
  const [scriptHidden, setScriptHidden] = useState(false);
  const [scriptError, setScriptError] = useState("");
  const selected = assets.find((asset) => asset.asset_id === assetId);
  const deep = selected?.deep_intraday_enabled === true;

  useEffect(() => {
    let active = true;
    listAssets()
      .then((loaded) => {
        if (!active) {
          return;
        }
        setAssets(loaded);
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
  }, []);

  useEffect(() => {
    if (selected) {
      rememberChart({ assetId: selected.asset_id, label: `${selected.symbol} · ${selected.name}` });
    }
  }, [selected]);

  useEffect(() => {
    setUploaded(null);
    setScriptHidden(false);
    setScriptError("");
  }, [assetId]);

  const script = scriptHidden ? null : (uploaded ?? exampleFor(selected?.symbol ?? ""));

  useEffect(() => {
    if (!deep) {
      setNotice("");
      if (timeframe === "5min") {
        setTimeframe("1day");
      }
    }
  }, [deep, timeframe]);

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
  }, [assetId, timeframe, start, end, reload]);

  async function onImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!assetId || file === null) {
      setNotice("Bitte eine CSV-Datei wählen.");
      return;
    }
    setImporting(true);
    setNotice("");
    try {
      const csv = await file.text();
      const imported = await importFiveMinute(assetId, zone, broker, csv);
      setTimeframe("5min");
      setReload((current) => current + 1);
      setNotice(`Importiert: ${imported.bar_count} Kerzen, ${imported.source}.`);
    } catch (error: unknown) {
      setNotice(errorText(error));
    } finally {
      setImporting(false);
    }
  }

  function openExample(symbol: "AMD" | "AMZN") {
    const asset = assets.find((item) => item.symbol === symbol);
    setScriptHidden(false);
    setScriptError("");
    if (asset) {
      setUploaded(null);
      if (asset.asset_id !== assetId) {
        setSearchParams({ asset: asset.asset_id }, { replace: true });
      }
      return;
    }
    setUploaded(exampleFor(symbol));
  }

  async function onScriptFile(next: File) {
    try {
      const parsed = parseChartScript(JSON.parse(await next.text()));
      setUploaded(parsed);
      setScriptHidden(false);
      setScriptError(
        selected && parsed.ticker !== selected.symbol
          ? `Skript ist ${parsed.ticker}. Der Chart zeigt ${selected.symbol}.`
          : "",
      );
    } catch (error: unknown) {
      setScriptError(
        error instanceof SyntaxError
          ? "Das Skript ist kein gültiges JSON."
          : error instanceof Error
            ? error.message
            : "Das Skript lässt sich nicht lesen.",
      );
    }
  }

  const sketch = model === null && script ? sketchFromScript(script) : null;
  const shown = model ?? sketch;

  return (
    <section className="page chart-page">
      <PageHeader title={selected ? `${selected.symbol} · ${selected.name}` : "Chart"} />
      <div className="ui-stack">
        <Panel>
          <form className="ui-form chart-controls">
            <label>
              Asset
              <select
                value={assetId}
                onChange={(event) =>
                  setSearchParams({ asset: event.target.value }, { replace: true })
                }
              >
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
                {chartTimeframes(deep).map((frame) => (
                  <option key={frame.value} value={frame.value}>
                    {frame.label}
                  </option>
                ))}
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
          {deep ? (
            <form className="ui-form chart-import" onSubmit={(event) => void onImport(event)}>
              <label>
                CSV
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                />
              </label>
              <label>
                Zeitzone
                <input
                  value={zone}
                  placeholder="Europe/Athens"
                  onChange={(event) => setZone(event.target.value)}
                />
              </label>
              <label>
                Broker
                <input
                  value={broker}
                  placeholder="icmarkets"
                  onChange={(event) => setBroker(event.target.value)}
                />
              </label>
              <button type="submit" disabled={importing}>
                5 Minuten importieren
              </button>
            </form>
          ) : null}
          <p className="chart-note">
            Die Zeitachse zeigt die gespeicherte UTC-Zeit. Eine Tageskerze liegt auf ihrer
            Sitzungsmarke.
          </p>
          {deep ? (
            <p className="chart-note">
              Die Zeit in der Datei ist die Öffnungszeit der Kerze in der Broker-Zeitzone.
              Tick-Volumen wird nicht übernommen.
            </p>
          ) : null}
          {notice ? <p className="chart-message">{notice}</p> : null}
        </Panel>
        <Panel>
          <div className="chart-script">
            <div className="chart-script-actions">
              <label>
                JSON
                <input
                  type="file"
                  accept="application/json,.json"
                  onChange={(event) => {
                    const next = event.target.files?.[0];
                    event.target.value = "";
                    if (next) {
                      void onScriptFile(next);
                    }
                  }}
                />
              </label>
              <button type="button" onClick={() => openExample("AMD")}>
                AMD
              </button>
              <button type="button" onClick={() => openExample("AMZN")}>
                Amazon
              </button>
              {script ? (
                <button type="button" onClick={() => setScriptHidden(true)}>
                  Ausblenden
                </button>
              ) : null}
            </div>
            <p className="chart-note">
              {script
                ? `${script.analyst} · ${script.ticker} ${script.timeframe} · ${script.points.length} Wellenpunkte, ${script.drawings.length} Zeichnungen.`
                : "Ein JSON im Standard finvault.chart-template/0.1 legt Wellen, Linien, Zonen und Fibonacci über den Chart."}
            </p>
            {scriptError ? <p className="chart-message">{scriptError}</p> : null}
            {sketch ? (
              <p className="chart-note">
                Keine Kerzen geladen. Die Zeichnung liegt auf einer Skizze der Preisskala.
              </p>
            ) : null}
          </div>
          <ul className="chart-legend">
            <li>
              <span className="swatch" style={{ background: SERIES.blue }} /> SMA 50
            </li>
            <li>
              <span className="swatch" style={{ background: SERIES.pink }} /> SMA 100
            </li>
            <li>
              <span className="swatch" style={{ background: SERIES.violet }} /> SMA 200
            </li>
            <li>RSI und MACD liegen unter dem Kurs.</li>
          </ul>
          {message ? <p className="chart-message">{message}</p> : null}
          {shown ? (
            <PriceChart model={shown} timeframe={model ? timeframe : "1day"} script={script} />
          ) : null}
        </Panel>
      </div>
    </section>
  );
}

function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Die API antwortet nicht.";
  }
  try {
    const body = JSON.parse(error.message) as { detail?: string };
    if (body.detail) {
      return body.detail;
    }
  } catch {
    return error.message;
  }
  return "Die API antwortet nicht.";
}
