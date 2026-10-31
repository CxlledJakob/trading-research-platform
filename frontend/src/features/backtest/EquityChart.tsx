import { ColorType, LineSeries, createChart } from "lightweight-charts";
import { useEffect, useRef } from "react";

import { SERIES, chartChrome } from "../../design/palette";
import { useTheme } from "../../design/theme";
import { equityPoints } from "./backtestView";
import type { EquityRow } from "../../services/backtests";

export function EquityChart({ rows }: { rows: EquityRow[] }) {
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
      timeScale: { borderColor: chrome.grid },
    });
    const series = chart.addSeries(LineSeries, {
      color: SERIES.blue,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    series.setData(equityPoints(rows));
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [rows, theme]);

  return <div ref={container} className="equity-chart" role="img" aria-label="Equity" />;
}
