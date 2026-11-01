import type { CSSProperties } from "react";

import type { PerformanceKey, SparkRange, UserLabel, WatchlistRow } from "../../services/watchlist";

const DASH = "—";

export type RangeInfo = { id: SparkRange; short: string; label: string };

export const RANGES: readonly RangeInfo[] = [
  { id: "5d", short: "5T", label: "5 Tage" },
  { id: "1m", short: "1M", label: "1 Monat" },
  { id: "3m", short: "3M", label: "3 Monate" },
  { id: "6m", short: "6M", label: "6 Monate" },
  { id: "1y", short: "1J", label: "1 Jahr" },
  { id: "3y", short: "3J", label: "3 Jahre" },
];

export const PERFORMANCE: readonly { id: PerformanceKey; short: string }[] = [
  { id: "1w", short: "1W" },
  { id: "1m", short: "1M" },
  { id: "3m", short: "3M" },
  { id: "ytd", short: "YTD" },
  { id: "1y", short: "1J" },
];

export type Grouping = "type" | "exchange" | "country" | "sector";

export const GROUPINGS: readonly { id: Grouping; label: string }[] = [
  { id: "type", label: "Typ" },
  { id: "exchange", label: "Börse" },
  { id: "country", label: "Land" },
  { id: "sector", label: "Sektor" },
];

export type TileField = "spark" | "performance" | "technik" | "labels";

export const TILE_FIELDS: readonly { id: TileField; label: string }[] = [
  { id: "spark", label: "Sparkline" },
  { id: "performance", label: "Performance 1W bis 1J" },
  { id: "technik", label: "RSI und Abstand zu SMA 200" },
  { id: "labels", label: "Labels" },
];

const TYPE_LABELS: Record<string, string> = {
  STOCK: "Aktien",
  ETF: "ETFs",
  INDEX: "Indizes",
  CRYPTO: "Krypto",
};

const TYPE_ORDER = ["STOCK", "ETF", "INDEX", "CRYPTO"];

const COUNTRY_LABELS: Record<string, string> = {
  US: "USA",
  DE: "Deutschland",
  EU: "Eurozone",
  FR: "Frankreich",
  GB: "Großbritannien",
  HK: "Hongkong",
  JP: "Japan",
  NL: "Niederlande",
};

const MISSING: Record<Grouping, string> = {
  type: "Ohne Typ",
  exchange: "Ohne Börse",
  country: "Ohne Land",
  sector: "Ohne Sektor",
};

export function typeLabel(code: string): string {
  return TYPE_LABELS[code] ?? code;
}

export function countryLabel(code: string | null): string {
  if (code === null) {
    return MISSING.country;
  }
  return COUNTRY_LABELS[code] ?? code;
}

export type RowGroup = { key: string; label: string; rows: WatchlistRow[] };

export function groupRows(rows: readonly WatchlistRow[], grouping: Grouping): RowGroup[] {
  const groups = new Map<string, RowGroup>();
  for (const row of rows) {
    const key = groupKey(row, grouping);
    const label = key === "" ? MISSING[grouping] : groupLabel(key, grouping);
    const group = groups.get(key) ?? { key, label, rows: [] };
    group.rows.push(row);
    groups.set(key, group);
  }
  return [...groups.values()].sort((left, right) => compareGroups(left, right, grouping));
}

function groupKey(row: WatchlistRow, grouping: Grouping): string {
  const value =
    grouping === "type"
      ? row.asset_type
      : grouping === "exchange"
        ? row.exchange
        : grouping === "country"
          ? row.country
          : row.sector;
  return value ?? "";
}

function groupLabel(key: string, grouping: Grouping): string {
  if (grouping === "type") {
    return typeLabel(key);
  }
  if (grouping === "country") {
    return countryLabel(key);
  }
  return key;
}

function compareGroups(left: RowGroup, right: RowGroup, grouping: Grouping): number {
  if (left.key === "" || right.key === "") {
    return left.key === "" ? (right.key === "" ? 0 : 1) : -1;
  }
  if (grouping === "type") {
    return rank(left.key) - rank(right.key);
  }
  return left.label.localeCompare(right.label, "de");
}

function rank(type: string): number {
  const index = TYPE_ORDER.indexOf(type);
  return index === -1 ? TYPE_ORDER.length : index;
}

export function matchesSearch(row: WatchlistRow, query: string): boolean {
  const needle = query.trim().toLowerCase();
  if (!needle) {
    return true;
  }
  return row.symbol.toLowerCase().includes(needle) || row.name.toLowerCase().includes(needle);
}

export type LabelTone = "up" | "down" | "warn";

const AUTO_LABELS: Record<string, { text: string; tone: LabelTone }> = {
  uptrend: { text: "Aufwärtstrend", tone: "up" },
  downtrend: { text: "Abwärtstrend", tone: "down" },
  above_sma_200: { text: "über SMA 200", tone: "up" },
  below_sma_200: { text: "unter SMA 200", tone: "down" },
  golden_cross: { text: "Golden Cross", tone: "up" },
  death_cross: { text: "Death Cross", tone: "down" },
  rsi_overbought: { text: "RSI überkauft", tone: "warn" },
  rsi_oversold: { text: "RSI überverkauft", tone: "warn" },
};

export function autoLabel(code: string): { text: string; tone: LabelTone } {
  return AUTO_LABELS[code] ?? { text: code, tone: "warn" };
}

export function ratioOf(value: string | null): number | null {
  if (value === null || !/^-?\d+(\.\d+)?(E-?\d+)?$/i.test(value)) {
    return null;
  }
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export function formatPercent(value: string | number | null, digits = 1): string {
  const ratio = typeof value === "number" ? value : ratioOf(value);
  if (ratio === null) {
    return DASH;
  }
  const percent = ratio * 100;
  const shown = Math.abs(percent).toLocaleString("de-DE", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  if (/^0(,0+)?$/.test(shown)) {
    return `${shown} %`;
  }
  return `${percent < 0 ? "−" : "+"}${shown} %`;
}

export function heatStyle(value: string | number | null, scale = 0.12): CSSProperties {
  const ratio = typeof value === "number" ? value : ratioOf(value);
  if (ratio === null) {
    return { background: "var(--surface-2)", color: "var(--muted)" };
  }
  const strength = Math.min(Math.abs(ratio) / scale, 1);
  const base = ratio >= 0 ? "var(--up)" : "var(--down)";
  return {
    background: `color-mix(in srgb, ${base} ${Math.round(8 + strength * 52)}%, transparent)`,
    color: strength > 0.55 ? "#fff" : base,
  };
}

export function averageChange(rows: readonly WatchlistRow[]): number | null {
  const values = rows
    .map((row) => ratioOf(row.spark?.change ?? null))
    .filter((value): value is number => value !== null);
  if (values.length === 0) {
    return null;
  }
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

export type SparkGeometry = { line: string; area: string; baseY: number; rising: boolean };

export function sparkGeometry(
  closes: readonly string[],
  width: number,
  height: number,
): SparkGeometry | null {
  const values = closes.map(Number).filter((value) => Number.isFinite(value));
  if (values.length < 2) {
    return null;
  }
  const low = Math.min(...values);
  const high = Math.max(...values);
  const span = high - low || 1;
  const x = (index: number) => (index / (values.length - 1)) * width;
  const y = (value: number) => height - 3 - ((value - low) / span) * (height - 6);
  const line = values
    .map((value, index) => `${index === 0 ? "M" : "L"}${x(index).toFixed(1)} ${y(value).toFixed(1)}`)
    .join(" ");
  return {
    line,
    area: `${line} L${width} ${height} L0 ${height} Z`,
    baseY: y(values[0]),
    rising: values[values.length - 1] >= values[0],
  };
}

export function collectionCounts(rows: readonly WatchlistRow[]): Record<string, number> {
  const counts: Record<string, number> = { all: rows.length };
  for (const row of rows) {
    for (const id of row.collection_ids) {
      counts[id] = (counts[id] ?? 0) + 1;
    }
  }
  return counts;
}

export function userLabels(row: WatchlistRow, catalog: readonly UserLabel[]): UserLabel[] {
  const byId = new Map(catalog.map((label) => [label.label_id, label]));
  return row.label_ids.flatMap((id) => {
    const label = byId.get(id);
    return label === undefined ? [] : [label];
  });
}

export type BoardPrefs = {
  range: SparkRange;
  shown: SparkRange[];
  grouping: Grouping;
  fields: Record<TileField, boolean>;
  collection: string | null;
};

export const DEFAULT_PREFS: BoardPrefs = {
  range: "1m",
  shown: ["5d", "1m", "3m", "1y", "3y"],
  grouping: "type",
  fields: { spark: true, performance: true, technik: true, labels: true },
  collection: null,
};

export function parsePrefs(stored: string | null): BoardPrefs {
  let parsed: unknown;
  try {
    parsed = JSON.parse(stored ?? "{}");
  } catch {
    return DEFAULT_PREFS;
  }
  if (typeof parsed !== "object" || parsed === null) {
    return DEFAULT_PREFS;
  }
  const value = parsed as Partial<Record<keyof BoardPrefs, unknown>>;
  const ids = RANGES.map((range) => range.id);
  const shown = Array.isArray(value.shown)
    ? ids.filter((id) => (value.shown as unknown[]).includes(id))
    : DEFAULT_PREFS.shown;
  const visible = shown.length > 0 ? shown : DEFAULT_PREFS.shown;
  const range = ids.includes(value.range as SparkRange) ? (value.range as SparkRange) : DEFAULT_PREFS.range;
  const grouping = GROUPINGS.some((item) => item.id === value.grouping)
    ? (value.grouping as Grouping)
    : DEFAULT_PREFS.grouping;
  const storedFields = typeof value.fields === "object" && value.fields !== null ? value.fields : {};
  const fields = { ...DEFAULT_PREFS.fields };
  for (const field of TILE_FIELDS) {
    const flag = (storedFields as Record<string, unknown>)[field.id];
    if (typeof flag === "boolean") {
      fields[field.id] = flag;
    }
  }
  const collection = typeof value.collection === "string" && value.collection !== "" ? value.collection : null;
  return {
    range: visible.includes(range) ? range : visible[0],
    shown: visible,
    grouping,
    fields,
    collection,
  };
}

export function toggleRange(prefs: BoardPrefs, id: SparkRange, on: boolean): BoardPrefs {
  const shown = RANGES.map((range) => range.id).filter((range) =>
    range === id ? on : prefs.shown.includes(range),
  );
  if (shown.length === 0) {
    return prefs;
  }
  return { ...prefs, shown, range: shown.includes(prefs.range) ? prefs.range : shown[0] };
}

export type Preset = "trade" | "invest";

export const PRESET_RANGE: Record<Preset, SparkRange> = { trade: "1m", invest: "1y" };

export function applyPreset(prefs: BoardPrefs, preset: Preset): BoardPrefs {
  const range = PRESET_RANGE[preset];
  const shown = prefs.shown.includes(range) ? prefs.shown : toggleRange(prefs, range, true).shown;
  return { ...prefs, range, shown };
}

export function presetOf(range: SparkRange): Preset | null {
  if (range === "5d" || range === "1m") {
    return "trade";
  }
  if (range === "1y" || range === "3y") {
    return "invest";
  }
  return null;
}

export function rangeInfo(id: SparkRange): RangeInfo {
  return RANGES.find((range) => range.id === id) ?? RANGES[1];
}
