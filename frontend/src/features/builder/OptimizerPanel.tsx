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
  listCandidates,
  listExperiments,
  listGrids,
  openEdge,
  saveExperiment,
  updateExperiment,
  type Experiment,
  openHoldout,
  openMonteCarlo,
  openWalkForward,
  startGrid,
  type GridJob,
  type GridPreview,
} from "../../services/optimizer";
import type { Origin, TestRunForm } from "./builderModel";
import { OptimizerCharts } from "./OptimizerCharts";
import type { VisualPoint } from "./optimizerVisual";
import {
  ALGORITHMS,
  BOUNDS,
  DATA_MODES,
  DEFAULT_BUDGET,
  METRICS,
  SEED_MODES,
  algorithmText,
  constraintStatusLabel,
  constraintText,
  dataModeLabel,
  defaultDirection,
  errorLabel,
  gridBody,
  isActive,
  isPercent,
  metricLabel,
  metricText,
  newConstraint,
  newTerm,
  objectiveText,
  previewText,
  progress,
  progressText,
  rangeRows,
  resultMetrics,
  statusLabel,
  valuesText,
  type ConstraintRow,
  type OptimizerForm,
  type RangeRow,
} from "./optimizerModel";
import type { Bound, ObjectiveTerm } from "../../services/optimizer";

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
    terms: [{ metric: "net_profit", direction: "maximize", weight: "1" }],
    constraints: [],
    algorithm: "grid",
    budget: DEFAULT_BUDGET,
    seedMode: "fixed",
    seed: "0",
  });
  const [preview, setPreview] = useState<GridPreview | null>(null);
  const [jobs, setJobs] = useState<GridJob[]>([]);
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [job, setJob] = useState<GridJob | null>(null);
  const [points, setPoints] = useState<VisualPoint[]>([]);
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
    listExperiments()
      .then((loaded) => {
        if (active) {
          setExperiments(loaded);
        }
      })
      .catch((error) => {
        if (active && !(error instanceof ApiError && error.status === 404)) {
          setMessage(errorText(error));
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
  const finished = job?.status === "done";
  const running = job !== null && isActive(job);
  const walkStatus = job?.walk_forward?.status ?? null;
  const walking = walkStatus === "queued" || walkStatus === "running";
  useEffect(() => {
    if (jobId === null || !finished) {
      setPoints([]);
      return;
    }
    let active = true;
    listCandidates(jobId)
      .then((rows) => {
        if (active) {
          setPoints(rows.map((row) => ({ ...row, score: Number(row.score) })));
        }
      })
      .catch((error) => {
        if (active) {
          setMessage(errorText(error));
        }
      });
    return () => {
      active = false;
    };
  }, [jobId, finished]);
  useEffect(() => {
    if (jobId === null || (!running && !walking)) {
      return;
    }
    const timer = window.setInterval(() => {
      getGrid(jobId)
        .then((loaded) => {
          setJob(loaded);
          const loadedWalk = loaded.walk_forward?.status;
          const loadedWalking = loadedWalk === "queued" || loadedWalk === "running";
          if (!isActive(loaded) && !loadedWalking) {
            void listGrids().then(setJobs);
          }
        })
        .catch(() => setMessage("Die API antwortet nicht."));
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [jobId, running, walking]);

  function changeForm(patch: Partial<OptimizerForm>) {
    setForm({ ...form, ...patch });
    setPreview(null);
  }

  function changeTerm(index: number, patch: Partial<ObjectiveTerm>) {
    changeForm({
      terms: form.terms.map((term, at) => (at === index ? { ...term, ...patch } : term)),
    });
  }

  function changeConstraint(index: number, patch: Partial<ConstraintRow>) {
    changeForm({
      constraints: form.constraints.map((item, at) =>
        at === index ? { ...item, ...patch } : item,
      ),
    });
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

  async function openLockedHoldout() {
    if (job === null) {
      return;
    }
    setBusy(true);
    try {
      setJob(await openHoldout(job.job_id));
      setMessage("Holdout gespeichert.");
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  async function startWalkForward() {
    if (job === null) {
      return;
    }
    setBusy(true);
    try {
      setJob(await openWalkForward(job.job_id));
      setMessage("Walk-Forward gestartet.");
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  async function startMonteCarlo() {
    if (job === null) {
      return;
    }
    setBusy(true);
    try {
      setJob(await openMonteCarlo(job.job_id));
      setMessage("Monte Carlo gespeichert.");
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  async function startEdge() {
    if (job === null) {
      return;
    }
    setBusy(true);
    try {
      setJob(await openEdge(job.job_id));
      setMessage("Edge-Test gespeichert.");
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  async function keepExperiment() {
    if (job === null) {
      return;
    }
    setBusy(true);
    setMessage("Experiment wird gesichert.");
    try {
      await saveExperiment(job.job_id);
      setMessage("Experiment gesichert.");
      setReload((value) => value + 1);
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  async function changeExperiment(id: string, name: string, notes: string, tags: string[]) {
    setBusy(true);
    try {
      await updateExperiment(id, name, notes, tags);
      setMessage("Experiment aktualisiert.");
      setReload((value) => value + 1);
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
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
        <ExperimentList
          experiments={experiments}
          assetLabel={assetLabel}
          busy={busy}
          onUpdate={(id, name, notes, tags) => void changeExperiment(id, name, notes, tags)}
        />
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
          <p className="builder-note">
            Recherche-Universum. Watchlist und Chart zeigen weiterhin alle Titel.
          </p>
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
          <legend>Größe und Kosten</legend>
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
        </fieldset>

        <fieldset className="optimizer-goal">
          <legend>Ziel und Bedingungen</legend>
          <table>
            <thead>
              <tr>
                <th>Kennzahl im Ziel</th>
                <th>Richtung</th>
                <th>Gewicht</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {form.terms.map((term, index) => (
                <tr key={index}>
                  <td>
                    <select
                      value={term.metric}
                      onChange={(event) =>
                        changeTerm(index, {
                          metric: event.target.value,
                          direction: defaultDirection(event.target.value),
                        })
                      }
                    >
                      {METRICS.map(([value, label]) => (
                        <option
                          key={value}
                          value={value}
                          disabled={form.terms.some(
                            (other, at) => at !== index && other.metric === value,
                          )}
                        >
                          {label}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <select
                      value={term.direction}
                      onChange={(event) =>
                        changeTerm(index, {
                          direction: event.target.value === "minimize" ? "minimize" : "maximize",
                        })
                      }
                    >
                      <option value="maximize">Hoch ist besser</option>
                      <option value="minimize">Niedrig ist besser</option>
                    </select>
                  </td>
                  <td>
                    <input
                      value={term.weight}
                      onChange={(event) => changeTerm(index, { weight: event.target.value })}
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      disabled={form.terms.length === 1}
                      onClick={() => changeForm({ terms: form.terms.filter((_, at) => at !== index) })}
                    >
                      Entfernen
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <button
            type="button"
            disabled={newTerm(form.terms) === null}
            onClick={() => {
              const added = newTerm(form.terms);
              if (added) {
                changeForm({ terms: [...form.terms, added] });
              }
            }}
          >
            Kennzahl hinzufügen
          </button>
          <p className="builder-note">
            Score: Je Kennzahl bekommt jeder Kandidat seinen Rang im Lauf, 0 für den schlechtesten
            und 1 für den besten; ohne Wert zählt er als schlechtester. Der Score ist der gewichtete
            Mittelwert dieser Ränge.
          </p>

          <table>
            <thead>
              <tr>
                <th>Harte Bedingung</th>
                <th>Grenze</th>
                <th>Wert</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {form.constraints.map((constraint, index) => (
                <tr key={index}>
                  <td>
                    <select
                      value={constraint.metric}
                      onChange={(event) => changeConstraint(index, { metric: event.target.value })}
                    >
                      {METRICS.map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <select
                      value={constraint.bound}
                      onChange={(event) =>
                        changeConstraint(index, { bound: event.target.value as Bound })
                      }
                    >
                      {BOUNDS.map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <input
                      value={constraint.limit}
                      onChange={(event) => changeConstraint(index, { limit: event.target.value })}
                    />
                    {isPercent(constraint.metric) ? " %" : ""}
                  </td>
                  <td>
                    <button
                      type="button"
                      onClick={() =>
                        changeForm({
                          constraints: form.constraints.filter((_, at) => at !== index),
                        })
                      }
                    >
                      Entfernen
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <button
            type="button"
            onClick={() => changeForm({ constraints: [...form.constraints, newConstraint()] })}
          >
            Bedingung hinzufügen
          </button>
          <p className="builder-note">
            Ein Kandidat ist gültig, wenn er alle Bedingungen erfüllt; fehlt der Wert einer Kennzahl,
            gilt die Bedingung als nicht erfüllt. Gültige Kandidaten stehen vorn. Bei 60/20/20 wählt
            die Validation unter den gültigen Top 5 den besten Validation-Score. Beim gesamten Zeitraum
            gewinnt der gültige Top-Kandidat mit dem besten Score seiner getesteten Raster-Nachbarn.
          </p>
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
              {previewText(preview)} · {preview.daily_bars} Tagesbars · {day(preview.period_start)} bis{" "}
              {day(preview.period_end)}
              {preview.split
                ? ` · Validation ${preview.split.validation_bars} · Test ${preview.split.test_bars} gesperrt ab ${day(preview.split.test_start)}`
                : ""}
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
          onHoldout={() => void openLockedHoldout()}
          onWalk={() => void startWalkForward()}
          onMonte={() => void startMonteCarlo()}
          onEdge={() => void startEdge()}
          saved={experiments.some((item) => item.job_id === job.job_id)}
          onSave={() => void keepExperiment()}
        />
      ) : null}
      {points.length > 0 ? (
        <OptimizerCharts
          points={points}
          recommended={job?.recommendation?.candidate ?? null}
          busy={busy}
          onOpen={(candidate) => void openCandidate(candidate)}
        />
      ) : null}

      <JobList jobs={jobs} assetLabel={assetLabel} onOpen={(id) => void openJob(id)} />
      <ExperimentList
        experiments={experiments}
        assetLabel={assetLabel}
        busy={busy}
        onUpdate={(id, name, notes, tags) => void changeExperiment(id, name, notes, tags)}
      />
    </div>
  );
}

function JobDetail({
  job,
  assetLabel,
  busy,
  onOpenCandidate,
  onHoldout,
  onWalk,
  onMonte,
  onEdge,
  saved,
  onSave,
}: {
  job: GridJob;
  assetLabel: (assetId: string) => string;
  busy: boolean;
  onOpenCandidate: (candidate: number) => void;
  onHoldout: () => void;
  onWalk: () => void;
  onMonte: () => void;
  onEdge: () => void;
  saved: boolean;
  onSave: () => void;
}) {
  const metrics = resultMetrics(job, SHOWN_METRICS);
  const recommended = job.recommendation;
  const recommendedRank = job.top.findIndex((item) => item.candidate === recommended?.candidate);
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
        Ziel: {objectiveText(job.objective)}.{" "}
        {job.constraints.length > 0
          ? `Bedingungen: ${job.constraints.map(constraintText).join("; ")}. `
          : "Keine harten Bedingungen. "}
        Zeitraum {day(job.period_start)} bis {day(job.period_end)}.
      </p>
      {job.done > 0 ? (
        <p className="builder-note">
          {job.valid_candidates} von {job.done} Kandidaten erfüllen alle Bedingungen.
        </p>
      ) : null}
      {recommended && recommendedRank >= 0 ? (
        <p className="builder-ok">
          {recommended.basis === "validation"
            ? `Empfohlen nach Validation: Rang ${recommendedRank + 1} (${valuesText(job.top[recommendedRank])}). Validation-Score ${recommended.validation_score}.`
            : `Empfohlen: Rang ${recommendedRank + 1} (${valuesText(job.top[recommendedRank])}). Stabilität ${recommended.stability} aus dem Kandidaten und ${recommended.neighbours === 1 ? "1 getestetem Nachbarn" : `${recommended.neighbours} getesteten Nachbarn`}.`}
        </p>
      ) : job.top.length > 0 ? (
        <p className="builder-message">
          Keine Empfehlung: Unter den Top 5 erfüllt kein Kandidat alle Bedingungen.
        </p>
      ) : null}
      {job.top.length > 0 ? (
        <table className="optimizer-top">
          <thead>
            <tr>
              <th>Rang</th>
              <th>Parameter</th>
              <th title="Gewichteter Mittelwert der Ränge auf dem Train, 0 bis 1">Score</th>
              {job.split ? (
                <th title="Score auf den mittleren 20 %, Indikatoren mit Train als Warmup">
                  Validation
                </th>
              ) : null}
              {job.constraints.length > 0 ? <th>Bedingungen</th> : null}
              {metrics.map((metric) => (
                <th key={metric}>{metricLabel(metric)}</th>
              ))}
              <th />
            </tr>
          </thead>
          <tbody>
            {job.top.map((candidate, index) => (
              <tr
                key={candidate.candidate}
                className={
                  candidate.candidate === recommended?.candidate
                    ? "optimizer-recommended"
                    : candidate.valid
                      ? undefined
                      : "optimizer-invalid"
                }
              >
                <td>
                  {index + 1}
                  {candidate.candidate === recommended?.candidate ? " · Empfohlen" : ""}
                </td>
                <td>{valuesText(candidate)}</td>
                <td>{candidate.score}</td>
                {job.split ? (
                  <td>
                    {candidate.validation_error
                      ? candidate.validation_error
                      : candidate.validation_score === null
                        ? "–"
                        : `${candidate.validation_score}${candidate.validation_valid ? "" : " · ungültig"}`}
                  </td>
                ) : null}
                {job.constraints.length > 0 ? (
                  <td>
                    {candidate.constraints
                      .map((status, at) =>
                        status === "satisfied"
                          ? null
                          : `${metricLabel(job.constraints[at].metric)} ${constraintStatusLabel(status)}`,
                      )
                      .filter((text) => text !== null)
                      .join(", ") || "alle erfüllt"}
                  </td>
                ) : null}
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
      {job.split && job.status === "done" ? (
        job.oos ? (
          <div className="optimizer-holdout">
            <h2>Holdout</h2>
            {job.oos.error ? (
              <p className="builder-message">{job.oos.error}</p>
            ) : (
              <p>
                {metrics
                  .map(
                    (metric) =>
                      `${metricLabel(metric)} ${metricText(metric, job.oos?.metrics?.[metric])}`,
                  )
                  .join(" · ")}
              </p>
            )}
            <p className="builder-note">
              Gespeichert für den empfohlenen Kandidaten, {job.split.test_bars} Test-Bars ab{" "}
              {day(job.split.test_start)}. Train und Validation waren nur Warmup.
            </p>
          </div>
        ) : recommended?.basis === "validation" ? (
          <div className="optimizer-holdout">
            <button type="button" disabled={busy} onClick={onHoldout}>
              Holdout prüfen
            </button>
            <p className="builder-note">
              Wertet nur den empfohlenen Kandidaten auf den letzten {job.split.test_bars} Tagesbars
              aus und speichert das Ergebnis. Die anderen Kandidaten bleiben gesperrt.
            </p>
          </div>
        ) : null
      ) : null}
      <WalkForwardPanel job={job} metrics={metrics} busy={busy} onStart={onWalk} />
      <MonteCarloPanel job={job} busy={busy} onStart={onMonte} />
      <EdgePanel job={job} busy={busy} onStart={onEdge} />
      {job.status === "done" && recommended ? (
        saved ? (
          <p className="builder-ok">Als Experiment gesichert.</p>
        ) : (
          <div className="optimizer-experiments">
            <button type="button" disabled={busy} onClick={onSave}>
              Als Experiment sichern
            </button>
          </div>
        )
      ) : job.status === "done" ? (
        <p className="builder-note">Ohne empfohlenen Kandidaten gibt es kein Experiment.</p>
      ) : null}
    </section>
  );
}

function WalkForwardPanel({
  job,
  metrics,
  busy,
  onStart,
}: {
  job: GridJob;
  metrics: readonly string[];
  busy: boolean;
  onStart: () => void;
}) {
  if (job.status !== "done") {
    return null;
  }
  const walk = job.walk_forward;
  return (
    <div className="optimizer-walk">
      <h2>Walk-Forward</h2>
      {walk === null || walk.status === "failed" ? (
        <>
          {walk?.error ? <p className="builder-message">{walk.error}</p> : null}
          <button type="button" disabled={busy} onClick={onStart}>
            {walk?.status === "failed" ? "Walk-Forward erneut prüfen" : "Walk-Forward prüfen"}
          </button>
          <p className="builder-note">
            Drei rollierende Falten. Jede sucht auf ihrem In-Sample neu und handelt nur das
            folgende Fenster. Das In-Sample ist etwa doppelt so lang. Ein gesperrter Test bleibt
            außen vor.
          </p>
        </>
      ) : walk.status === "queued" || walk.status === "running" ? (
        <p>Walk-Forward läuft · {walk.progress} von 3 Falten fertig</p>
      ) : (
        <>
          <p>
            {walk.mean_oos_score === null
              ? "Keine Falte hat ein Out-of-Sample-Ergebnis."
              : `Mittlerer Out-of-Sample-Score ${walk.mean_oos_score} aus ${
                  walk.folds.filter((fold) => fold.oos_score !== null).length
                } Falten. In-Sample ${walk.train_bars} Bars, Out-of-Sample ${walk.oos_bars} Bars.`}
          </p>
          <p className="builder-note">
            Der Out-of-Sample-Score reiht das Fenster in die In-Sample-Kandidaten derselben Falte
            ein, 0 ist der schlechteste und 1 der beste.
          </p>
          <table>
            <thead>
              <tr>
                <th>Falte</th>
                <th>In-Sample</th>
                <th>Out-of-Sample</th>
                <th>Parameter</th>
                <th>Train-Score</th>
                <th>OOS-Score</th>
                {metrics.map((metric) => (
                  <th key={metric}>{metricLabel(metric)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {walk.folds.map((fold) => (
                <tr key={fold.fold} className={fold.oos_valid === false ? "optimizer-invalid" : undefined}>
                  <td>{fold.fold}</td>
                  <td>
                    {day(fold.train_start)} – {day(fold.train_end)}
                  </td>
                  <td>
                    {day(fold.test_start)} – {day(fold.test_end)}
                  </td>
                  <td>{fold.error ?? parameterText(fold.values)}</td>
                  <td>{fold.train_score ?? "–"}</td>
                  <td>
                    {fold.oos_error
                      ? fold.oos_error
                      : fold.oos_score === null
                        ? "–"
                        : `${fold.oos_score}${fold.oos_valid ? "" : " · ungültig"}`}
                  </td>
                  {fold.oos_error || fold.error ? (
                    <td colSpan={metrics.length} />
                  ) : (
                    metrics.map((metric) => (
                      <td key={metric}>{metricText(metric, fold.oos_metrics?.[metric])}</td>
                    ))
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  );
}

function EdgePanel({
  job,
  busy,
  onStart,
}: {
  job: GridJob;
  busy: boolean;
  onStart: () => void;
}) {
  if (job.status !== "done") {
    return null;
  }
  const edge = job.edge;
  const peak = edge === null ? 1 : Math.max(...edge.bins.map((bin) => bin.count), 1);
  return (
    <div className="optimizer-edge">
      <h2>Edge</h2>
      {edge === null ? (
        job.recommendation === null ? (
          <p className="builder-note">Ohne empfohlenen Kandidaten gibt es keine Null.</p>
        ) : (
          <>
            <button type="button" disabled={busy} onClick={onStart}>
              Edge prüfen
            </button>
            <p className="builder-note">
              Jede geschlossene Position des empfohlenen Kandidaten behält ihren Betrag und
              bekommt 5.000-mal ein zufälliges Vorzeichen. Der Anteil sagt, wie oft so ein
              Zufallslauf mindestens so gut war wie die echte Summe. Eine offene Position am
              Ende zählt nicht. Der gesperrte Test bleibt zu.
            </p>
          </>
        )
      ) : edge.null_ending === null ? (
        <p className="builder-message">{edge.error ?? "Keine Nullverteilung."}</p>
      ) : (
        <>
          <p>
            {edge.trades} geschlossene Positionen, {edge.simulations} Ziehungen. Mindestens so
            gut: {asPercent(edge.at_least_as_good)}. Echtes Endkapital der geschlossenen
            Positionen: {asMoney(edge.observed)}.
          </p>
          <p>
            {`Null-Endkapital: schlechtestes ${asMoney(edge.null_ending.minimum)} · 5 % ${asMoney(edge.null_ending.p05)} · Median ${asMoney(edge.null_ending.p50)} · 95 % ${asMoney(edge.null_ending.p95)} · bestes ${asMoney(edge.null_ending.maximum)}`}
          </p>
          <div>
            {edge.bins.map((bin) => (
              <div key={`${bin.low}-${bin.high}`} className="optimizer-edge-bin">
                <span>
                  {asMoney(bin.low)} – {asMoney(bin.high)}
                </span>
                <span className="optimizer-rank-track">
                  <span
                    className="optimizer-rank-bar"
                    style={{ width: `${(bin.count / peak) * 100}%` }}
                  />
                </span>
                <span>{bin.count}</span>
              </div>
            ))}
          </div>
          <p className="builder-note">
            Verteilung der Null. Der Anteil ist kein Urteil „signifikant“.
          </p>
        </>
      )}
    </div>
  );
}

function MonteCarloPanel({
  job,
  busy,
  onStart,
}: {
  job: GridJob;
  busy: boolean;
  onStart: () => void;
}) {
  if (job.status !== "done") {
    return null;
  }
  const monte = job.monte_carlo;
  const peak =
    monte === null ? 1 : Math.max(...monte.bins.map((bin) => bin.count), 1);
  return (
    <div className="optimizer-monte">
      <h2>Monte Carlo</h2>
      {monte === null ? (
        job.recommendation === null ? (
          <p className="builder-note">Ohne empfohlenen Kandidaten gibt es keine Stichprobe.</p>
        ) : (
          <>
            <button type="button" disabled={busy} onClick={onStart}>
              Monte Carlo prüfen
            </button>
            <p className="builder-note">
              Zieht die geschlossenen Positionen des empfohlenen Kandidaten auf dem Suchfenster
              5.000-mal mit Zurücklegen. Das Startkapital ist das des Backtests. Eine offene
              Position am Ende zählt nicht. Der gesperrte Test bleibt zu.
            </p>
          </>
        )
      ) : monte.ending === null || monte.max_drawdown === null ? (
        <p className="builder-message">{monte.error ?? "Keine Verteilung."}</p>
      ) : (
        <>
          <p>
            {monte.trades} geschlossene Positionen, {monte.simulations} Ziehungen.
            Verlustwahrscheinlichkeit {asPercent(monte.loss_probability)}.
          </p>
          <p>
            {`Endkapital: schlechtestes ${asMoney(monte.ending.minimum)} · 5 % ${asMoney(monte.ending.p05)} · Median ${asMoney(monte.ending.p50)} · 95 % ${asMoney(monte.ending.p95)} · bestes ${asMoney(monte.ending.maximum)}`}
          </p>
          <p>
            {`Max. Drawdown: kleinster ${asPercent(monte.max_drawdown.minimum)} · 5 % ${asPercent(monte.max_drawdown.p05)} · Median ${asPercent(monte.max_drawdown.p50)} · 95 % ${asPercent(monte.max_drawdown.p95)} · größter ${asPercent(monte.max_drawdown.maximum)}`}
          </p>
          <div>
            {monte.bins.map((bin) => (
              <div key={`${bin.low}-${bin.high}`} className="optimizer-monte-bin">
                <span>
                  {asMoney(bin.low)} – {asMoney(bin.high)}
                </span>
                <span className="optimizer-rank-track">
                  <span
                    className="optimizer-rank-bar"
                    style={{ width: `${(bin.count / peak) * 100}%` }}
                  />
                </span>
                <span>{bin.count}</span>
              </div>
            ))}
          </div>
          <p className="builder-note">
            Verteilung des Endkapitals. Das ist eine Stichprobe, kein Signifikanztest.
          </p>
        </>
      )}
    </div>
  );
}

function asMoney(value: string | null): string {
  if (value === null) {
    return "–";
  }
  const number = Number(value);
  return Number.isFinite(number) ? number.toFixed(2) : value;
}

function asScore(value: string | null): string {
  if (value === null) {
    return "–";
  }
  const number = Number(value);
  return Number.isFinite(number) ? number.toFixed(4) : value;
}

function asPercent(value: string | null): string {
  if (value === null) {
    return "–";
  }
  const number = Number(value);
  return Number.isFinite(number) ? `${(number * 100).toFixed(2)} %` : value;
}

function parameterText(values: Record<string, number | string | boolean> | null): string {
  if (values === null) {
    return "–";
  }
  return Object.entries(values)
    .map(([name, value]) => `${name} = ${typeof value === "boolean" ? (value ? "Ja" : "Nein") : value}`)
    .join(", ");
}

function ExperimentList({
  experiments,
  assetLabel,
  busy,
  onUpdate,
}: {
  experiments: Experiment[];
  assetLabel: (assetId: string) => string;
  busy: boolean;
  onUpdate: (id: string, name: string, notes: string, tags: string[]) => void;
}) {
  const [selected, setSelected] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [notes, setNotes] = useState("");
  const [tags, setTags] = useState("");
  const current = experiments.find((item) => item.experiment_id === selected) ?? null;

  function choose(item: Experiment) {
    setSelected(item.experiment_id);
    setName(item.name);
    setNotes(item.notes);
    setTags(item.tags.join(", "));
  }

  if (experiments.length === 0) {
    return null;
  }

  return (
    <section className="optimizer-experiments">
      <h2>Experimente</h2>
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Strategie</th>
            <th>Asset</th>
            <th>Fenster</th>
            <th>Zeitraum</th>
            <th>Kandidat</th>
            <th>Score</th>
            <th>Holdout</th>
            <th>Walk-Forward</th>
            <th>Monte Carlo</th>
            <th>Edge</th>
          </tr>
        </thead>
        <tbody>
          {experiments.map((item) => (
            <tr
              key={item.experiment_id}
              className={item.experiment_id === selected ? "optimizer-recommended" : undefined}
              onClick={() => choose(item)}
            >
              <td>{item.name}</td>
              <td>
                {item.strategy_name} v{item.strategy_version}
              </td>
              <td>{assetLabel(item.asset_id)}</td>
              <td>{item.split_policy === "full_period" ? "Gesamt" : "60/20/20"}</td>
              <td>
                {day(item.period_start)} bis {day(item.period_end)}
              </td>
              <td>{item.candidate}</td>
              <td>{asScore(item.score)}</td>
              <td>{item.oos_error ?? asMoney(item.oos_net_profit)}</td>
              <td>{asScore(item.walk_mean)}</td>
              <td>{asPercent(item.monte_loss)}</td>
              <td>{asPercent(item.edge_share)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="builder-note">
        Bei 60/20/20 läuft der Zeitraum bis zum Ende des gesperrten Tests. Die Suche selbst sah nur
        das Train.
      </p>
      {current ? (
        <form
          className="optimizer-experiment-edit"
          onSubmit={(event) => {
            event.preventDefault();
            onUpdate(
              current.experiment_id,
              name.trim(),
              notes,
              tags
                .split(",")
                .map((item) => item.trim())
                .filter((item) => item.length > 0),
            );
          }}
        >
          <label>
            Name
            <input value={name} onChange={(event) => setName(event.target.value)} />
          </label>
          <label>
            Notiz
            <input value={notes} onChange={(event) => setNotes(event.target.value)} />
          </label>
          <label>
            Tags
            <input
              value={tags}
              onChange={(event) => setTags(event.target.value)}
              placeholder="mit Komma trennen"
            />
          </label>
          <button type="submit" disabled={busy}>
            Speichern
          </button>
        </form>
      ) : (
        <p className="builder-note">Zeile wählen, um Name, Notiz und Tags zu ändern.</p>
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
              <td>
                {objectiveText(item.objective)}
                {item.constraints.length > 0 ? ` · ${item.constraints.length} Bedingungen` : ""}
              </td>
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
