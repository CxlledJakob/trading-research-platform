import { apiGet, apiPut } from "./client";

export type SparkRange = "5d" | "1m" | "3m" | "6m" | "1y" | "3y";

export type PerformanceKey = "1w" | "1m" | "3m" | "ytd" | "1y";

export type Spark = {
  range: SparkRange;
  timeframe: string;
  start: string;
  end: string;
  change: string | null;
  closes: string[];
};

export type WatchlistRow = {
  asset_id: string;
  symbol: string;
  name: string;
  currency: string;
  price: string | null;
  daily_change: string | null;
  daily_change_amount: string | null;
  sma_50: string | null;
  sma_100: string | null;
  sma_200: string | null;
  versus_sma_200: string | null;
  trend: string | null;
  rsi: string | null;
  macd: string | null;
  macd_histogram: string | null;
  as_of: string | null;
  asset_type: string;
  country: string | null;
  exchange: string | null;
  sector: string | null;
  industry: string | null;
  distance_sma_200: string | null;
  performance: Record<PerformanceKey, string | null>;
  labels: string[];
  spark: Spark | null;
};

export type Taxonomy = {
  country: string | null;
  exchange: string | null;
  sector: string | null;
  industry: string | null;
};

type WatchlistResponse = {
  range: SparkRange;
  items: WatchlistRow[];
};

export function getWatchlist(range: SparkRange = "1m"): Promise<WatchlistRow[]> {
  return apiGet<WatchlistResponse>(`/watchlist?range=${range}`).then((body) => body.items);
}

export function putTaxonomy(assetId: string, taxonomy: Taxonomy): Promise<Taxonomy> {
  return apiPut<Taxonomy>(`/assets/${encodeURIComponent(assetId)}/taxonomy`, taxonomy);
}
