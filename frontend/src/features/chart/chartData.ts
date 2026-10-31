import type { Time, UTCTimestamp } from "lightweight-charts";

import { CHART_DOWN, CHART_UP } from "../../design/palette";
import type { RecentChart } from "../../app/recent";
import type { AnalysisPoint, AssetSummary, BarPoint, Timeframe } from "../../services/market";

export type ChartTime = Time;

export function chosenAsset(
  assets: readonly AssetSummary[],
  requested: string,
  recent: readonly RecentChart[],
): string {
  const known = new Set(assets.map((asset) => asset.asset_id));
  if (known.has(requested)) {
    return requested;
  }
  return recent.find((item) => known.has(item.assetId))?.assetId ?? assets[0]?.asset_id ?? "";
}

export type CandlePoint = {
  time: ChartTime;
  open: number;
  high: number;
  low: number;
  close: number;
};

export type LinePoint = {
  time: ChartTime;
  value: number;
};

export type HistogramPoint = {
  time: ChartTime;
  value: number;
  color: string;
};

export type ChartMarker = {
  time: ChartTime;
  position: "aboveBar" | "belowBar";
  shape: "arrowUp" | "arrowDown";
  color: string;
  text: string;
};

export type PriceLine = {
  price: number;
  color: string;
  title: string;
};

export type ChartModel = {
  candles: CandlePoint[];
  sma50: LinePoint[];
  sma100: LinePoint[];
  sma200: LinePoint[];
  rsi: LinePoint[];
  macd: LinePoint[];
  macdSignal: LinePoint[];
  macdHistogram: HistogramPoint[];
};

export function chartTimeframes(
  deepIntraday: boolean,
): { value: Timeframe; label: string }[] {
  const frames: { value: Timeframe; label: string }[] = [
    { value: "1day", label: "Daily" },
    { value: "4h", label: "4 Stunden" },
  ];
  if (deepIntraday) {
    frames.push({ value: "5min", label: "5 Minuten" });
  }
  return frames;
}

export function chartTime(timestamp: string, timeframe: Timeframe): ChartTime {
  if (timeframe === "1day") {
    return timestamp.slice(0, 10);
  }
  const millis = Date.parse(timestamp);
  if (Number.isNaN(millis)) {
    throw new Error("invalid timestamp");
  }
  return Math.floor(millis / 1000) as UTCTimestamp;
}

export function buildChartModel(
  bars: readonly BarPoint[],
  points: readonly AnalysisPoint[],
  timeframe: Timeframe,
): ChartModel {
  const analysis = new Map(points.map((point) => [point.timestamp, point]));
  const candles: CandlePoint[] = [];
  const sma50: LinePoint[] = [];
  const sma100: LinePoint[] = [];
  const sma200: LinePoint[] = [];
  const rsi: LinePoint[] = [];
  const macd: LinePoint[] = [];
  const macdSignal: LinePoint[] = [];
  const macdHistogram: HistogramPoint[] = [];

  for (const bar of bars) {
    const time = chartTime(bar.timestamp, timeframe);
    const open = numberOrNull(bar.open);
    const high = numberOrNull(bar.high);
    const low = numberOrNull(bar.low);
    const close = numberOrNull(bar.close);
    if (open === null || high === null || low === null || close === null) {
      continue;
    }
    candles.push({ time, open, high, low, close });
    const point = analysis.get(bar.timestamp);
    if (!point) {
      continue;
    }
    pushLine(sma50, time, point.sma_50);
    pushLine(sma100, time, point.sma_100);
    pushLine(sma200, time, point.sma_200);
    pushLine(rsi, time, point.rsi);
    pushLine(macd, time, point.macd);
    pushLine(macdSignal, time, point.macd_signal);
    const histogram = numberOrNull(point.macd_histogram);
    if (histogram !== null) {
      macdHistogram.push({
        time,
        value: histogram,
        color: histogram < 0 ? CHART_DOWN : CHART_UP,
      });
    }
  }

  return { candles, sma50, sma100, sma200, rsi, macd, macdSignal, macdHistogram };
}

function pushLine(target: LinePoint[], time: ChartTime, value: string | null): void {
  const parsed = numberOrNull(value);
  if (parsed !== null) {
    target.push({ time, value: parsed });
  }
}

function numberOrNull(value: string | null): number | null {
  if (value === null) {
    return null;
  }
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}
