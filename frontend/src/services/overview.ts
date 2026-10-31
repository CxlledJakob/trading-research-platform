import { apiGet, apiPost } from "./client";

export type DashboardAsset = {
  asset_id: string;
  symbol: string;
  name: string;
  currency: string;
};

export type DashboardRun = {
  run_id: string;
  symbol: string;
  strategy_name: string;
  net_profit: string;
  currency: string;
  created_at: string;
};

export type DashboardEvent = {
  event_id: string;
  rule_name: string;
  symbol: string;
  bar_time: string;
};

export type Dashboard = {
  asset_count: number;
  portfolio_cash: string;
  paper_cash: string;
  relevant: DashboardAsset[];
  runs: DashboardRun[];
  events: DashboardEvent[];
};

export type ProviderStatus = {
  name: string;
  configured: boolean;
  mappings: number;
};

export type UpdateStatus = {
  asset_id: string;
  timeframe: string;
  status: string;
  bar_count: number;
  error: string;
  updated_at: string;
};

export type SettingsView = {
  providers: ProviderStatus[];
  updates: UpdateStatus[];
  updated: number;
  failed: number;
  skipped: number;
  last_update: string | null;
};

export type UpdateReport = {
  updated: number;
  failed: number;
  skipped: number;
  failures: UpdateStatus[];
};

export function getDashboard(): Promise<Dashboard> {
  return apiGet("/dashboard");
}

export type HealthCheck = {
  name: string;
  status: string;
  detail: string;
};

export type SeriesHealth = {
  asset_id: string;
  symbol: string;
  timeframe: string;
  status: string;
  first: string | null;
  last: string | null;
  bar_count: number;
  checks: HealthCheck[];
};

export function getSettings(): Promise<SettingsView> {
  return apiGet("/settings");
}

export function getDataHealth(): Promise<SeriesHealth[]> {
  return apiGet("/data-health");
}

export function runDataUpdate(): Promise<UpdateReport> {
  return apiPost("/data-update", {});
}
