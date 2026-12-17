import { expect, it } from "vitest";

import { AMD_SCRIPT, AMZN_SCRIPT, parseChartScript, scriptLines, sketchFromScript } from "./overlay";

it("reads the AMD and Amazon examples as chart scripts", () => {
  expect(AMD_SCRIPT.ticker).toBe("AMD");
  expect(AMD_SCRIPT.points.map((point) => point.label)).toContain("(5)");
  expect(AMZN_SCRIPT.ticker).toBe("AMZN");
  expect(AMZN_SCRIPT.drawings.some((drawing) => drawing.type === "zone" && drawing.role === "buy")).toBe(
    true,
  );
  expect(scriptLines(AMD_SCRIPT).some((line) => line.title === "BUY ZONE" || line.price === 285.8)).toBe(
    true,
  );
});

it("rejects a script that leaves the standard", () => {
  expect(() => parseChartScript({ schema: "other" })).toThrow(/Standard/);
  expect(() =>
    parseChartScript({
      ...AMD_SCRIPT,
      drawings: [{ type: "zone", role: "buy", high: 10, low: 12 }],
    }),
  ).toThrow(/Oberkante/);
});

it("builds a sketch from the wave dates when no candles are stored", () => {
  const sketch = sketchFromScript(AMZN_SCRIPT);
  expect(sketch.candles.length).toBeGreaterThan(1);
  expect(sketch.candles[0]?.time).toBe("2022-08-16");
});
