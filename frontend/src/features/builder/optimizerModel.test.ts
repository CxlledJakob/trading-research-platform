import { describe, expect, it } from "vitest";

import type { SavedVersion } from "../../services/library";
import type { GridJob, GridPreview } from "../../services/optimizer";
import {
  algorithmText,
  constraintText,
  dataModeLabel,
  newTerm,
  objectiveText,
  percentToFraction,
  resultMetrics,
  defaultDirection,
  errorLabel,
  gridBody,
  metricText,
  previewText,
  progressText,
  rangeRows,
  valuesText,
  type OptimizerForm,
} from "./optimizerModel";

const version: SavedVersion = {
  version: 2,
  program: { ir_version: 1, body: [] },
  parameters: [
    {
      name: "periode",
      kind: "integer",
      default: "20",
      minimum: "10",
      maximum: "50",
      step: "5",
      optimizer_enabled: true,
    },
    {
      name: "filter",
      kind: "boolean",
      default: "true",
      minimum: null,
      maximum: null,
      step: null,
      optimizer_enabled: false,
    },
  ],
  notes: "",
  created_at: "2026-10-20T00:00:00Z",
};

const form: OptimizerForm = {
  assetId: "asset-aapl",
  sizingMethod: "account_percent",
  sizingValue: " 10 ",
  compounding: false,
  costPreset: "ing",
  start: "2020-01-01",
  end: "",
  dataMode: "train",
  terms: [{ metric: "sharpe", direction: "maximize", weight: " 2 " }],
  constraints: [
    { metric: "max_drawdown", bound: "<=", limit: "12,5" },
    { metric: "trade_count", bound: ">=", limit: " 10 " },
  ],
  algorithm: "grid",
  budget: "100",
  seedMode: "fixed",
  seed: "0",
};

describe("optimizer model", () => {
  it("starts the ranges from the saved version", () => {
    const rows = rangeRows(version);

    expect(rows.map((row) => [row.name, row.enabled, row.minimum, row.step])).toEqual([
      ["periode", true, "10", "5"],
      ["filter", false, "", ""],
    ]);
  });

  it("builds the request with narrowed and switched-off ranges", () => {
    const rows = rangeRows(version);
    rows[0] = { ...rows[0], minimum: "20", maximum: " ", step: "10" };

    const body = gridBody("s-1", 2, form, rows);

    expect(body.strategy_id).toBe("s-1");
    expect(body.version).toBe(2);
    expect(body.data_mode).toBe("train");
    expect(body.start).toBe("2020-01-01T00:00:00Z");
    expect(body.end).toBeNull();
    expect(body.ranges).toEqual([
      { name: "periode", enabled: true, minimum: "20", maximum: null, step: "10" },
      { name: "filter", enabled: false, minimum: null, maximum: null, step: null },
    ]);
    expect(body.sizing).toEqual({
      method: "account_percent",
      compounding: false,
      units: null,
      amount: null,
      percent: "10",
      stop: null,
    });
    expect(body.costs).toEqual({ preset: "ing" });
    expect(body.objective).toEqual([{ metric: "sharpe", direction: "maximize", weight: "2" }]);
    expect(body.constraints).toEqual([
      { metric: "max_drawdown", bound: "<=", limit: "0.125" },
      { metric: "trade_count", bound: ">=", limit: "10" },
    ]);
  });

  it("turns percent into exact fractions", () => {
    expect(
      ["25", "12.5", "150", "0", "0.5", "-10", "abc"].map(percentToFraction),
    ).toEqual(["0.25", "0.125", "1.5", "0", "0.005", "-0.1", "abc"]);
  });

  it("describes objective and constraints and picks free metrics", () => {
    const terms = [
      { metric: "net_profit", direction: "maximize" as const, weight: "2" },
      { metric: "max_drawdown", direction: "minimize" as const, weight: "1" },
    ];
    const job = {
      objective: terms,
      constraints: [{ metric: "trade_count", bound: ">=" as const, limit: "5" }],
    } as GridJob;

    expect(objectiveText(terms)).toBe("2 × Nettogewinn ↑ + 1 × Max. Drawdown ↓");
    expect(constraintText({ metric: "max_drawdown", bound: "<=", limit: "0.25" })).toBe(
      "Max. Drawdown höchstens 25.00 %",
    );
    expect(resultMetrics(job, ["net_profit", "sharpe"])).toEqual([
      "net_profit",
      "max_drawdown",
      "trade_count",
      "sharpe",
    ]);
    expect(newTerm(terms)).toEqual({ metric: "return", direction: "maximize", weight: "1" });
  });

  it("names the two data bases and the default directions", () => {
    expect(dataModeLabel("train")).toBe("Train / Validation / Test (60/20/20)");
    expect(dataModeLabel("full")).toBe("Gesamter Zeitraum (ohne Holdout-Schutz)");
    expect(defaultDirection("max_drawdown")).toBe("minimize");
    expect(defaultDirection("net_profit")).toBe("maximize");
  });

  it("formats metrics, values, progress, and known errors", () => {
    const job = { done: 7, total: 21 } as GridJob;

    expect(metricText("return", "0.1234")).toBe("12.34 %");
    expect(metricText("trade_count", "3")).toBe("3");
    expect(metricText("sharpe", null)).toBe("–");
    expect(metricText("net_profit", "1234.5")).toBe("1234.50");
    expect(
      valuesText({
        candidate: 0,
        values: { a: 5, b: true },
        metrics: {},
        error: null,
        score: "1.0000",
        constraints: [],
        valid: true,
        validation_metrics: null,
        validation_error: null,
        validation_score: null,
        validation_valid: null,
      }),
    ).toBe("a = 5, b = Ja");
    expect(progressText(job)).toBe("7 / 21 Kandidaten (33 %)");
    expect(errorLabel("interrupted by a restart")).toContain("Neustart");
    expect(errorLabel("anderes")).toBe("anderes");
  });

  it("sends budget and seed only for TPE", () => {
    const rows = rangeRows(version);
    const fixed = { ...form, algorithm: "tpe" as const, budget: " 250 ", seed: "" };

    expect(gridBody("s-1", 2, form, rows)).toMatchObject({
      algorithm: "grid",
      budget: null,
      seed: null,
    });
    expect(gridBody("s-1", 2, fixed, rows)).toMatchObject({
      algorithm: "tpe",
      budget: "250",
      seed: "0",
    });
    expect(gridBody("s-1", 2, { ...fixed, seedMode: "random" }, rows).seed).toBeNull();
  });

  it("describes the search method and the grid fallback", () => {
    const tpe = {
      algorithm: "tpe",
      requested_algorithm: "tpe",
      total: 100,
      grid_size: 4000,
      seed: 42,
      random_seed: true,
    } as GridJob;
    const fallback = { ...tpe, algorithm: "grid", seed: null } as GridJob;
    const preview = {
      candidates: 21,
      limit: 5000,
      grid_size: 21,
      algorithm: "grid",
      requested_algorithm: "tpe",
    } as GridPreview;

    expect(algorithmText(tpe)).toBe(
      "Intelligent (TPE): 100 von 4000 möglichen Kandidaten, Seed 42 (zufällig gezogen)",
    );
    expect(algorithmText(fallback)).toContain("deckte das ganze Raster ab");
    expect(previewText(preview)).toContain("es läuft das Raster");
  });
});
