import { expect, it } from "vitest";

import type { WatchlistRow } from "../../services/watchlist";
import {
  applyPreset,
  autoLabel,
  averageChange,
  DEFAULT_PREFS,
  formatPercent,
  groupRows,
  heatStyle,
  matchesSearch,
  parsePrefs,
  presetOf,
  sparkGeometry,
  toggleRange,
} from "./boardView";

function row(symbol: string, extra: Partial<WatchlistRow> = {}): WatchlistRow {
  return {
    asset_id: `asset-${symbol.toLowerCase()}`,
    symbol,
    name: `${symbol} Name`,
    currency: "USD",
    price: "10",
    daily_change: null,
    daily_change_amount: null,
    sma_50: null,
    sma_100: null,
    sma_200: null,
    versus_sma_200: null,
    trend: null,
    rsi: null,
    macd: null,
    macd_histogram: null,
    as_of: null,
    asset_type: "STOCK",
    country: null,
    exchange: null,
    sector: null,
    industry: null,
    distance_sma_200: null,
    performance: { "1w": null, "1m": null, "3m": null, ytd: null, "1y": null },
    labels: [],
    spark: null,
    label_ids: [],
    collection_ids: [],
    ...extra,
  };
}

it("groups by type in a fixed order and puts missing values last", () => {
  const rows = [
    row("BTC", { asset_type: "CRYPTO" }),
    row("SPX", { asset_type: "INDEX", country: "US" }),
    row("SAP", { country: "DE" }),
    row("AAPL", { country: "US" }),
  ];

  expect(groupRows(rows, "type").map((group) => group.label)).toEqual(["Aktien", "Indizes", "Krypto"]);
  expect(groupRows(rows, "country").map((group) => [group.label, group.rows.length])).toEqual([
    ["Deutschland", 1],
    ["USA", 2],
    ["Ohne Land", 1],
  ]);
});

it("finds a title by symbol or name", () => {
  const apple = row("AAPL", { name: "Apple" });

  expect(matchesSearch(apple, " app")).toBe(true);
  expect(matchesSearch(apple, "aapl")).toBe(true);
  expect(matchesSearch(apple, "msft")).toBe(false);
  expect(matchesSearch(apple, "")).toBe(true);
});

it("names auto labels and keeps RSI extremes out of gain and loss colours", () => {
  expect(autoLabel("golden_cross")).toEqual({ text: "Golden Cross", tone: "up" });
  expect(autoLabel("below_sma_200")).toEqual({ text: "unter SMA 200", tone: "down" });
  expect(autoLabel("rsi_overbought").tone).toBe("warn");
  expect(autoLabel("rsi_oversold").tone).toBe("warn");
});

it("formats a ratio as a signed German percent", () => {
  expect(formatPercent("0.1234")).toBe("+12,3 %");
  expect(formatPercent("-0.05", 0)).toBe("−5 %");
  expect(formatPercent("0.00001")).toBe("0,0 %");
  expect(formatPercent(null)).toBe("—");
  expect(formatPercent("nope")).toBe("—");
});

it("colours heat by sign and strength", () => {
  expect(heatStyle("0.24").background).toContain("var(--up) 60%");
  expect(heatStyle("0.24").color).toBe("#fff");
  expect(heatStyle("-0.012").background).toContain("var(--down) 13%");
  expect(heatStyle(null).color).toBe("var(--muted)");
});

it("averages the range change of a group and skips titles without one", () => {
  const rows = [
    row("A", { spark: { range: "1m", timeframe: "1day", start: "", end: "", change: "0.1", closes: [] } }),
    row("B", { spark: { range: "1m", timeframe: "1day", start: "", end: "", change: "-0.3", closes: [] } }),
    row("C"),
  ];

  expect(averageChange(rows)).toBeCloseTo(-0.1);
  expect(averageChange([row("D")])).toBeNull();
});

it("draws a sparkline into the box and marks the direction", () => {
  const shape = sparkGeometry(["1", "3", "2"], 100, 20);

  expect(shape?.line).toBe("M0.0 17.0 L50.0 3.0 L100.0 10.0");
  expect(shape?.rising).toBe(true);
  expect(shape?.baseY).toBe(17);
  expect(sparkGeometry(["1"], 100, 20)).toBeNull();
});

it("reads stored preferences and falls back on broken values", () => {
  expect(parsePrefs(null)).toEqual(DEFAULT_PREFS);
  expect(parsePrefs("not json")).toEqual(DEFAULT_PREFS);
  const stored = parsePrefs(
    JSON.stringify({ range: "6m", shown: ["6m", "1m", "2w"], grouping: "sector", fields: { spark: false } }),
  );
  expect(stored.shown).toEqual(["1m", "6m"]);
  expect(stored.range).toBe("6m");
  expect(stored.grouping).toBe("sector");
  expect(stored.fields).toEqual({ spark: false, performance: true, technik: true, labels: true });
  expect(parsePrefs(JSON.stringify({ range: "3y", shown: ["1m"] })).range).toBe("1m");
  expect(parsePrefs(JSON.stringify({ collection: "col-1" })).collection).toBe("col-1");
  expect(parsePrefs(JSON.stringify({ collection: "" })).collection).toBeNull();
});

it("keeps at least one range and moves off a hidden one", () => {
  const prefs = { ...DEFAULT_PREFS, range: "3m" as const };

  expect(toggleRange(prefs, "6m", true).shown).toEqual(["5d", "1m", "3m", "6m", "1y", "3y"]);
  expect(toggleRange(prefs, "3m", false).range).toBe("5d");
  const single = { ...DEFAULT_PREFS, shown: ["1m" as const] };
  expect(toggleRange(single, "1m", false)).toBe(single);
});

it("sets the preset range and shows it in the bar", () => {
  const hidden = { ...DEFAULT_PREFS, shown: ["5d" as const, "3m" as const], range: "3m" as const };

  expect(applyPreset(hidden, "invest")).toMatchObject({ range: "1y", shown: ["5d", "3m", "1y"] });
  expect(applyPreset(DEFAULT_PREFS, "trade").range).toBe("1m");
  expect(presetOf("5d")).toBe("trade");
  expect(presetOf("3y")).toBe("invest");
  expect(presetOf("3m")).toBeNull();
});
