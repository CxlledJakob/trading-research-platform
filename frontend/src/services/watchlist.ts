import { apiGet } from "./client";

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
};

type WatchlistResponse = {
  items: WatchlistRow[];
};

export function getWatchlist(): Promise<WatchlistRow[]> {
  return apiGet<WatchlistResponse>("/watchlist").then((body) => body.items);
}
