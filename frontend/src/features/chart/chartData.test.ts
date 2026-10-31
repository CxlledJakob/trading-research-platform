import { expect, it } from "vitest";

import { CHART_DOWN } from "../../design/palette";
import { seriesPath, type AssetSummary } from "../../services/market";
import { buildChartModel, chartTime, chartTimeframes, chosenAsset } from "./chartData";

it("opens the asked asset, then the last chart, then the first asset", () => {
  const assets = [{ asset_id: "asset-a" }, { asset_id: "asset-b" }] as AssetSummary[];
  const recent = [
    { assetId: "asset-gone", label: "Alt" },
    { assetId: "asset-b", label: "B" },
  ];
  expect(chosenAsset(assets, "asset-a", recent)).toBe("asset-a");
  expect(chosenAsset(assets, "asset-unknown", recent)).toBe("asset-b");
  expect(chosenAsset(assets, "", [])).toBe("asset-a");
  expect(chosenAsset([], "asset-a", recent)).toBe("");
});

it("keeps a daily session label on its UTC date", () => {
  expect(chartTime("2024-01-02T00:00:00+00:00", "1day")).toBe("2024-01-02");
});

it("keeps a four-hour bar on its UTC instant", () => {
  expect(chartTime("2024-01-02T08:00:00Z", "4h")).toBe(Date.parse("2024-01-02T08:00:00Z") / 1000);
});

it("keeps a five-minute bar on its UTC instant", () => {
  expect(chartTime("2024-01-15T08:00:00Z", "5min")).toBe(
    Date.parse("2024-01-15T08:00:00Z") / 1000,
  );
});

it("offers five minutes only for a deep asset", () => {
  expect(chartTimeframes(false).map((item) => item.value)).toEqual(["1day", "4h"]);
  expect(chartTimeframes(true).map((item) => item.label)).toEqual([
    "Daily",
    "4 Stunden",
    "5 Minuten",
  ]);
});

it("drops warmup values and keeps the candle", () => {
  const model = buildChartModel(
    [
      {
        timestamp: "2024-01-02T00:00:00+00:00",
        open: "10",
        high: "12",
        low: "9",
        close: "11",
      },
    ],
    [
      {
        timestamp: "2024-01-02T00:00:00+00:00",
        sma_50: null,
        sma_100: null,
        sma_200: null,
        rsi: null,
        macd: "0.5",
        macd_signal: null,
        macd_histogram: "-0.2",
      },
    ],
    "1day",
  );

  expect(model.candles).toEqual([{ time: "2024-01-02", open: 10, high: 12, low: 9, close: 11 }]);
  expect(model.sma50).toEqual([]);
  expect(model.macd).toEqual([{ time: "2024-01-02", value: 0.5 }]);
  expect(model.macdHistogram[0]?.color).toBe(CHART_DOWN);
});

it("requests an inclusive UTC day", () => {
  expect(seriesPath("asset-sie", "bars", "1day", "2024-01-01", "2024-01-31")).toBe(
    "/assets/asset-sie/bars?timeframe=1day&start=2024-01-01T00%3A00%3A00Z&end=2024-01-31T23%3A59%3A59Z",
  );
});
