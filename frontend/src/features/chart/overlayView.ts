import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type {
  AutoscaleInfo,
  IChartApiBase,
  IPrimitivePaneView,
  ISeriesApi,
  ISeriesPrimitive,
  SeriesAttachedParameter,
  Time,
} from "lightweight-charts";

import type { Timeframe } from "../../services/market";
import type { CandlePoint } from "./chartData";
import { hintTime, priceSpan, roleColor, timeKey, type ChartScript, type WavePoint } from "./overlay";

type Host = {
  chart: () => IChartApiBase<Time> | undefined;
  series: () => ISeriesApi<"Candlestick", Time> | undefined;
};

type Layer = "back" | "front";

export class ScriptPrimitive implements ISeriesPrimitive<Time> {
  private chartApi: IChartApiBase<Time> | undefined;
  private seriesApi: ISeriesApi<"Candlestick", Time> | undefined;
  private readonly views: readonly IPrimitivePaneView[];

  constructor(
    private readonly script: ChartScript,
    candles: readonly CandlePoint[],
    timeframe: Timeframe,
  ) {
    const back = new ScriptPainter(this, script, candles, timeframe, "back");
    const front = new ScriptPainter(this, script, candles, timeframe, "front");
    this.views = [
      { zOrder: () => "bottom", renderer: () => back },
      { zOrder: () => "top", renderer: () => front },
    ];
  }

  attached(param: SeriesAttachedParameter<Time>): void {
    this.chartApi = param.chart;
    this.seriesApi = param.series as ISeriesApi<"Candlestick", Time>;
  }

  detached(): void {
    this.chartApi = undefined;
    this.seriesApi = undefined;
  }

  chart(): IChartApiBase<Time> | undefined {
    return this.chartApi;
  }

  series(): ISeriesApi<"Candlestick", Time> | undefined {
    return this.seriesApi;
  }

  paneViews(): readonly IPrimitivePaneView[] {
    return this.views;
  }

  autoscaleInfo(): AutoscaleInfo {
    return { priceRange: priceSpan(this.script) };
  }
}

class ScriptPainter {
  constructor(
    private readonly host: Host,
    private readonly script: ChartScript,
    private readonly candles: readonly CandlePoint[],
    private readonly timeframe: Timeframe,
    private readonly layer: Layer,
  ) {}

  draw(target: CanvasRenderingTarget2D): void {
    const chart = this.host.chart();
    const series = this.host.series();
    if (!chart || !series) {
      return;
    }
    target.useMediaCoordinateSpace(({ context, mediaSize }) => {
      if (this.layer === "back") {
        this.zones(context, series, mediaSize.width);
        return;
      }
      this.trends(context, chart, series);
      this.waves(context, chart, series, mediaSize.width);
    });
  }

  private zones(context: CanvasRenderingContext2D, series: ISeriesApi<"Candlestick", Time>, width: number) {
    for (const drawing of this.script.drawings) {
      if (drawing.type !== "zone") {
        continue;
      }
      const top = series.priceToCoordinate(drawing.high);
      const bottom = series.priceToCoordinate(drawing.low);
      if (top === null || bottom === null) {
        continue;
      }
      const buy = drawing.role === "buy";
      context.fillStyle = buy ? "rgba(22, 179, 125, 0.16)" : "rgba(239, 79, 95, 0.16)";
      context.fillRect(0, Math.min(top, bottom), width, Math.abs(bottom - top));
      if (!drawing.label) {
        continue;
      }
      context.font = "600 13px Inter Variable, Segoe UI, sans-serif";
      context.fillStyle = buy ? "#16b37d" : "#ef4f5f";
      context.textAlign = "right";
      context.textBaseline = "middle";
      context.fillText(drawing.label, width - 72, (top + bottom) / 2);
    }
  }

  private trends(
    context: CanvasRenderingContext2D,
    chart: IChartApiBase<Time>,
    series: ISeriesApi<"Candlestick", Time>,
  ) {
    context.lineWidth = 2;
    context.font = "600 13px Inter Variable, Segoe UI, sans-serif";
    context.textAlign = "left";
    context.textBaseline = "bottom";
    for (const drawing of this.script.drawings) {
      if (drawing.type !== "trendline") {
        continue;
      }
      const from = this.place(chart, series, drawing.from.when, drawing.from.price);
      const to = this.place(chart, series, drawing.to.when, drawing.to.price);
      if (!from || !to) {
        continue;
      }
      context.strokeStyle = "#e6b422";
      context.beginPath();
      context.moveTo(from.x, from.y);
      context.lineTo(to.x, to.y);
      context.stroke();
      if (drawing.label) {
        context.fillStyle = roleColor(drawing.role);
        context.textAlign = "center";
        context.fillText(drawing.label, (from.x + to.x) / 2, (from.y + to.y) / 2);
      }
    }
  }

  private waves(
    context: CanvasRenderingContext2D,
    chart: IChartApiBase<Time>,
    series: ISeriesApi<"Candlestick", Time>,
    width: number,
  ) {
    context.font = "600 12px Inter Variable, Segoe UI, sans-serif";
    context.textAlign = "center";
    context.textBaseline = "middle";
    const stack = new Map<string, number>();
    for (const point of this.script.points) {
      if (point.price === null) {
        continue;
      }
      const y = series.priceToCoordinate(point.price);
      if (y === null) {
        continue;
      }
      const x = point.when.hint
        ? this.xOf(chart, hintTime(point.when.hint, this.timeframe))
        : width - 78;
      if (x === null) {
        continue;
      }
      const key = `${point.when.hint ?? "open"}:${point.price}`;
      const slot = stack.get(key) ?? 0;
      stack.set(key, slot + 1);
      const direction = point.side === "low" ? 1 : -1;
      this.pill(context, point, x, y + direction * (16 + slot * 18));
    }
  }

  private pill(context: CanvasRenderingContext2D, point: WavePoint, x: number, y: number) {
    const color = point.attach === "target" ? "#e6b422" : point.side === "low" ? "#2ba3e0" : "#16b37d";
    const box = context.measureText(point.label).width + 12;
    context.beginPath();
    context.roundRect(x - box / 2, y - 9, box, 18, 9);
    context.fillStyle = "rgba(8, 16, 28, 0.88)";
    context.fill();
    context.lineWidth = 1.5;
    context.strokeStyle = color;
    context.stroke();
    context.fillStyle = color;
    context.fillText(point.label, x, y);
  }

  private place(
    chart: IChartApiBase<Time>,
    series: ISeriesApi<"Candlestick", Time>,
    when: string,
    price: number,
  ) {
    const x = this.xOf(chart, hintTime(when, this.timeframe));
    const y = series.priceToCoordinate(price);
    if (x === null || y === null) {
      return null;
    }
    return { x, y };
  }

  private xOf(chart: IChartApiBase<Time>, time: Time): number | null {
    const direct = chart.timeScale().timeToCoordinate(time);
    if (direct !== null) {
      return direct;
    }
    if (this.candles.length < 2) {
      return null;
    }
    const first = this.candles[0];
    const last = this.candles[this.candles.length - 1];
    if (!first || !last) {
      return null;
    }
    const left = chart.timeScale().timeToCoordinate(first.time);
    const right = chart.timeScale().timeToCoordinate(last.time);
    if (left === null || right === null) {
      return null;
    }
    const span = timeKey(last.time) - timeKey(first.time);
    if (span === 0) {
      return left;
    }
    return left + ((timeKey(time) - timeKey(first.time)) / span) * (right - left);
  }
}
