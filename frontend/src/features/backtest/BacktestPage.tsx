import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";

import { PageHeader } from "../../components/PageHeader";
import { Kpi, Panel } from "../../design/Panel";
import { ApiError, apiBase } from "../../services/client";
import {
  createRun,
  csvPath,
  getRun,
  listCostProfiles,
  listRuns,
  listStrategies,
  type CostProfile,
  type RunDetail,
  type RunSummary,
  type StrategyInfo,
} from "../../services/backtests";
import { listLibrary } from "../../services/library";
import { getAnalysis, getBars, listAssets, type AssetSummary } from "../../services/market";
import { formatChange, formatMoney, formatMove, formatRounded } from "../watchlist/watchlistView";
import { buildChartModel, type ChartModel } from "../chart/chartData";
import { PriceChart } from "../chart/PriceChart";
import { EquityChart } from "./EquityChart";
import {
  backtestBody,
  exitLabel,
  protectionLines,
  tradeMarkers,
  type BacktestForm,
} from "./backtestView";
import "./backtest.css";

const STRATEGIES: Record<string, string> = {
  sma_cross: "SMA-Kreuz",
  protected_entry: "Geschützter Einstieg",
  builder: "Builder",
};

const SIZING: Array<[BacktestForm["sizingMethod"], string]> = [
  ["fixed_units", "Stückzahl"],
  ["fixed_amount", "Betrag"],
  ["account_percent", "Kontoprozent"],
  ["risk_percent", "Risiko"],
];

export function BacktestPage() {
  const [assets, setAssets] = useState<AssetSummary[]>([]);
  const [strategies, setStrategies] = useState<StrategyInfo[]>([]);
  const [profiles, setProfiles] = useState<CostProfile[]>([]);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [form, setForm] = useState<BacktestForm>(emptyForm);
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [model, setModel] = useState<ChartModel | null>(null);
  const [message, setMessage] = useState("Backtest wird vorbereitet.");
  const [busy, setBusy] = useState(false);
  const [search] = useSearchParams();
  const requestedRun = search.get("run");
  const [libraryNames, setLibraryNames] = useState<Record<string, string>>({});

  useEffect(() => {
    let active = true;
    listLibrary(true)
      .then((overview) => {
        if (active) {
          setLibraryNames(
            Object.fromEntries(overview.strategies.map((item) => [item.strategy_id, item.name])),
          );
        }
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [runs]);

  useEffect(() => {
    if (requestedRun) {
      void chooseRun(requestedRun);
    }
  }, [requestedRun]);

  useEffect(() => {
    let active = true;
    Promise.all([listAssets(true), listStrategies(), listRuns()])
      .then(([loadedAssets, loadedStrategies, loadedRuns]) => {
        if (!active) {
          return;
        }
        setAssets(loadedAssets);
        setStrategies(loadedStrategies);
        setRuns(loadedRuns);
        setForm((current) => ({
          ...current,
          assetId: current.assetId || loadedAssets[0]?.asset_id || "",
        }));
        setMessage(loadedAssets.length === 0 ? "Keine Assets gespeichert." : "");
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

  const currency = assets.find((asset) => asset.asset_id === form.assetId)?.currency ?? "EUR";

  useEffect(() => {
    let active = true;
    listCostProfiles(currency)
      .then((loaded) => {
        if (active) {
          setProfiles(loaded);
        }
      })
      .catch(() => {
        if (active) {
          setProfiles([]);
        }
      });
    return () => {
      active = false;
    };
  }, [currency]);

  useEffect(() => {
    if (detail === null) {
      return;
    }
    let active = true;
    const start = detail.run.period_start.slice(0, 10);
    const end = detail.run.period_end.slice(0, 10);
    Promise.all([
      getBars(detail.run.asset_id, "1day", start, end),
      getAnalysis(detail.run.asset_id, "1day", start, end),
    ])
      .then(([bars, analysis]) => {
        if (!active) {
          return;
        }
        const next = buildChartModel(bars.bars, analysis.points, "1day");
        setModel(next.candles.length === 0 ? null : next);
      })
      .catch(() => {
        if (active) {
          setModel(null);
        }
      });
    return () => {
      active = false;
    };
  }, [detail]);

  const markers = useMemo(() => (detail ? tradeMarkers(detail.journal) : []), [detail]);
  const lines = useMemo(() => (detail ? protectionLines(detail.run) : []), [detail]);

  function update(patch: Partial<BacktestForm>) {
    setForm((current) => ({ ...current, ...patch }));
  }

  async function chooseRun(runId: string) {
    if (!runId) {
      setDetail(null);
      setModel(null);
      return;
    }
    setBusy(true);
    setMessage("Lauf wird geladen.");
    try {
      setDetail(await getRun(runId));
      setModel(null);
      setMessage("");
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage("Backtest läuft.");
    try {
      const created = await createRun(backtestBody(form));
      setDetail(created);
      setModel(null);
      setRuns(await listRuns());
      setMessage("");
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page backtest-page">
      <PageHeader
        title="Backtest"
        intro="Eine Strategie auf einem Asset durchrechnen und Kennzahlen, Trades und Equity lesen."
      />
      <div className="ui-stack">
        <Panel title="Lauf einrichten">
          <form className="ui-form backtest-form" onSubmit={(event) => void submit(event)}>
            <label>
              Asset
              <select value={form.assetId} onChange={(event) => update({ assetId: event.target.value })}>
                {assets.map((asset) => (
                  <option key={asset.asset_id} value={asset.asset_id}>
                    {asset.symbol} · {asset.name}
                  </option>
                ))}
              </select>
            </label>
            <p className="backtest-note">
              Recherche-Universum. Watchlist und Chart zeigen weiterhin alle Titel.
            </p>
            <label>
              Strategie
              <select
                value={form.strategy}
                onChange={(event) =>
                  update({ strategy: event.target.value as BacktestForm["strategy"] })
                }
              >
                {strategies.map((strategy) => (
                  <option key={strategy.name} value={strategy.name}>
                    {STRATEGIES[strategy.name] ?? strategy.name}
                  </option>
                ))}
              </select>
            </label>
            {form.strategy === "sma_cross" ? (
              <label>
                Periode
                <input value={form.period} onChange={(event) => update({ period: event.target.value })} />
              </label>
            ) : (
              <>
                <label>
                  Stop
                  <input value={form.stop} onChange={(event) => update({ stop: event.target.value })} />
                </label>
                <label>
                  Ziel
                  <input value={form.target} onChange={(event) => update({ target: event.target.value })} />
                </label>
                <label>
                  Trail
                  <input value={form.trail} onChange={(event) => update({ trail: event.target.value })} />
                </label>
                <label>
                  Zielmenge
                  <input
                    value={form.targetQuantity}
                    onChange={(event) => update({ targetQuantity: event.target.value })}
                  />
                </label>
              </>
            )}
            <label>
              Größe
              <select
                value={form.sizingMethod}
                onChange={(event) =>
                  update({ sizingMethod: event.target.value as BacktestForm["sizingMethod"] })
                }
              >
                {SIZING.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            {form.sizingMethod === "fixed_units" ? (
              <label>
                Stück
                <input value={form.units} onChange={(event) => update({ units: event.target.value })} />
              </label>
            ) : null}
            {form.sizingMethod === "fixed_amount" ? (
              <label>
                Betrag
                <input value={form.amount} onChange={(event) => update({ amount: event.target.value })} />
              </label>
            ) : null}
            {form.sizingMethod === "account_percent" || form.sizingMethod === "risk_percent" ? (
              <label>
                Prozent
                <input value={form.percent} onChange={(event) => update({ percent: event.target.value })} />
              </label>
            ) : null}
            {form.sizingMethod === "risk_percent" ? (
              <label>
                Risiko-Stop
                <input
                  value={form.sizingStop}
                  onChange={(event) => update({ sizingStop: event.target.value })}
                />
              </label>
            ) : null}
            <label className="check">
              <input
                type="checkbox"
                checked={form.compounding}
                onChange={(event) => update({ compounding: event.target.checked })}
              />
              Compounding
            </label>
            <label>
              Kosten
              <select
                value={form.costMode}
                onChange={(event) =>
                  update({ costMode: event.target.value as BacktestForm["costMode"] })
                }
              >
                <option value="zero">Keine Kosten</option>
                {profiles
                  .filter((profile) => profile.name !== "zero")
                  .map((profile) => (
                    <option key={profile.name} value={profile.name}>
                      {costLabel(profile.name)}
                    </option>
                  ))}
                <option value="explicit">Eigene Kosten</option>
              </select>
            </label>
            {form.costMode === "explicit" ? (
              <>
                <MoneyField label="Fix" value={form.fixed} onChange={(fixed) => update({ fixed })} />
                <MoneyField
                  label="Prozent"
                  value={form.costPercent}
                  onChange={(costPercent) => update({ costPercent })}
                />
                <MoneyField
                  label="Minimum"
                  value={form.minimum}
                  onChange={(minimum) => update({ minimum })}
                />
                <MoneyField
                  label="Maximum"
                  value={form.maximum}
                  onChange={(maximum) => update({ maximum })}
                />
                <MoneyField
                  label="Frei ab"
                  value={form.freeThreshold}
                  onChange={(freeThreshold) => update({ freeThreshold })}
                />
                <MoneyField
                  label="Spread"
                  value={form.spread}
                  onChange={(spread) => update({ spread })}
                />
                <MoneyField
                  label="Slippage"
                  value={form.slippage}
                  onChange={(slippage) => update({ slippage })}
                />
              </>
            ) : null}
            <label>
              Von
              <input type="date" value={form.start} onChange={(event) => update({ start: event.target.value })} />
            </label>
            <label>
              Bis
              <input type="date" value={form.end} onChange={(event) => update({ end: event.target.value })} />
            </label>
            <button type="submit" disabled={busy || !form.assetId}>
              Backtest starten
            </button>
          </form>
        </Panel>

        <Panel title="Gespeicherte Läufe">
          <label className="run-picker">
            <select
              aria-label="Gespeicherte Läufe"
              value={detail?.run.run_id ?? ""}
              onChange={(event) => void chooseRun(event.target.value)}
            >
              <option value="">Lauf wählen</option>
              {runs.map((run) => (
                <option key={run.run_id} value={run.run_id}>
                  {runLabel(run, assets, libraryNames)}
                </option>
              ))}
            </select>
          </label>
        </Panel>

        {message ? <p className="backtest-message">{message}</p> : null}
        {detail ? (
          <Result
            detail={detail}
            model={model}
            markers={markers}
            lines={lines}
            libraryNames={libraryNames}
          />
        ) : null}
      </div>
    </section>
  );
}

function Result({
  detail,
  model,
  markers,
  lines,
  libraryNames,
}: {
  detail: RunDetail;
  model: ChartModel | null;
  markers: ReturnType<typeof tradeMarkers>;
  lines: ReturnType<typeof protectionLines>;
  libraryNames: Record<string, string>;
}) {
  const run = detail.run;
  const metrics = run.metrics;
  const money = (value: string) => formatMoney(value, metrics.currency);
  const factor = metrics.profit_factor ? formatRounded(metrics.profit_factor, 2) : "—";
  return (
    <>
      <div className="ui-kpis">
        <Kpi
          feature
          label="Gewinn"
          value={money(metrics.net_profit)}
          sub={`${formatChange(metrics.net_profit_fraction)} auf ${money(metrics.starting)}`}
        />
        <Kpi
          label="Endkapital"
          value={money(metrics.ending)}
          sub={`Gebühren ${money(metrics.fees)}`}
        />
        <Kpi
          label="Max. Drawdown"
          value={money(metrics.max_drawdown)}
          sub={formatMove(metrics.max_drawdown_fraction)}
        />
        <Kpi
          label="Trades"
          value={String(metrics.trades)}
          sub={`Treffer ${formatMove(metrics.win_fraction)} · Profit-Faktor ${factor}`}
        />
      </div>
      <Panel
        title="Lauf"
        actions={
          <>
            <a href={`${apiBase()}${csvPath(run.run_id, "summary")}`}>Summary-CSV</a>
            <a href={`${apiBase()}${csvPath(run.run_id, "journal")}`}>Journal-CSV</a>
            <a href={`${apiBase()}${csvPath(run.run_id, "equity")}`}>Equity-CSV</a>
          </>
        }
      >
        <p className="backtest-note">
          {lineText(run, libraryNames)}
          {run.closed_at_end ? " Die offene Position wurde am letzten Tag geschlossen." : ""}
        </p>
        {run.strategy_source ? (
          <details className="backtest-source">
            <summary>Programm des Laufs ({run.strategy_version})</summary>
            <pre>{prettySource(run.strategy_source)}</pre>
          </details>
        ) : null}
        {detail.rejections.length > 0 ? (
          <ul className="rejections">
            {detail.rejections.map((rejection) => (
              <li key={rejection}>{rejection}</li>
            ))}
          </ul>
        ) : null}
      </Panel>
      <Panel title="Equity">
        <EquityChart rows={detail.equity} />
      </Panel>
      <Panel title="Chart">
        <p className="backtest-note">
          Kauf und Verkauf liegen auf dem Daily-Chart. Stop und Ziel sind die gespeicherten Preise
          des Laufs. Ein Trail ist ein Abstand und bleibt eine Zahl.
        </p>
        {model ? (
          <div className="backtest-chart">
            <PriceChart model={model} timeframe="1day" markers={markers} priceLines={lines} />
          </div>
        ) : (
          <p className="backtest-message">Für diesen Lauf sind keine Daily-Bars gespeichert.</p>
        )}
      </Panel>
      <Panel title="Journal">
        {detail.journal.length === 0 ? (
          <p className="ui-empty">Keine Trades.</p>
        ) : (
          <div className="ui-panel-flush">
            <table>
              <thead>
                <tr>
                  <th>Einstieg</th>
                  <th className="num">Preis</th>
                  <th>Ausstieg</th>
                  <th className="num">Preis</th>
                  <th className="num">Menge</th>
                  <th>Grund</th>
                  <th className="num">Netto</th>
                </tr>
              </thead>
              <tbody>
                {detail.journal.map((row) => (
                  <tr key={`${row.entry_time}-${row.exit_time}-${row.quantity}`}>
                    <td>{row.entry_time.slice(0, 10)}</td>
                    <td className="num">{formatMoney(row.entry_price, row.currency)}</td>
                    <td>{row.exit_time.slice(0, 10)}</td>
                    <td className="num">{formatMoney(row.exit_price, row.currency)}</td>
                    <td className="num">{row.quantity}</td>
                    <td>{exitLabel(row.exit_role)}</td>
                    <td className="num">{formatMoney(row.net_pnl, row.currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </>
  );
}

function MoneyField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label>
      {label}
      <input value={value} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}

function strategyLabel(run: RunSummary, libraryNames: Record<string, string>): string {
  if (run.library_strategy_id && run.library_version !== null) {
    const name = libraryNames[run.library_strategy_id] ?? "Bibliothek";
    return `${name} v${run.library_version}`;
  }
  return STRATEGIES[run.strategy_name] ?? run.strategy_name;
}

function lineText(run: RunSummary, libraryNames: Record<string, string>): string {
  const parts = [
    run.protection_stop ? `Stop ${formatMoney(run.protection_stop, run.metrics.currency)}` : "",
    run.protection_target ? `Ziel ${formatMoney(run.protection_target, run.metrics.currency)}` : "",
    run.protection_trail ? `Trail ${run.protection_trail}` : "",
  ].filter(Boolean);
  const strategy = strategyLabel(run, libraryNames);
  return parts.length === 0 ? `${strategy}.` : `${strategy}. ${parts.join(", ")}.`;
}

function runLabel(
  run: RunSummary,
  assets: AssetSummary[],
  libraryNames: Record<string, string>,
): string {
  const symbol = assets.find((asset) => asset.asset_id === run.asset_id)?.symbol ?? run.asset_id;
  const when = run.created_at.slice(0, 16).replace("T", " ");
  return `${when} UTC · ${symbol} · ${strategyLabel(run, libraryNames)} · ${formatMoney(run.metrics.net_profit, run.metrics.currency)}`;
}

function prettySource(source: string): string {
  try {
    return JSON.stringify(JSON.parse(source), null, 2);
  } catch {
    return source;
  }
}

function costLabel(name: string): string {
  if (name === "trade_republic") {
    return "Trade Republic";
  }
  if (name === "ing") {
    return "ING";
  }
  return name;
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
    return error.message || "Die Anfrage wurde abgelehnt.";
  }
  return error.message || "Die Anfrage wurde abgelehnt.";
}

const emptyForm: BacktestForm = {
  assetId: "",
  strategy: "sma_cross",
  period: "50",
  stop: "",
  target: "",
  trail: "",
  targetQuantity: "",
  sizingMethod: "fixed_units",
  compounding: true,
  units: "1",
  amount: "",
  percent: "",
  sizingStop: "",
  costMode: "zero",
  fixed: "0",
  costPercent: "0",
  minimum: "0",
  maximum: "",
  freeThreshold: "0",
  spread: "0",
  slippage: "0",
  start: "",
  end: "",
};
