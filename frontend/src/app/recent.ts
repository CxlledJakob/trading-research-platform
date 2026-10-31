import { useSyncExternalStore } from "react";

export type RecentChart = {
  assetId: string;
  label: string;
};

const STORAGE_KEY = "trp.recent.chart";
const LIMIT = 5;

const listeners = new Set<() => void>();
let charts: RecentChart[] = parseRecent(readStored());

export function parseRecent(value: string | null): RecentChart[] {
  try {
    const parsed: unknown = JSON.parse(value ?? "[]");
    if (!Array.isArray(parsed)) {
      return [];
    }
    return parsed
      .filter(
        (item): item is RecentChart =>
          typeof item?.assetId === "string" && typeof item?.label === "string",
      )
      .slice(0, LIMIT);
  } catch {
    return [];
  }
}

export function withRecent(list: readonly RecentChart[], next: RecentChart): RecentChart[] {
  return [next, ...list.filter((item) => item.assetId !== next.assetId)].slice(0, LIMIT);
}

export function rememberChart(next: RecentChart): void {
  if (charts[0]?.assetId === next.assetId && charts[0].label === next.label) {
    return;
  }
  charts = withRecent(charts, next);
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(charts));
  } catch {
    // The list still applies for this visit when storage is blocked.
  }
  for (const listener of listeners) {
    listener();
  }
}

export function useRecentCharts(): RecentChart[] {
  return useSyncExternalStore(subscribe, () => charts);
}

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
