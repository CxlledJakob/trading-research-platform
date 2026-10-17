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

import type { Timeframe } from "../../services/market";
import type { ChartMarker, ChartModel, PriceLine } from "./chartData";

type PriceChartProps = {
  model: ChartModel;
  timeframe: Timeframe;
  markers?: ChartMarker[];
  priceLines?: PriceLine[];
};

const NO_MARKERS: ChartMarker[] = [];
const NO_LINES: PriceLine[] = [];

export function PriceChart({
  model,
  timeframe,
  markers = NO_MARKERS,
  priceLines = NO_LINES,
}: PriceChartProps) {
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = container.current;
    if (element === null) {
      return;
    }
    const chart = createChart(element, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#101418" },
        textColor: "#93a1af",
      },
      grid: {
        vertLines: { color: "#2a3440" },
        horzLines: { color: "#2a3440" },
      },
      rightPriceScale: { borderColor: "#2a3440" },
      timeScale: {
        borderColor: "#2a3440",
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
      upColor: "#9dcea8",
      downColor: "#d08b86",
      borderVisible: false,
      wickUpColor: "#9dcea8",
      wickDownColor: "#d08b86",
    });
    const sma50 = chart.addSeries(LineSeries, line("#8fb7d6"));
    const sma100 = chart.addSeries(LineSeries, line("#d7c4a3"));
    const sma200 = chart.addSeries(LineSeries, line("#c4b4d6"));
    const rsi = chart.addSeries(LineSeries, line("#8fb7d6"), 1);
    const macd = chart.addSeries(LineSeries, line("#8fb7d6"), 2);
    const macdSignal = chart.addSeries(LineSeries, line("#d7c4a3"), 2);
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
    for (const priceLine of priceLines) {
      candles.createPriceLine({
        price: priceLine.price,
        color: priceLine.color,
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: priceLine.title,
      });
    }
    const panes = chart.panes();
    panes[0]?.setStretchFactor(3);
    panes[1]?.setStretchFactor(1);
    panes[2]?.setStretchFactor(1);
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [model, timeframe, markers, priceLines]);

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
