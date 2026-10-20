import { apiGet, apiPost } from "./client";

export type StrategyInfo = {
  name: "sma_cross" | "protected_entry";
  description: string;
  parameters: string[];
};

export type CostProfile = {
  name: string;
  currency: string;
  fixed: string;
  percent: string;
};

export type RunMetrics = {
  currency: string;
  starting: string;
  ending: string;
  net_profit: string;
  net_profit_fraction: string;
  fees: string;
  trades: number;
  win_fraction: string | null;
  profit_factor: string | null;
  max_drawdown: string;
  max_drawdown_fraction: string;
};

export type RunSummary = {
  run_id: string;
  asset_id: string;
  period_start: string;
  period_end: string;
  strategy_name: string;
  strategy_version: string;
  strategy_source: string | null;
  library_strategy_id: string | null;
  library_version: number | null;
  protection_stop: string | null;
  protection_target: string | null;
  protection_trail: string | null;
  sizing_method: string;
  sizing_compounding: boolean;
  closed_at_end: boolean;
  metrics: RunMetrics;
  created_at: string;
};

export type JournalRow = {
  entry_time: string;
  entry_price: string;
  exit_time: string;
  exit_price: string;
  quantity: string;
  exit_role: string;
  net_pnl: string;
  currency: string;
};

export type EquityRow = {
  timestamp: string;
  equity: string;
  drawdown: string;
};

export type RunDetail = {
  run: RunSummary;
  journal: JournalRow[];
  equity: EquityRow[];
  rejections: string[];
};

export function listStrategies(): Promise<StrategyInfo[]> {
  return apiGet("/strategies");
}

export function listCostProfiles(currency: string): Promise<CostProfile[]> {
  return apiGet(`/cost-profiles?currency=${encodeURIComponent(currency)}`);
}

export function listRuns(): Promise<RunSummary[]> {
  return apiGet("/backtests");
}

export function getRun(runId: string): Promise<RunDetail> {
  return apiGet(`/backtests/${encodeURIComponent(runId)}`);
}

export function createRun(body: unknown): Promise<RunDetail> {
  return apiPost("/backtests", body);
}

export function csvPath(runId: string, kind: "summary" | "journal" | "equity"): string {
  return `/backtests/${encodeURIComponent(runId)}/csv/${kind}`;
}
