import { expect, it } from "vitest";

import type { JournalRow, RunSummary } from "../../services/backtests";
import { backtestBody, equityPoints, protectionLines, tradeMarkers, type BacktestForm } from "./backtestView";

const form: BacktestForm = {
  assetId: "asset-demo",
  strategy: "sma_cross",
  period: "50",
  stop: "90",
  target: "120",
  trail: "0.02",
  targetQuantity: "1",
  sizingMethod: "fixed_units",
  compounding: true,
  units: "1",
  amount: "1000",
  percent: "0.1",
  sizingStop: "80",
  costMode: "zero",
  fixed: "0",
  costPercent: "0",
  minimum: "0",
  maximum: "",
  freeThreshold: "0",
  spread: "0",
  slippage: "0",
  start: "2024-01-01",
  end: "",
};

it("sends only the fields the selected strategy and preset use", () => {
  const body = backtestBody(form) as {
    parameters: { period?: number; stop?: string };
    costs: { preset?: string };
    start: string;
    end: null;
  };

  expect(body.parameters).toEqual({ period: 50 });
  expect(body.costs).toEqual({ preset: "zero" });
  expect(body.start).toBe("2024-01-01T00:00:00Z");
  expect(body.end).toBeNull();
});

it("sends the stop for a protected entry and explicit costs without a preset", () => {
  const body = backtestBody({
    ...form,
    strategy: "protected_entry",
    sizingMethod: "risk_percent",
    costMode: "explicit",
  }) as {
    parameters: { stop: string; target: string };
    sizing: { stop: string; units: null };
    costs: { preset?: string; fixed: string };
  };

  expect(body.parameters.stop).toBe("90");
  expect(body.parameters.target).toBe("120");
  expect(body.sizing.stop).toBe("80");
  expect(body.sizing.units).toBeNull();
  expect(body.costs.preset).toBeUndefined();
  expect(body.costs.fixed).toBe("0");
});

it("places entries below the bar and exits above it in time order", () => {
  const journal: JournalRow[] = [
    {
      entry_time: "2024-01-03T00:00:00Z",
      entry_price: "100",
      exit_time: "2024-01-02T00:00:00Z",
      exit_price: "90",
      quantity: "1",
      exit_role: "stop",
      net_pnl: "-10",
      currency: "EUR",
    },
  ];

  expect(tradeMarkers(journal).map((marker) => [marker.time, marker.text, marker.position])).toEqual([
    ["2024-01-02", "Stop", "aboveBar"],
    ["2024-01-03", "Kauf", "belowBar"],
  ]);
});

it("draws a stop and a target and skips a trail", () => {
  const run = {
    protection_stop: "90",
    protection_target: "120",
    protection_trail: "0.02",
  } as RunSummary;

  expect(protectionLines(run).map((line) => line.title)).toEqual(["Stop", "Ziel"]);
  expect(equityPoints([{ timestamp: "2024-01-02T00:00:00Z", equity: "10010", drawdown: "0" }])).toEqual([
    { time: "2024-01-02", value: 10010 },
  ]);
});
