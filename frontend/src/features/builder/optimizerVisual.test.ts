import { describe, expect, it } from "vitest";

import { heatmap, pageCount, ranking, variedNames, type VisualPoint } from "./optimizerVisual";

function point(
  candidate: number,
  values: VisualPoint["values"],
  score: number,
  valid = true,
): VisualPoint {
  return { candidate, values, score, valid, error: null };
}

describe("optimizer visuals", () => {
  it("keeps only parameters that actually change", () => {
    const points = [
      point(0, { a: 1, b: true, fixed: 3 }, 0.2),
      point(1, { a: 2, b: false, fixed: 3 }, 0.8),
    ];

    expect(variedNames(points)).toEqual(["a", "b"]);
  });

  it("ranks a parameter by the best valid score", () => {
    const points = [
      point(4, { a: 1 }, 0.9, false),
      point(2, { a: 1 }, 0.4),
      point(3, { a: 1 }, 0.4),
      point(1, { a: 2 }, 0.1, false),
    ];

    expect(ranking(points, "a")).toEqual([
      { value: "1", label: "1", score: 0.4, valid: true, candidate: 2 },
      { value: "2", label: "2", score: 0.1, valid: false, candidate: 1 },
    ]);
  });

  it("builds a heatmap and leaves untested cells empty", () => {
    const points = [
      point(5, { x: 1, y: 10 }, 0.2),
      point(1, { x: 1, y: 10 }, 0.2),
      point(2, { x: 2, y: 20 }, 0.9, false),
    ];

    const chart = heatmap(points, "x", "y");

    expect(chart.xValues).toEqual(["1", "2"]);
    expect(chart.yValues).toEqual(["10", "20"]);
    expect(chart.cells[0]?.[0]).toMatchObject({ score: 0.2, valid: true, candidate: 1, count: 2 });
    expect(chart.cells[0]?.[1]).toMatchObject({ score: null, candidate: null, count: 0 });
    expect(chart.cells[1]?.[1]).toMatchObject({ valid: false, candidate: 2 });
  });

  it("pages the candidate table", () => {
    expect(pageCount(0)).toBe(1);
    expect(pageCount(25)).toBe(1);
    expect(pageCount(26)).toBe(2);
  });
});
