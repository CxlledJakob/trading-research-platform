import { expect, it } from "vitest";

import {
  formatAmount,
  formatChange,
  formatMoney,
  formatMove,
  formatRounded,
  formatSide,
  formatTrend,
  rsiPosition,
  sideDirection,
  trendDirection,
} from "./watchlistView";

it("formats amounts with a German decimal comma", () => {
  expect(formatAmount("110")).toBe("110");
  expect(formatAmount("1234.5")).toBe("1.234,5");
  expect(formatAmount(null)).toBe("—");
});

it("keeps the currency on a money figure", () => {
  expect(formatMoney("112.725", "EUR")).toBe("112,73\u00a0€");
  expect(formatMoney("10", "USD")).toBe("10,00\u00a0$");
  expect(formatMoney(null, "EUR")).toBe("—");
});

it("formats the close-to-close ratio as a signed percent", () => {
  expect(formatChange("0.1")).toBe("+10,00 %");
  expect(formatChange("-0.025")).toBe("-2,50 %");
  expect(formatChange("0")).toBe("0,00 %");
  expect(formatChange(null)).toBe("—");
});

it("rounds indicator figures for the table", () => {
  expect(formatRounded("56.55187177863084814343771915", 2)).toBe("56,55");
  expect(formatRounded("110.2995", 4)).toBe("110,2995");
  expect(formatRounded("1.225", 2)).toBe("1,23");
});

it("drops the sign from a move because the arrow carries it", () => {
  expect(formatMove("-0.0081")).toBe("0,81 %");
  expect(formatMove("0.1")).toBe("10,00 %");
  expect(formatMove(null)).toBe("—");
});

it("maps side, trend, and RSI onto the quote marks", () => {
  expect(sideDirection("1")).toBe("up");
  expect(sideDirection("-1")).toBe("down");
  expect(sideDirection(null)).toBeNull();
  expect(trendDirection("sideways")).toBe("flat");
  expect(trendDirection("down")).toBe("down");
  expect(rsiPosition("56.55")).toBeCloseTo(56.55);
  expect(rsiPosition("140")).toBe(100);
  expect(rsiPosition(null)).toBeNull();
});

it("names the SMA 200 side and the trend in German", () => {
  expect(formatSide("1")).toBe("darüber");
  expect(formatSide("-1")).toBe("darunter");
  expect(formatSide("0")).toBe("gleich");
  expect(formatSide(null)).toBe("—");
  expect(formatTrend("up")).toBe("Aufwärts");
  expect(formatTrend("down")).toBe("Abwärts");
  expect(formatTrend("sideways")).toBe("Seitwärts");
});
