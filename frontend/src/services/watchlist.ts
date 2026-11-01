import { apiDelete, apiGet, apiPost, apiPut } from "./client";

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
  label_ids: string[];
  collection_ids: string[];
};

export type LabelColor = "blue" | "pink" | "yellow" | "violet" | "grey";

export type UserLabel = {
  label_id: string;
  name: string;
  color: LabelColor;
};

export type Collection = {
  collection_id: string;
  name: string;
};

export type WatchlistBoard = {
  items: WatchlistRow[];
  labels: UserLabel[];
  collections: Collection[];
};

export type Taxonomy = {
  country: string | null;
  exchange: string | null;
  sector: string | null;
  industry: string | null;
};

export function getWatchlist(range: SparkRange = "1m"): Promise<WatchlistBoard> {
  return apiGet<WatchlistBoard>(`/watchlist?range=${range}`);
}

export function postLabel(name: string, color: LabelColor): Promise<UserLabel> {
  return apiPost<UserLabel>("/watch-labels", { name, color });
}

export function deleteLabel(labelId: string): Promise<UserLabel> {
  return apiDelete<UserLabel>(`/watch-labels/${encodeURIComponent(labelId)}`);
}

export function putLabelMembership(
  assetId: string,
  labelIds: readonly string[],
): Promise<{ label_ids: string[] }> {
  return apiPut(`/assets/${encodeURIComponent(assetId)}/labels`, { label_ids: labelIds });
}

export function postCollection(name: string): Promise<Collection> {
  return apiPost<Collection>("/collections", { name });
}

export function putCollection(collectionId: string, name: string): Promise<Collection> {
  return apiPut<Collection>(`/collections/${encodeURIComponent(collectionId)}`, { name });
}

export function deleteCollection(collectionId: string): Promise<Collection> {
  return apiDelete<Collection>(`/collections/${encodeURIComponent(collectionId)}`);
}

export function putCollectionMembership(
  assetId: string,
  collectionIds: readonly string[],
): Promise<{ collection_ids: string[] }> {
  return apiPut(`/assets/${encodeURIComponent(assetId)}/collections`, {
    collection_ids: collectionIds,
  });
}

export function putTaxonomy(assetId: string, taxonomy: Taxonomy): Promise<Taxonomy> {
  return apiPut<Taxonomy>(`/assets/${encodeURIComponent(assetId)}/taxonomy`, taxonomy);
}
