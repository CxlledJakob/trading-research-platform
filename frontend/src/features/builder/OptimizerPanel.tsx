import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { ApiError } from "../../services/client";
import {
  addExamples,
  getStrategy,
  listLibrary,
  type LibraryStrategy,
} from "../../services/library";
import type { AssetSummary } from "../../services/market";
import {
  backtestCandidate,
  checkGrid,
  getGrid,
  listGrids,
  startGrid,
  type GridJob,
  type GridPreview,
} from "../../services/optimizer";
import type { Origin, TestRunForm } from "./builderModel";
import {
  ALGORITHMS,
  DATA_MODES,
  DEFAULT_BUDGET,
  METRICS,
  SEED_MODES,
  algorithmText,
  dataModeLabel,
  defaultDirection,
  errorLabel,
  gridBody,
  isActive,
  metricLabel,
  metricText,
  previewText,
  progress,
  progressText,
  rangeRows,
  statusLabel,
  valuesText,
  type OptimizerForm,
  type RangeRow,
} from "./optimizerModel";

const SIZING: Array<[TestRunForm["sizingMethod"], string]> = [
  ["fixed_units", "Stückzahl"],
  ["fixed_amount", "Betrag"],
  ["account_percent", "Kontoprozent"],
  ["risk_percent", "Risiko"],
];

const POLL_MS = 1500;
const SHOWN_METRICS = ["net_profit", "return", "max_drawdown", "sharpe", "trade_count"];

export function OptimizerPanel({
  origin,
  assets,
}: {
  origin: Origin | null;
  assets: AssetSummary[];
}) {
  const navigate = useNavigate();
  const [strategies, setStrategies] = useState<LibraryStrategy[]>([]);
  const [strategyId, setStrategyId] = useState(origin?.strategyId ?? "");
  const [strategy, setStrategy] = useState<LibraryStrategy | null>(null);
  const [version, setVersion] = useState(origin?.version ?? 0);
  const [rows, setRows] = useState<RangeRow[]>([]);
  const [form, setForm] = useState<OptimizerForm>({
    assetId: assets[0]?.asset_id ?? "",
    sizingMethod: "fixed_units",
    sizingValue: "1",
    compounding: true,
    costPreset: "zero",
    start: "",
    end: "",
    dataMode: "train",
    metric: "net_profit",
    direction: "maximize",
    algorithm: "grid",
    budget: DEFAULT_BUDGET,
    seedMode: "fixed",
    seed: "0",
  });
  const [preview, setPreview] = useState<GridPreview | null>(null);
  const [jobs, setJobs] = useState<GridJob[]>([]);
  const [job, setJob] = useState<GridJob | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    listLibrary(false)
      .then((library) => {
        if (!active) {
          return;
        }
        setStrategies(library.strategies);
        setStrategyId((current) => current || library.strategies[0]?.strategy_id || "");
      })
      .catch((error) => {
        if (active) {
          setMessage(errorText(error));
        }
      });
    listGrids()
      .then((loaded) => {
        if (active) {
          setJobs(loaded);
        }
      })
      .catch((error) => {
        if (active) {
          setMessage(
            error instanceof ApiError && error.status === 404
              ? "Der Server kennt die Optimierung noch nicht. Bitte das Backend neu starten."
              : errorText(error),
          );
        }
      });
    return () => {
      active = false;
    };
  }, [reload]);

  async function createExamples() {
    setBusy(true);
    try {
      const result = await addExamples();
      setMessage(
        result.created.length > 0
          ? `Angelegt: ${result.created.join(", ")}.`
          : "Die Beispiele sind schon in der Bibliothek.",
      );
      setReload((value) => value + 1);
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    setForm((current) =>
      current.assetId ? current : { ...current, assetId: assets[0]?.asset_id ?? "" },
    );
  }, [assets]);

  useEffect(() => {
    if (!strategyId) {
      setStrategy(null);
      return;
    }
    let active = true;
    getStrategy(strategyId)
      .then((loaded) => {
        if (!active) {
          return;
        }
        setStrategy(loaded);
        setVersion((current) =>
          loaded.versions.some((item) => item.version === current) ? current : loaded.latest_version,
        );
      })
      .catch((error) => {
        if (active) {
          setMessage(errorText(error));
        }
      });
    return () => {
      active = false;
    };
  }, [strategyId]);

  useEffect(() => {
    const saved = strategy?.versions.find((item) => item.version === version);
    setRows(saved ? rangeRows(saved) : []);
    setPreview(null);
  }, [strategy, version]);

  const jobId = job?.job_id ?? null;
  const running = job !== null && isActive(job);
  useEffect(() => {
    if (jobId === null || !running) {
      return;
    }
    const timer = window.setInterval(() => {
      getGrid(jobId)
        .then((loaded) => {
          setJob(loaded);
          if (!isActive(loaded)) {
            void listGrids().then(setJobs);
          }
        })
        .catch(() => setMessage("Die API antwortet nicht."));
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [jobId, running]);

  function changeForm(patch: Partial<OptimizerForm>) {
    setForm({ ...form, ...patch });
    setPreview(null);
  }

  function changeRow(index: number, patch: Partial<RangeRow>) {
    setRows(rows.map((row, at) => (at === index ? { ...row, ...patch } : row)));
    setPreview(null);
  }

  function body() {
    return gridBody(strategyId, version, form, rows);
  }

  async function runCheck(): Promise<GridPreview | null> {
    setBusy(true);
    try {
      const result = await checkGrid(body());
      setPreview(result);
      setMessage("");
      return result;
    } catch (error) {
      setPreview(null);
      setMessage(errorText(error));
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function start(event: FormEvent) {
    event.preventDefault();
    const checked = await runCheck();
    if (checked === null) {
      return;
    }
    setBusy(true);
    try {
      const started = await startGrid(body());
      setJob(started);
      setJobs(await listGrids());
      setMessage(`Optimierung mit ${started.total} Kandidaten gestartet.`);
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  async function openJob(jobIdToOpen: string) {
    try {
      setJob(await getGrid(jobIdToOpen));
    } catch (error) {
      setMessage(errorText(error));
    }
  }

  async function openCandidate(candidate: number) {
    if (job === null) {
      return;
    }
    setBusy(true);
    setMessage("Backtest des Kandidaten läuft.");
    try {
      const created = await backtestCandidate(job.job_id, candidate);
      navigate(`/backtesting?run=${encodeURIComponent(created.run.run_id)}`);
    } catch (error) {
      setMessage(errorText(error));
      setBusy(false);
    }
  }

  const selectedNotes = strategy?.versions.find((item) => item.version === version)?.notes ?? "";

  const assetLabel = (assetId: string) =>
    assets.find((asset) => asset.asset_id === assetId)?.symbol ?? assetId;

  if (strategies.length === 0) {
    return (
      <div className="optimizer">
        {message ? <p className="builder-message">{message}</p> : null}
        <p className="builder-note">
          Optimiert werden gespeicherte Strategie-Versionen. Speichere den Entwurf zuerst im Tab
          „Bearbeiten“ als Strategie oder lege drei Beispielstrategien an.
        </p>
        <div className="optimizer-actions">
          <button type="button" onClick={() => void createExamples()} disabled={busy}>
            Beispiele hinzufügen
          </button>
        </div>
        <JobList jobs={jobs} assetLabel={assetLabel} onOpen={(id) => void openJob(id)} />
      </div>
    );
  }

  return (
    <div className="optimizer">
      {message ? <p className="builder-message">{message}</p> : null}
      <form className="optimizer-form" onSubmit={(event) => void start(event)}>
        <fieldset>
          <legend>Strategie und Daten</legend>
          <label>
            Strategie
            <select value={strategyId} onChange={(event) => setStrategyId(event.target.value)}>
              {strategies.map((item) => (
                <option key={item.strategy_id} value={item.strategy_id}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Version
            <select value={version} onChange={(event) => setVersion(Number(event.target.value))}>
              {(strategy?.versions ?? []).map((item) => (
                <option key={item.version} value={item.version} title={item.notes}>
                  v{item.version}
                  {item.notes ? ` · ${shortNote(item.notes)}` : ""}
                </option>
              ))}
            </select>
          </label>
          {selectedNotes ? <p className="builder-note optimizer-notes">{selectedNotes}</p> : null}
          <label>
            Asset
            <select
              value={form.assetId}
              onChange={(event) => changeForm({ assetId: event.target.value })}
            >
              {assets.map((asset) => (
                <option key={asset.asset_id} value={asset.asset_id}>
                  {asset.symbol} · {asset.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Von
            <input
              type="date"
              value={form.start}
              onChange={(event) => changeForm({ start: event.target.value })}
            />
          </label>
          <label>
            Bis
            <input
              type="date"
              value={form.end}
              onChange={(event) => changeForm({ end: event.target.value })}
            />
          </label>
          <div className="optimizer-modes">
            {DATA_MODES.map(([mode, label, hint]) => (
              <label key={mode} className="check" title={hint}>
                <input
                  type="radio"
                  name="data-mode"
                  checked={form.dataMode === mode}
                  onChange={() => changeForm({ dataMode: mode })}
                />
                {label}
              </label>
            ))}
            <p className="builder-note">
              {DATA_MODES.find(([mode]) => mode === form.dataMode)?.[2]}
            </p>
          </div>
        </fieldset>

        <fieldset>
          <legend>Größe, Kosten und Ziel</legend>
          <label>
            Größe
            <select
              value={form.sizingMethod}
              onChange={(event) =>
                changeForm({ sizingMethod: event.target.value as TestRunForm["sizingMethod"] })
              }
            >
              {SIZING.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            {form.sizingMethod === "fixed_units"
              ? "Stück"
              : form.sizingMethod === "fixed_amount"
                ? "Betrag"
                : "Prozent"}
            <input
              value={form.sizingValue}
              onChange={(event) => changeForm({ sizingValue: event.target.value })}
            />
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={form.compounding}
              onChange={(event) => changeForm({ compounding: event.target.checked })}
            />
            Compounding
          </label>
          <label>
            Kosten
            <select
              value={form.costPreset}
              onChange={(event) =>
                changeForm({ costPreset: event.target.value as TestRunForm["costPreset"] })
              }
            >
              <option value="zero">Keine Kosten</option>
              <option value="trade_republic">Trade Republic</option>
              <option value="ing">ING</option>
            </select>
          </label>
          <label>
            Sortieren nach
            <select
              value={form.metric}
              onChange={(event) =>
                changeForm({
                  metric: event.target.value,
                  direction: defaultDirection(event.target.value),
                })
              }
            >
              {METRICS.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Richtung
            <select
              value={form.direction}
              onChange={(event) =>
                changeForm({ direction: event.target.value === "minimize" ? "minimize" : "maximize" })
              }
            >
              <option value="maximize">Höchster Wert zuerst</option>
              <option value="minimize">Niedrigster Wert zuerst</option>
            </select>
          </label>
        </fieldset>

        <fieldset>
          <legend>Suchverfahren</legend>
          <div className="optimizer-modes">
            {ALGORITHMS.map(([algorithm, label, hint]) => (
              <label key={algorithm} className="check" title={hint}>
                <input
                  type="radio"
                  name="algorithm"
                  checked={form.algorithm === algorithm}
                  onChange={() => changeForm({ algorithm })}
                />
                {label}
              </label>
            ))}
            <p className="builder-note">
              {ALGORITHMS.find(([algorithm]) => algorithm === form.algorithm)?.[2]}
            </p>
          </div>
          {form.algorithm === "tpe" ? (
            <>
              <label title="Anzahl der Kandidaten, 2 bis 5000">
                Budget
                <input
                  type="number"
                  min={2}
                  max={5000}
                  value={form.budget}
                  onChange={(event) => changeForm({ budget: event.target.value })}
                />
              </label>
              {SEED_MODES.map(([mode, label]) => (
                <label key={mode} className="check">
                  <input
                    type="radio"
                    name="seed-mode"
                    checked={form.seedMode === mode}
                    onChange={() => changeForm({ seedMode: mode })}
                  />
                  {label}
                </label>
              ))}
              {form.seedMode === "fixed" ? (
                <label title="Gleicher Seed und gleiche Eingaben ergeben dieselbe Suche">
                  Seed
                  <input
                    type="number"
                    min={0}
                    value={form.seed}
                    onChange={(event) => changeForm({ seed: event.target.value })}
                  />
                </label>
              ) : null}
            </>
          ) : null}
        </fieldset>

        <fieldset className="optimizer-ranges">
          <legend>Suchbereich</legend>
          <table>
            <thead>
              <tr>
                <th>Parameter</th>
                <th title="Wird in der Suche variiert">Variieren</th>
                <th>Min</th>
                <th>Max</th>
                <th>Schritt</th>
                <th>Version erlaubt</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row, index) => {
                const numeric = row.kind !== "boolean";
                return (
                  <tr key={row.name}>
                    <td>
                      <code>{row.name}</code>
                    </td>
                    <td>
                      <input
                        type="checkbox"
                        checked={row.enabled}
                        onChange={(event) => changeRow(index, { enabled: event.target.checked })}
                      />
                    </td>
                    {(["minimum", "maximum", "step"] as const).map((field) => (
                      <td key={field}>
                        <input
                          value={numeric ? row[field] : ""}
                          disabled={!numeric || !row.enabled}
                          onChange={(event) => changeRow(index, { [field]: event.target.value })}
                        />
                      </td>
                    ))}
                    <td className="builder-note">
                      {numeric
                        ? `${row.base.minimum} … ${row.base.maximum}, Schritt ${row.base.step}`
                        : "Ja und Nein"}
                      {row.enabled ? "" : ` · fest auf ${row.base.default}`}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="builder-note">
            Der Bereich muss auf dem Raster der Version liegen. Ein abgeschalteter Parameter behält
            seinen Standardwert.
          </p>
        </fieldset>

        <div className="optimizer-actions">
          <button type="button" onClick={() => void runCheck()} disabled={busy || !version}>
            Kandidaten prüfen
          </button>
          <button type="submit" disabled={busy || !version || !form.assetId || running}>
            Optimierung starten
          </button>
          {preview ? (
            <span className="builder-ok">
              {previewText(preview)} · {preview.daily_bars} Tagesbars · {day(preview.period_start)} bis {day(preview.period_end)}
              {preview.holdout_start ? ` · Holdout ab ${day(preview.holdout_start)}` : ""}
            </span>
          ) : null}
        </div>
      </form>

      {job ? (
        <JobDetail
          job={job}
          assetLabel={assetLabel}
          busy={busy}
          onOpenCandidate={(candidate) => void openCandidate(candidate)}
        />
      ) : null}

      <JobList jobs={jobs} assetLabel={assetLabel} onOpen={(id) => void openJob(id)} />
    </div>
  );
}

function JobDetail({
  job,
  assetLabel,
  busy,
  onOpenCandidate,
}: {
  job: GridJob;
  assetLabel: (assetId: string) => string;
  busy: boolean;
  onOpenCandidate: (candidate: number) => void;
}) {
  const metrics = [job.metric, ...SHOWN_METRICS.filter((metric) => metric !== job.metric)];
  return (
    <section className="optimizer-job">
      <h2>
        {job.strategy_name} v{job.strategy_version} · {assetLabel(job.asset_id)} ·{" "}
        {dataModeLabel(job.data_mode)}
      </h2>
      <p>
        {statusLabel(job)} · {progressText(job)}
        {job.failed_candidates > 0 ? ` · ${job.failed_candidates} Kandidaten mit Fehler` : ""}
      </p>
      <progress max={100} value={progress(job)} />
      {job.error ? <p className="builder-message">{errorLabel(job.error)}</p> : null}
      <p className="builder-note">{algorithmText(job)}.</p>
      <p className="builder-note">
        Sortiert nach {metricLabel(job.metric)},{" "}
        {job.direction === "maximize" ? "höchster Wert zuerst" : "niedrigster Wert zuerst"}. Zeitraum{" "}
        {day(job.period_start)} bis {day(job.period_end)}.
      </p>
      {job.top.length > 0 ? (
        <table className="optimizer-top">
          <thead>
            <tr>
              <th>Rang</th>
              <th>Parameter</th>
              {metrics.map((metric) => (
                <th key={metric}>{metricLabel(metric)}</th>
              ))}
              <th />
            </tr>
          </thead>
          <tbody>
            {job.top.map((candidate, index) => (
              <tr key={candidate.candidate}>
                <td>{index + 1}</td>
                <td>{valuesText(candidate)}</td>
                {candidate.error ? (
                  <td colSpan={metrics.length} className="builder-message">
                    {candidate.error}
                  </td>
                ) : (
                  metrics.map((metric) => (
                    <td key={metric}>{metricText(metric, candidate.metrics[metric])}</td>
                  ))
                )}
                <td>
                  <button
                    type="button"
                    disabled={busy || candidate.error !== null}
                    onClick={() => onOpenCandidate(candidate.candidate)}
                  >
                    Als Backtest öffnen
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="builder-note">Noch keine Ergebnisse.</p>
      )}
    </section>
  );
}

function JobList({
  jobs,
  assetLabel,
  onOpen,
}: {
  jobs: GridJob[];
  assetLabel: (assetId: string) => string;
  onOpen: (jobId: string) => void;
}) {
  if (jobs.length === 0) {
    return null;
  }
  return (
    <section className="optimizer-history">
      <h2>Frühere Optimierungen</h2>
      <table>
        <thead>
          <tr>
            <th>Erstellt</th>
            <th>Strategie</th>
            <th>Asset</th>
            <th>Daten</th>
            <th>Verfahren</th>
            <th>Ziel</th>
            <th>Status</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {jobs.map((item) => (
            <tr key={item.job_id}>
              <td>{new Date(item.created_at).toLocaleString("de-DE")}</td>
              <td>
                {item.strategy_name} v{item.strategy_version}
              </td>
              <td>{assetLabel(item.asset_id)}</td>
              <td>{item.data_mode === "train" ? "Nur Train" : "Gesamt"}</td>
              <td>{item.algorithm === "tpe" ? `TPE · Seed ${item.seed}` : "Raster"}</td>
              <td>{metricLabel(item.metric)}</td>
              <td>
                {statusLabel(item)} · {item.done}/{item.total}
              </td>
              <td>
                <button type="button" onClick={() => onOpen(item.job_id)}>
                  Anzeigen
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function shortNote(notes: string): string {
  return notes.length > 32 ? `${notes.slice(0, 31)}…` : notes;
}

function day(value: string): string {
  return new Date(value).toLocaleDateString("de-DE", { timeZone: "UTC" });
}

function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Die API antwortet nicht.";
  }
  try {
    const body = JSON.parse(error.message) as { detail?: unknown };
    if (typeof body.detail === "string") {
      return body.detail;
    }
  } catch {
    return error.message || "Die Anfrage wurde abgelehnt.";
  }
  return error.message || "Die Anfrage wurde abgelehnt.";
}
