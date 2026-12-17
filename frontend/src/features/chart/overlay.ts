import type { Time } from "lightweight-charts";

import type { Timeframe } from "../../services/market";
import type { CandlePoint, ChartModel, PriceLine } from "./chartData";
import amdJson from "./overlays/amd.json";
import amznJson from "./overlays/amzn.json";

export const CHART_TEMPLATE_SCHEMA = "finvault.chart-template/0.1";

export type WavePoint = {
  id: string;
  label: string;
  price: number | null;
  attach: "pivot" | "target";
  side: "high" | "low" | null;
  when: { status: "hint" | "open"; hint: string | null; bar_time: string | null };
};

export type HLineDrawing = {
  type: "hline";
  role: string;
  price: number;
  from_point?: string;
  extend?: "right" | "left" | "both" | "none";
  label?: string;
};

export type FibDrawing = {
  type: "fib";
  kind: "retracement" | "extension";
  role?: string;
  extend?: "right" | "left" | "both" | "none";
  label?: string;
  levels: { ratio: number; price: number }[];
};

export type ZoneDrawing = {
  type: "zone";
  role: "buy" | "sell";
  high: number;
  low: number;
  label?: string;
};

export type TrendDrawing = {
  type: "trendline";
  role: string;
  label?: string;
  from: { price: number; when: string };
  to: { price: number; when: string };
};

export type Drawing = HLineDrawing | FibDrawing | ZoneDrawing | TrendDrawing;

export type ChartScript = {
  schema: typeof CHART_TEMPLATE_SCHEMA;
  id: string;
  analyst: string;
  ticker: string;
  timeframe: string;
  published_at: string;
  points: WavePoint[];
  drawings: Drawing[];
};

const DATE = /^\d{4}-\d{2}-\d{2}$/;

export function parseChartScript(value: unknown): ChartScript {
  const root = objectOf(value, "Das Skript ist kein JSON-Objekt.");
  if (root.schema !== CHART_TEMPLATE_SCHEMA) {
    fail("Das Skript folgt nicht dem Standard finvault.chart-template/0.1.");
  }
  const points = arrayOf(root.points, "points").map((entry, index) => pointOf(entry, index));
  const ids = new Set(points.map((point) => point.id));
  if (ids.size !== points.length) {
    fail("Jeder Wellenpunkt braucht eine eigene id.");
  }
  return {
    schema: CHART_TEMPLATE_SCHEMA,
    id: textOf(root.id, "id", 80),
    analyst: textOf(root.analyst, "analyst", 80),
    ticker: textOf(root.ticker, "ticker", 16).toUpperCase(),
    timeframe: textOf(root.timeframe, "timeframe", 8),
    published_at: textOf(root.published_at, "published_at", 40),
    points,
    drawings: arrayOf(root.drawings, "drawings").map((entry, index) =>
      drawingOf(entry, index, ids),
    ),
  };
}

export const AMD_SCRIPT = parseChartScript(amdJson);
export const AMZN_SCRIPT = parseChartScript(amznJson);

export function exampleFor(symbol: string): ChartScript | null {
  if (symbol === "AMD") {
    return AMD_SCRIPT;
  }
  if (symbol === "AMZN") {
    return AMZN_SCRIPT;
  }
  return null;
}

export function scriptLines(script: ChartScript): PriceLine[] {
  const ranked = new Map<number, { line: PriceLine; rank: number }>();
  const keep = (price: number, title: string, color: string, rank: number) => {
    const key = Math.round(price * 1000);
    const current = ranked.get(key);
    if (!current || rank >= current.rank) {
      ranked.set(key, { line: { price, title, color }, rank });
    }
  };
  for (const drawing of script.drawings) {
    if (drawing.type === "hline") {
      keep(drawing.price, drawing.label ?? drawing.role, roleColor(drawing.role), 3);
    } else if (drawing.type === "fib") {
      for (const level of drawing.levels) {
        keep(level.price, ratioLabel(level.ratio), fibColor(drawing), 2);
      }
    } else if (drawing.type === "zone") {
      const color = drawing.role === "buy" ? "#16b37d" : "#ef4f5f";
      keep(drawing.high, drawing.label ?? "Zone", color, 1);
      keep(drawing.low, drawing.label ?? "Zone", color, 1);
    }
  }
  return [...ranked.values()].map((entry) => entry.line);
}

export function priceSpan(script: ChartScript): { minValue: number; maxValue: number } {
  const prices = collectPrices(script);
  return { minValue: Math.min(...prices), maxValue: Math.max(...prices) };
}

export function sketchFromScript(script: ChartScript): ChartModel {
  const grouped = new Map<string, { high: number; low: number }>();
  for (const point of script.points) {
    if (point.price === null || point.when.hint === null) {
      continue;
    }
    const band = grouped.get(point.when.hint) ?? { high: point.price, low: point.price };
    band.high = Math.max(band.high, point.price);
    band.low = Math.min(band.low, point.price);
    grouped.set(point.when.hint, band);
  }
  const dates = [...grouped.keys()].sort();
  if (dates.length < 2) {
    const prices = collectPrices(script);
    const low = Math.min(...prices);
    const high = Math.max(...prices);
    grouped.set("2024-01-02", { high, low });
    grouped.set("2026-11-04", { high, low });
  }
  const candles: CandlePoint[] = [...grouped.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([time, band]) => ({
      time,
      open: band.low,
      high: band.high,
      low: band.low,
      close: band.high,
    }));
  return {
    candles,
    sma50: [],
    sma100: [],
    sma200: [],
    rsi: [],
    macd: [],
    macdSignal: [],
    macdHistogram: [],
  };
}

export function timeKey(time: Time): number {
  if (typeof time === "number") {
    return time;
  }
  if (typeof time === "string") {
    return Date.parse(`${time}T00:00:00Z`) / 1000;
  }
  return Date.UTC(time.year, time.month - 1, time.day) / 1000;
}

export function hintTime(hint: string, timeframe: Timeframe): Time {
  if (timeframe === "1day") {
    return hint;
  }
  return Math.floor(Date.parse(`${hint}T00:00:00Z`) / 1000) as Time;
}

export function roleColor(role: string): string {
  if (role === "buy" || role === "bull-case") {
    return "#16b37d";
  }
  if (role === "sell" || role === "bear-case" || role === "invalidation") {
    return "#ef4f5f";
  }
  if (role === "resistance") {
    return "#e6b422";
  }
  if (role === "support") {
    return "#2ba3e0";
  }
  return "#8ba3b4";
}

function fibColor(drawing: FibDrawing): string {
  if (drawing.role) {
    return roleColor(drawing.role);
  }
  return drawing.kind === "extension" ? "#16b37d" : "#e6b422";
}

function ratioLabel(ratio: number): string {
  return String(ratio);
}

function collectPrices(script: ChartScript): number[] {
  const prices = script.points.flatMap((point) => (point.price === null ? [] : [point.price]));
  for (const drawing of script.drawings) {
    if (drawing.type === "hline") {
      prices.push(drawing.price);
    } else if (drawing.type === "fib") {
      prices.push(...drawing.levels.map((level) => level.price));
    } else if (drawing.type === "zone") {
      prices.push(drawing.high, drawing.low);
    } else {
      prices.push(drawing.from.price, drawing.to.price);
    }
  }
  return prices.length > 0 ? prices : [0, 1];
}

function pointOf(value: unknown, index: number): WavePoint {
  const point = objectOf(value, `Punkt ${index + 1} ist kein Objekt.`);
  const price = point.price === null ? null : numberOf(point.price, `Preis von Punkt ${index + 1}`);
  const attach = point.attach === "pivot" || point.attach === "target" ? point.attach : null;
  if (attach === null) {
    fail(`Punkt ${index + 1} braucht attach pivot oder target.`);
  }
  const side = point.side === "high" || point.side === "low" || point.side === null ? point.side : undefined;
  if (side === undefined) {
    fail(`Punkt ${index + 1} braucht side high, low oder null.`);
  }
  const when = objectOf(point.when, `Punkt ${index + 1} braucht when.`);
  const status = when.status === "hint" || when.status === "open" ? when.status : null;
  if (status === null) {
    fail(`Punkt ${index + 1} braucht den Status hint oder open.`);
  }
  return {
    id: textOf(point.id, `id von Punkt ${index + 1}`, 40),
    label: textOf(point.label, `label von Punkt ${index + 1}`, 8),
    price,
    attach,
    side,
    when: {
      status,
      hint: dateOrNull(when.hint, `hint von Punkt ${index + 1}`),
      bar_time: when.bar_time === null ? null : textOf(when.bar_time, "bar_time", 40),
    },
  };
}

function drawingOf(value: unknown, index: number, ids: ReadonlySet<string>): Drawing {
  const drawing = objectOf(value, `Zeichnung ${index + 1} ist kein Objekt.`);
  if (drawing.type === "hline") {
    const from = drawing.from_point;
    if (from !== undefined && (typeof from !== "string" || !ids.has(from))) {
      fail(`Zeichnung ${index + 1} zeigt auf einen unbekannten Punkt.`);
    }
    return {
      type: "hline",
      role: textOf(drawing.role, "role", 40),
      price: numberOf(drawing.price, `Preis der Linie ${index + 1}`),
      from_point: from,
      extend: extendOf(drawing.extend),
      label: optionalText(drawing.label, 40),
    };
  }
  if (drawing.type === "fib") {
    if (drawing.kind !== "retracement" && drawing.kind !== "extension") {
      fail(`Fibonacci ${index + 1} braucht kind retracement oder extension.`);
    }
    const levels = arrayOf(drawing.levels, "levels").map((level) => {
      const row = objectOf(level, "Eine Fib-Stufe ist kein Objekt.");
      return {
        ratio: numberOf(row.ratio, "ratio"),
        price: numberOf(row.price, "Fib-Preis"),
      };
    });
    if (levels.length === 0 || levels.length > 12) {
      fail("Eine Fibonacci-Zeichnung braucht 1 bis 12 Stufen.");
    }
    return {
      type: "fib",
      kind: drawing.kind,
      role: drawing.role === undefined ? undefined : textOf(drawing.role, "role", 40),
      extend: extendOf(drawing.extend),
      label: optionalText(drawing.label, 40),
      levels,
    };
  }
  if (drawing.type === "zone") {
    if (drawing.role !== "buy" && drawing.role !== "sell") {
      fail(`Zone ${index + 1} braucht die Rolle buy oder sell.`);
    }
    const high = numberOf(drawing.high, "Zone oben");
    const low = numberOf(drawing.low, "Zone unten");
    if (high <= low) {
      fail(`Zone ${index + 1} braucht eine Oberkante über der Unterkante.`);
    }
    return {
      type: "zone",
      role: drawing.role,
      high,
      low,
      label: optionalText(drawing.label, 40),
    };
  }
  if (drawing.type === "trendline") {
    return {
      type: "trendline",
      role: textOf(drawing.role, "role", 40),
      label: optionalText(drawing.label, 40),
      from: anchorOf(drawing.from, "Anfang"),
      to: anchorOf(drawing.to, "Ende"),
    };
  }
  fail(`Zeichnung ${index + 1} hat einen unbekannten Typ.`);
}

function anchorOf(value: unknown, name: string): { price: number; when: string } {
  const anchor = objectOf(value, `${name} der Trendlinie fehlt.`);
  const when = anchor.when;
  if (typeof when !== "string" || !DATE.test(when)) {
    fail(`${name} der Trendlinie braucht ein Datum.`);
  }
  return { price: numberOf(anchor.price, `${name}-Preis`), when };
}

function extendOf(value: unknown): "right" | "left" | "both" | "none" | undefined {
  if (value === undefined) {
    return undefined;
  }
  if (value === "right" || value === "left" || value === "both" || value === "none") {
    return value;
  }
  fail("extend ist weder right, left, both noch none.");
}

function optionalText(value: unknown, max: number): string | undefined {
  if (value === undefined) {
    return undefined;
  }
  return textOf(value, "label", max);
}

function dateOrNull(value: unknown, name: string): string | null {
  if (value === null) {
    return null;
  }
  if (typeof value === "string" && DATE.test(value)) {
    return value;
  }
  fail(`${name} ist kein Datum.`);
}

function objectOf(value: unknown, message: string): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    fail(message);
  }
  return value as Record<string, unknown>;
}

function arrayOf(value: unknown, name: string): unknown[] {
  if (!Array.isArray(value)) {
    fail(`${name} muss eine Liste sein.`);
  }
  return value;
}

function textOf(value: unknown, name: string, max: number): string {
  if (typeof value !== "string") {
    fail(`${name} fehlt.`);
  }
  const text = value.trim();
  if (text.length === 0 || text.length > max) {
    fail(`${name} hat eine ungültige Länge.`);
  }
  return text;
}

function numberOf(value: unknown, name: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    fail(`${name} ist keine Zahl.`);
  }
  return value;
}

function fail(message: string): never {
  throw new Error(message);
}
