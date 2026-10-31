import { CHART_DOWN, CHART_UP } from "../../design/palette";
import { chartTime, type ChartMarker, type PriceLine } from "../chart/chartData";
import type { EquityRow, JournalRow, RunSummary } from "../../services/backtests";

const ENTRY_COLOR = CHART_UP;
const EXIT_COLOR = CHART_DOWN;

const EXIT_LABELS: Record<string, string> = {
  exit: "Verkauf",
  stop: "Stop",
  trailing: "Trail",
  target: "Ziel",
  partial: "Teilverkauf",
  end: "Ende",
};

export type BacktestForm = {
  assetId: string;
  strategy: "sma_cross" | "protected_entry";
  period: string;
  stop: string;
  target: string;
  trail: string;
  targetQuantity: string;
  sizingMethod: "fixed_units" | "fixed_amount" | "account_percent" | "risk_percent";
  compounding: boolean;
  units: string;
  amount: string;
  percent: string;
  sizingStop: string;
  costMode: "zero" | "trade_republic" | "ing" | "explicit";
  fixed: string;
  costPercent: string;
  minimum: string;
  maximum: string;
  freeThreshold: string;
  spread: string;
  slippage: string;
  start: string;
  end: string;
};

export function backtestBody(form: BacktestForm): unknown {
  return {
    asset_id: form.assetId,
    strategy: form.strategy,
    parameters:
      form.strategy === "sma_cross"
        ? { period: blank(form.period) === null ? null : Number(form.period) }
        : {
            stop: blank(form.stop),
            target: blank(form.target),
            trail: blank(form.trail),
            target_quantity: blank(form.targetQuantity),
          },
    sizing: {
      method: form.sizingMethod,
      compounding: form.compounding,
      units: form.sizingMethod === "fixed_units" ? blank(form.units) : null,
      amount: form.sizingMethod === "fixed_amount" ? blank(form.amount) : null,
      percent:
        form.sizingMethod === "account_percent" || form.sizingMethod === "risk_percent"
          ? blank(form.percent)
          : null,
      stop: form.sizingMethod === "risk_percent" ? blank(form.sizingStop) : null,
    },
    costs:
      form.costMode === "explicit"
        ? {
            fixed: blank(form.fixed),
            percent: blank(form.costPercent),
            minimum: blank(form.minimum),
            maximum: blank(form.maximum),
            free_threshold: blank(form.freeThreshold),
            spread: blank(form.spread),
            slippage: blank(form.slippage),
          }
        : { preset: form.costMode },
    start: form.start ? `${form.start}T00:00:00Z` : null,
    end: form.end ? `${form.end}T23:59:59Z` : null,
  };
}

export function tradeMarkers(journal: readonly JournalRow[]): ChartMarker[] {
  const markers: Array<ChartMarker & { order: number }> = [];
  journal.forEach((row, index) => {
    markers.push({
      time: chartTime(row.entry_time, "1day"),
      position: "belowBar",
      shape: "arrowUp",
      color: ENTRY_COLOR,
      text: "Kauf",
      order: index * 2,
    });
    markers.push({
      time: chartTime(row.exit_time, "1day"),
      position: "aboveBar",
      shape: "arrowDown",
      color: EXIT_COLOR,
      text: EXIT_LABELS[row.exit_role] ?? row.exit_role,
      order: index * 2 + 1,
    });
  });
  return markers
    .sort((left, right) => {
      const time = String(left.time).localeCompare(String(right.time));
      return time === 0 ? left.order - right.order : time;
    })
    .map(({ order, ...marker }) => {
      void order;
      return marker;
    });
}

export function protectionLines(run: RunSummary): PriceLine[] {
  const lines: PriceLine[] = [];
  const stop = price(run.protection_stop);
  const target = price(run.protection_target);
  if (stop !== null) {
    lines.push({ price: stop, color: EXIT_COLOR, title: "Stop" });
  }
  if (target !== null) {
    lines.push({ price: target, color: ENTRY_COLOR, title: "Ziel" });
  }
  return lines;
}

export function equityPoints(rows: readonly EquityRow[]): { time: string; value: number }[] {
  return rows.flatMap((row) => {
    const value = Number(row.equity);
    if (!Number.isFinite(value)) {
      return [];
    }
    return [{ time: String(chartTime(row.timestamp, "1day")), value }];
  });
}

export function exitLabel(role: string): string {
  return EXIT_LABELS[role] ?? role;
}

function blank(value: string): string | null {
  const text = value.trim();
  return text ? text : null;
}

function price(value: string | null): number | null {
  if (value === null || !/^-?\d+(\.\d+)?$/.test(value)) {
    return null;
  }
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}
