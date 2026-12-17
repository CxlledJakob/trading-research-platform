import {
  CandlestickSeries,
  ColorType,
  HistogramSeries,
  LineSeries,
  LineStyle,
  createChart,
  createSeriesMarkers,
  type Time,
} from "lightweight-charts";
import { useEffect, useRef } from "react";

import { CHART_DOWN, CHART_UP, SERIES, chartChrome } from "../../design/palette";
import { useTheme } from "../../design/theme";
import type { Timeframe } from "../../services/market";
import type { ChartMarker, ChartModel, PriceLine } from "./chartData";
import { scriptLines, type ChartScript } from "./overlay";
import { ScriptPrimitive } from "./overlayView";

type PriceChartProps = {
  model: ChartModel;
  timeframe: Timeframe;
  markers?: ChartMarker[];
  priceLines?: PriceLine[];
  script?: ChartScript | null;
};

const NO_MARKERS: ChartMarker[] = [];
const NO_LINES: PriceLine[] = [];

export function PriceChart({
  model,
  timeframe,
  markers = NO_MARKERS,
  priceLines = NO_LINES,
  script = null,
}: PriceChartProps) {
  const container = useRef<HTMLDivElement>(null);
  const { theme } = useTheme();

  useEffect(() => {
    const element = container.current;
    if (element === null) {
      return;
    }
    const chrome = chartChrome();
    const chart = createChart(element, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: chrome.text,
        fontFamily: "Inter Variable, Segoe UI, sans-serif",
      },
      grid: {
        vertLines: { color: chrome.grid },
        horzLines: { color: chrome.grid },
      },
      rightPriceScale: { borderColor: chrome.grid },
      timeScale: {
        borderColor: chrome.grid,
        timeVisible: timeframe === "4h",
        secondsVisible: false,
      },
      localization:
        timeframe === "4h"
          ? {
              timeFormatter: (time: Time) => formatUtc(time),
            }
          : undefined,
    });
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: CHART_UP,
      downColor: CHART_DOWN,
      borderVisible: false,
      wickUpColor: CHART_UP,
      wickDownColor: CHART_DOWN,
    });
    const sma50 = chart.addSeries(LineSeries, line(SERIES.blue));
    const sma100 = chart.addSeries(LineSeries, line(SERIES.pink));
    const sma200 = chart.addSeries(LineSeries, line(SERIES.violet));
    const rsi = chart.addSeries(LineSeries, line(SERIES.blue), 1);
    const macd = chart.addSeries(LineSeries, line(SERIES.blue), 2);
    const macdSignal = chart.addSeries(LineSeries, line(SERIES.pink), 2);
    const histogram = chart.addSeries(HistogramSeries, { priceLineVisible: false }, 2);
    candles.setData(model.candles);
    sma50.setData(model.sma50);
    sma100.setData(model.sma100);
    sma200.setData(model.sma200);
    rsi.setData(model.rsi);
    macd.setData(model.macd);
    macdSignal.setData(model.macdSignal);
    histogram.setData(model.macdHistogram);
    createSeriesMarkers(candles, markers);
    const lines = script ? scriptLines(script) : priceLines;
    for (const priceLine of lines) {
      candles.createPriceLine({
        price: priceLine.price,
        color: priceLine.color,
        lineWidth: 1,
        lineStyle: script ? LineStyle.Solid : LineStyle.Dashed,
        axisLabelVisible: true,
        title: priceLine.title,
      });
    }
    const primitive = script ? new ScriptPrimitive(script, model.candles, timeframe) : null;
    if (primitive) {
      candles.attachPrimitive(primitive);
    }
    const panes = chart.panes();
    panes[0]?.setStretchFactor(3);
    panes[1]?.setStretchFactor(1);
    panes[2]?.setStretchFactor(1);
    chart.timeScale().fitContent();
    return () => {
      if (primitive) {
        candles.detachPrimitive(primitive);
      }
      chart.remove();
    };
  }, [model, timeframe, markers, priceLines, script, theme]);

  return <div ref={container} className="price-chart" role="img" aria-label="Kurschart" />;
}

function line(color: string) {
  return {
    color,
    lineWidth: 2 as const,
    priceLineVisible: false,
    lastValueVisible: false,
  };
}

function formatUtc(time: Time): string {
  if (typeof time === "number") {
    return new Date(time * 1000).toISOString().slice(0, 16).replace("T", " ");
  }
  if (typeof time === "string") {
    return time;
  }
  const month = String(time.month).padStart(2, "0");
  const day = String(time.day).padStart(2, "0");
  return `${time.year}-${month}-${day}`;
}
