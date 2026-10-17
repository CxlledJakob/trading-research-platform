import { ColorType, LineSeries, createChart } from "lightweight-charts";
import { useEffect, useRef } from "react";

import { equityPoints } from "./backtestView";
import type { EquityRow } from "../../services/backtests";

export function EquityChart({ rows }: { rows: EquityRow[] }) {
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
      timeScale: { borderColor: "#2a3440" },
    });
    const series = chart.addSeries(LineSeries, {
      color: "#8fb7d6",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    series.setData(equityPoints(rows));
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [rows]);

  return <div ref={container} className="equity-chart" role="img" aria-label="Equity" />;
}
