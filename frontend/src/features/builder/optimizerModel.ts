import type { SavedParameter, SavedVersion } from "../../services/library";
import type {
  Algorithm,
  Bound,
  Candidate,
  ConstraintStatus,
  DataMode,
  Direction,
  GridConstraint,
  GridJob,
  GridPreview,
  GridRange,
  GridRequest,
  ObjectiveTerm,
} from "../../services/optimizer";
import type { TestRunForm } from "./builderModel";

export type SeedMode = "fixed" | "random";

/** A constraint as typed: fractions such as drawdown in percent. */
export type ConstraintRow = { metric: string; bound: Bound; limit: string };

export type OptimizerForm = TestRunForm & {
  dataMode: DataMode;
  terms: ObjectiveTerm[];
  constraints: ConstraintRow[];
  algorithm: Algorithm;
  budget: string;
  seedMode: SeedMode;
  seed: string;
};

export const DEFAULT_BUDGET = "100";

export const ALGORITHMS: Array<[Algorithm, string, string]> = [
  [
    "grid",
    "Raster (alle Kombinationen)",
    "Testet jede Kombination des Suchbereichs. Gut für kleine Bereiche.",
  ],
  [
    "tpe",
    "Intelligent (TPE)",
    "Testet nur das Budget: erst zufällig, dann gezielt in der Nähe guter Ergebnisse. Gut für große Bereiche.",
  ],
];

export const SEED_MODES: Array<[SeedMode, string]> = [
  ["fixed", "Fester Seed"],
  ["random", "Zufälliger Seed (wird gespeichert)"],
];

export type RangeRow = {
  name: string;
  kind: SavedParameter["kind"];
  enabled: boolean;
  minimum: string;
  maximum: string;
  step: string;
  base: SavedParameter;
};

export const DATA_MODES: Array<[DataMode, string, string]> = [
  [
    "train",
    "Train / Validation / Test (60/20/20)",
    "Die Suche sieht nur die ersten 60 %. Die mittleren 20 % wählen den empfohlenen Kandidaten. Die letzten 20 % bleiben gesperrt, bis du den Holdout dieses Kandidaten prüfst.",
  ],
  [
    "full",
    "Gesamter Zeitraum (ohne Holdout-Schutz)",
    "Sucht auf allen Tagesbars. Für eine unabhängige Prüfung bleibt dann kein Zeitraum übrig.",
  ],
];

export const METRICS: Array<[string, string, Direction]> = [
  ["net_profit", "Nettogewinn", "maximize"],
  ["return", "Rendite", "maximize"],
  ["cagr", "CAGR", "maximize"],
  ["max_drawdown", "Max. Drawdown", "minimize"],
  ["sharpe", "Sharpe", "maximize"],
  ["sortino", "Sortino", "maximize"],
  ["calmar", "Calmar", "maximize"],
  ["profit_factor", "Profit-Faktor", "maximize"],
  ["win_rate", "Trefferquote", "maximize"],
  ["expectancy", "Erwartungswert je Trade", "maximize"],
  ["average_win", "Ø Gewinn", "maximize"],
  ["average_loss", "Ø Verlust", "maximize"],
  ["trade_count", "Anzahl Trades", "maximize"],
  ["exposure", "Marktzeit", "maximize"],
  ["holding_time", "Ø Haltedauer (Tage)", "maximize"],
];

const FRACTIONS = new Set(["return", "cagr", "max_drawdown", "win_rate", "exposure"]);

export const BOUNDS: Array<[Bound, string]> = [
  [">=", "mindestens"],
  ["<=", "höchstens"],
];

const CONSTRAINT_STATUS: Record<ConstraintStatus, string> = {
  satisfied: "erfüllt",
  violated: "verletzt",
  undefined: "ohne Wert",
};

export function isPercent(metric: string): boolean {
  return FRACTIONS.has(metric);
}

export function newTerm(used: readonly ObjectiveTerm[]): ObjectiveTerm | null {
  const free = METRICS.find(([metric]) => !used.some((term) => term.metric === metric));
  return free ? { metric: free[0], direction: free[2], weight: "1" } : null;
}

export function newConstraint(): ConstraintRow {
  return { metric: "max_drawdown", bound: "<=", limit: "25" };
}

export function objectiveText(terms: readonly ObjectiveTerm[]): string {
  return terms
    .map(
      (term) =>
        `${term.weight} × ${metricLabel(term.metric)} ${term.direction === "maximize" ? "↑" : "↓"}`,
    )
    .join(" + ");
}

export function constraintText(constraint: GridConstraint): string {
  const bound = BOUNDS.find(([value]) => value === constraint.bound)?.[1] ?? constraint.bound;
  return `${metricLabel(constraint.metric)} ${bound} ${metricText(constraint.metric, constraint.limit)}`;
}

export function constraintStatusLabel(status: ConstraintStatus): string {
  return CONSTRAINT_STATUS[status];
}

/** Columns of the result: objective and constraint metrics first. */
export function resultMetrics(job: GridJob, shown: readonly string[]): string[] {
  const first = [
    ...job.objective.map((term) => term.metric),
    ...job.constraints.map((constraint) => constraint.metric),
  ];
  return [...new Set([...first, ...shown])];
}

/** "12.5" percent becomes "0.125", exactly; other text is sent as typed. */
export function percentToFraction(text: string): string {
  const trimmed = text.trim().replace(",", ".");
  const match = /^(-?)(\d+)(?:\.(\d+))?$/.exec(trimmed);
  if (match === null) {
    return trimmed;
  }
  const [, sign, whole, part = ""] = match;
  const digits = (whole + part).replace(/^0+(?=\d)/, "");
  const scale = part.length + 2;
  const padded = digits.padStart(scale + 1, "0");
  const integer = padded.slice(0, padded.length - scale);
  const fraction = padded.slice(padded.length - scale).replace(/0+$/, "");
  return `${sign}${integer}${fraction ? `.${fraction}` : ""}`;
}

const STATUS: Record<GridJob["status"], string> = {
  queued: "Wartet",
  running: "Läuft",
  done: "Fertig",
  failed: "Fehlgeschlagen",
};

const ERRORS: Record<string, string> = {
  "interrupted by a restart": "Durch einen Neustart des Servers abgebrochen.",
  "stopped with the server": "Mit dem Server beendet.",
};

export function rangeRows(version: SavedVersion): RangeRow[] {
  return version.parameters.map((parameter) => ({
    name: parameter.name,
    kind: parameter.kind,
    enabled: parameter.optimizer_enabled,
    minimum: parameter.minimum ?? "",
    maximum: parameter.maximum ?? "",
    step: parameter.step ?? "",
    base: parameter,
  }));
}

export function metricLabel(metric: string): string {
  return METRICS.find(([value]) => value === metric)?.[1] ?? metric;
}

export function defaultDirection(metric: string): Direction {
  return METRICS.find(([value]) => value === metric)?.[2] ?? "maximize";
}

export function dataModeLabel(mode: DataMode): string {
  return DATA_MODES.find(([value]) => value === mode)?.[1] ?? mode;
}

export function statusLabel(job: GridJob): string {
  return STATUS[job.status];
}

export function errorLabel(error: string | null): string {
  if (error === null) {
    return "";
  }
  return ERRORS[error] ?? error;
}

export function isActive(job: GridJob): boolean {
  return job.status === "queued" || job.status === "running";
}

export function progress(job: GridJob): number {
  return job.total === 0 ? 0 : Math.floor((job.done / job.total) * 100);
}

export function progressText(job: GridJob): string {
  return `${job.done} / ${job.total} Kandidaten (${progress(job)} %)`;
}

export function gridBody(
  strategyId: string,
  version: number,
  form: OptimizerForm,
  rows: readonly RangeRow[],
): GridRequest {
  const value = form.sizingValue.trim() || null;
  return {
    strategy_id: strategyId,
    version,
    asset_id: form.assetId,
    data_mode: form.dataMode,
    start: form.start ? `${form.start}T00:00:00Z` : null,
    end: form.end ? `${form.end}T23:59:59Z` : null,
    ranges: rows.map(rangeBody),
    objective: form.terms.map((term) => ({ ...term, weight: term.weight.trim() })),
    constraints: form.constraints.map((constraint) => ({
      metric: constraint.metric,
      bound: constraint.bound,
      limit: isPercent(constraint.metric)
        ? percentToFraction(constraint.limit)
        : constraint.limit.trim(),
    })),
    sizing: {
      method: form.sizingMethod,
      compounding: form.compounding,
      units: form.sizingMethod === "fixed_units" ? value : null,
      amount: form.sizingMethod === "fixed_amount" ? value : null,
      percent:
        form.sizingMethod === "account_percent" || form.sizingMethod === "risk_percent" ? value : null,
      stop: null,
    },
    costs: { preset: form.costPreset },
    algorithm: form.algorithm,
    budget: form.algorithm === "tpe" ? form.budget.trim() || null : null,
    seed: form.algorithm === "tpe" && form.seedMode === "fixed" ? form.seed.trim() || "0" : null,
  };
}

export function previewText(preview: GridPreview): string {
  if (preview.algorithm === "tpe") {
    return `${preview.candidates} von ${preview.grid_size} möglichen Kandidaten (TPE)`;
  }
  if (preview.requested_algorithm === "tpe") {
    return `${preview.candidates} Kandidaten · das Budget deckt das ganze Raster ab, es läuft das Raster`;
  }
  return `${preview.candidates} von höchstens ${preview.limit} Kandidaten`;
}

export function algorithmText(job: GridJob): string {
  if (job.algorithm === "tpe") {
    const seed = job.seed === null ? "" : `, Seed ${job.seed}${job.random_seed ? " (zufällig gezogen)" : ""}`;
    const size = job.grid_size === null ? "" : ` von ${job.grid_size} möglichen`;
    return `Intelligent (TPE): ${job.total}${size} Kandidaten${seed}`;
  }
  if (job.requested_algorithm === "tpe") {
    return "Raster: das TPE-Budget deckte das ganze Raster ab";
  }
  return "Raster: alle Kombinationen";
}

export function metricText(metric: string, value: string | null | undefined): string {
  if (value === null || value === undefined) {
    return "–";
  }
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return value;
  }
  if (FRACTIONS.has(metric)) {
    return `${(number * 100).toFixed(2)} %`;
  }
  if (metric === "trade_count") {
    return number.toFixed(0);
  }
  return number.toFixed(Math.abs(number) >= 100 ? 2 : 4);
}

export function valuesText(candidate: Candidate): string {
  return Object.entries(candidate.values)
    .map(([name, value]) => `${name} = ${valueText(value)}`)
    .join(", ");
}

function valueText(value: number | string | boolean): string {
  if (typeof value === "boolean") {
    return value ? "Ja" : "Nein";
  }
  return String(value);
}

function rangeBody(row: RangeRow): GridRange {
  if (row.kind === "boolean" || !row.enabled) {
    return { name: row.name, enabled: row.enabled, minimum: null, maximum: null, step: null };
  }
  return {
    name: row.name,
    enabled: true,
    minimum: row.minimum.trim() || null,
    maximum: row.maximum.trim() || null,
    step: row.step.trim() || null,
  };
}
