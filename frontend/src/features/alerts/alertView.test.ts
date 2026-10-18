import { expect, it } from "vitest";

import { alertBody, emptyCondition, ruleText } from "./alertView";

it("sends a number or a field on the right-hand side", () => {
  const body = alertBody({
    name: " Kurs ",
    assetId: "asset-demo",
    combiner: "and",
    conditions: [
      { ...emptyCondition(), right: "100" },
      { left: "close", operator: ">", rightMode: "field", right: "sma_200" },
    ],
  });

  expect(body.name).toBe("Kurs");
  expect(body.conditions[0]).toEqual({
    left: "close",
    operator: ">",
    right_value: "100",
    right_field: null,
  });
  expect(body.conditions[1].right_field).toBe("sma_200");
  expect(body.conditions[1].right_value).toBeNull();
});

it("joins conditions in German", () => {
  expect(
    ruleText("or", [
      { left: "rsi_14", operator: ">", right_value: "70", right_field: null },
      { left: "close", operator: ">", right_value: null, right_field: "sma_200" },
    ]),
  ).toBe("RSI > 70 oder Kurs > SMA 200");
});
