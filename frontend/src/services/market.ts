import { apiGet } from "./client";

export type Timeframe = "1day" | "4h";

export type AssetSummary = {
  asset_id: string;
  symbol: string;
  name: string;
  currency: string;
};

export type BarPoint = {
  timestamp: string;
  open: string;
  high: string;
  low: string;
  close: string;
};

export type AnalysisPoint = {
  timestamp: string;
  sma_50: string | null;
  sma_100: string | null;
  sma_200: string | null;
  rsi: string | null;
  macd: string | null;
  macd_signal: string | null;
  macd_histogram: string | null;
};

type BarSeries = {
  bars: BarPoint[];
};

type AnalysisSeries = {
  points: AnalysisPoint[];
};

export function listAssets(research = false): Promise<AssetSummary[]> {
  return apiGet(research ? "/assets?research=true" : "/assets");
}

export function getBars(
  assetId: string,
  timeframe: Timeframe,
  start: string,
  end: string,
): Promise<BarSeries> {
  return apiGet(seriesPath(assetId, "bars", timeframe, start, end));
}

export function getAnalysis(
  assetId: string,
  timeframe: Timeframe,
  start: string,
  end: string,
): Promise<AnalysisSeries> {
  return apiGet(seriesPath(assetId, "analysis", timeframe, start, end));
}

export function seriesPath(
  assetId: string,
  kind: "bars" | "analysis",
  timeframe: Timeframe,
  start: string,
  end: string,
): string {
  const params = new URLSearchParams({ timeframe });
  if (start) {
    params.set("start", `${start}T00:00:00Z`);
  }
  if (end) {
    params.set("end", `${end}T23:59:59Z`);
  }
  return `/assets/${encodeURIComponent(assetId)}/${kind}?${params.toString()}`;
}
