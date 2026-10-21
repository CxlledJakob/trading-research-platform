import type { RunDetail } from "./backtests";
import { apiGet, apiPost } from "./client";

export type DataMode = "train" | "full";
export type Direction = "maximize" | "minimize";
export type Algorithm = "grid" | "tpe";
export type Bound = ">=" | "<=";
export type ConstraintStatus = "satisfied" | "violated" | "undefined";

export type ObjectiveTerm = { metric: string; direction: Direction; weight: string };
export type GridConstraint = { metric: string; bound: Bound; limit: string };

export type GridRange = {
  name: string;
  enabled: boolean;
  minimum: string | null;
  maximum: string | null;
  step: string | null;
};

export type GridRequest = {
  strategy_id: string;
  version: number;
  asset_id: string;
  data_mode: DataMode;
  start: string | null;
  end: string | null;
  ranges: GridRange[];
  objective: ObjectiveTerm[];
  constraints: GridConstraint[];
  sizing: {
    method: string;
    compounding: boolean;
    units: string | null;
    amount: string | null;
    percent: string | null;
    stop: null;
  };
  costs: { preset: string };
  algorithm: Algorithm;
  budget: string | null;
  seed: string | null;
};

export type GridPreview = {
  candidates: number;
  limit: number;
  period_start: string;
  period_end: string;
  daily_bars: number;
  holdout_start: string | null;
  grid_size: number;
  split: SplitInfo | null;
  algorithm: Algorithm;
  requested_algorithm: Algorithm;
};

export type Candidate = {
  candidate: number;
  values: Record<string, number | string | boolean>;
  metrics: Record<string, string | null>;
  error: string | null;
  score: string;
  constraints: ConstraintStatus[];
  valid: boolean;
  validation_metrics: Record<string, string | null> | null;
  validation_error: string | null;
  validation_score: string | null;
  validation_valid: boolean | null;
};

export type Recommendation = {
  candidate: number;
  basis: "validation" | "plateau";
  stability: string | null;
  neighbours: number | null;
  validation_score: string | null;
};

export type SplitInfo = {
  train_bars: number;
  validation_bars: number;
  test_bars: number;
  validation_start: string;
  validation_end: string;
  test_start: string;
  test_end: string;
};

export type HoldoutResult = {
  candidate: number;
  metrics: Record<string, string | null> | null;
  error: string | null;
};

export type WalkFold = {
  fold: number;
  train_start: string;
  train_end: string;
  test_start: string;
  test_end: string;
  values: Record<string, number | string | boolean> | null;
  train_score: string | null;
  oos_score: string | null;
  oos_valid: boolean | null;
  oos_metrics: Record<string, string | null> | null;
  oos_error: string | null;
  error: string | null;
};

export type WalkForward = {
  status: "queued" | "running" | "done" | "failed";
  progress: number;
  train_bars: number | null;
  oos_bars: number | null;
  mean_oos_score: string | null;
  folds: WalkFold[];
  error: string | null;
};

export type Quantiles = {
  minimum: string;
  p05: string;
  p50: string;
  p95: string;
  maximum: string;
};

export type MonteCarloBin = { low: string; high: string; count: number };

export type MonteCarlo = {
  candidate: number;
  error: string | null;
  seed: number | null;
  simulations: number | null;
  trades: number | null;
  starting: string | null;
  loss_probability: string | null;
  ending: Quantiles | null;
  max_drawdown: Quantiles | null;
  bins: MonteCarloBin[];
};

export type EdgeTest = {
  candidate: number;
  error: string | null;
  seed: number | null;
  simulations: number | null;
  trades: number | null;
  starting: string | null;
  observed: string | null;
  at_least_as_good: string | null;
  null_ending: Quantiles | null;
  bins: MonteCarloBin[];
};

export type GridJob = {
  job_id: string;
  strategy_id: string;
  strategy_name: string;
  strategy_version: number;
  asset_id: string;
  data_mode: DataMode;
  period_start: string;
  period_end: string;
  objective: ObjectiveTerm[];
  constraints: GridConstraint[];
  ranges: GridRange[];
  status: "queued" | "running" | "done" | "failed";
  total: number;
  done: number;
  failed_candidates: number;
  valid_candidates: number;
  error: string | null;
  created_at: string;
  finished_at: string | null;
  top: Candidate[];
  recommendation: Recommendation | null;
  algorithm: Algorithm;
  requested_algorithm: Algorithm;
  grid_size: number | null;
  seed: number | null;
  random_seed: boolean;
  split: SplitInfo | null;
  oos: HoldoutResult | null;
  walk_forward: WalkForward | null;
  monte_carlo: MonteCarlo | null;
  edge: EdgeTest | null;
};

export function checkGrid(body: GridRequest): Promise<GridPreview> {
  return apiPost("/optimizations/check", body);
}

export function startGrid(body: GridRequest): Promise<GridJob> {
  return apiPost("/optimizations", body);
}

export function listGrids(): Promise<GridJob[]> {
  return apiGet("/optimizations");
}

export function getGrid(jobId: string): Promise<GridJob> {
  return apiGet(`/optimizations/${encodeURIComponent(jobId)}`);
}

export type CandidatePoint = {
  candidate: number;
  values: Record<string, number | string | boolean>;
  score: string;
  valid: boolean;
  error: string | null;
};

export function listCandidates(jobId: string): Promise<CandidatePoint[]> {
  return apiGet(`/optimizations/${encodeURIComponent(jobId)}/candidates`);
}

export function openHoldout(jobId: string): Promise<GridJob> {
  return apiPost(`/optimizations/${encodeURIComponent(jobId)}/holdout`, {});
}

export function openWalkForward(jobId: string): Promise<GridJob> {
  return apiPost(`/optimizations/${encodeURIComponent(jobId)}/walk-forward`, {});
}

export function openMonteCarlo(jobId: string): Promise<GridJob> {
  return apiPost(`/optimizations/${encodeURIComponent(jobId)}/monte-carlo`, {});
}

export function openEdge(jobId: string): Promise<GridJob> {
  return apiPost(`/optimizations/${encodeURIComponent(jobId)}/edge`, {});
}

export type Experiment = {
  experiment_id: string;
  job_id: string;
  name: string;
  notes: string;
  tags: string[];
  created_at: string;
  strategy_name: string;
  strategy_version: number;
  asset_id: string;
  data_mode: string;
  split_policy: string;
  period_start: string;
  period_end: string;
  benchmark: string;
  candidate: number;
  score: string | null;
  oos_net_profit: string | null;
  oos_error: string | null;
  walk_mean: string | null;
  monte_loss: string | null;
  edge_share: string | null;
};

export function listExperiments(): Promise<Experiment[]> {
  return apiGet("/experiments");
}

export function saveExperiment(jobId: string): Promise<Experiment> {
  return apiPost("/experiments", { job_id: jobId, name: "", notes: "", tags: [] });
}

export function updateExperiment(
  experimentId: string,
  name: string,
  notes: string,
  tags: string[],
): Promise<Experiment> {
  return apiPost(`/experiments/${encodeURIComponent(experimentId)}`, { name, notes, tags });
}

export function backtestCandidate(jobId: string, candidate: number): Promise<RunDetail> {
  return apiPost(
    `/optimizations/${encodeURIComponent(jobId)}/candidates/${candidate}/backtest`,
    {},
  );
}
