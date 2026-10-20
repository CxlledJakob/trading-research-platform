import { describe, expect, it } from "vitest";

import {
  DRAFT_KEY,
  exportDraft,
  loadDraft,
  moveAt,
  newParameter,
  newValue,
  parseDraft,
  problemsAt,
  problemsWithin,
  saveDraft,
  starterDraft,
  switchCondition,
  testRunBody,
  type TestRunForm,
} from "./builderModel";

function memory(): Storage {
  const items = new Map<string, string>();
  return {
    getItem: (key: string) => items.get(key) ?? null,
    setItem: (key: string, value: string) => void items.set(key, value),
  } as Storage;
}

describe("builder model", () => {
  it("starts with a program that buys with a stop and closes on the opposite cross", () => {
    const draft = starterDraft();
    const [entry, exit] = draft.program.body;
    expect(entry.type === "if" && entry.then.map((node) => node.type)).toEqual(["set_stop", "buy"]);
    expect(exit.type === "if" && exit.then.map((node) => node.type)).toEqual(["close"]);
    expect(draft.parameters.map((parameter) => parameter.name)).toEqual(["periode"]);
  });

  it("keeps the draft in storage and falls back to the template", () => {
    const storage = memory();
    expect(loadDraft(storage)).toEqual(starterDraft());
    const draft = { ...starterDraft(), parameters: [] };
    saveDraft(storage, draft);
    expect(loadDraft(storage)).toEqual(draft);
    storage.setItem(DRAFT_KEY, "{kaputt");
    expect(loadDraft(storage)).toEqual(starterDraft());
  });

  it("exports and imports the same draft", () => {
    const draft = starterDraft();
    expect(parseDraft(exportDraft(draft))).toEqual(draft);
    expect(() => parseDraft("[]")).toThrow("kein Builder-Entwurf");
    expect(() => parseDraft('{"program":{"ir_version":2,"body":[]},"parameters":[]}')).toThrow(
      "IR-Version",
    );
  });

  it("finds problems at a node and below it", () => {
    const problems = [{ path: "body[0].then[1].price.right", message: "division by zero" }];
    expect(problemsWithin(problems, "body[0]")).toBe(true);
    expect(problemsWithin(problems, "body[0].then[1]")).toBe(true);
    expect(problemsWithin(problems, "body[1]")).toBe(false);
    expect(problemsWithin(problems, "body[0].then[10]")).toBe(false);
    expect(problemsAt(problems, "body[0].then[1].price.right")).toHaveLength(1);
    expect(problemsAt(problems, "body[0].then[1]")).toHaveLength(0);
  });

  it("builds values from the chosen source", () => {
    const parameters = starterDraft().parameters;
    expect(newValue("param", parameters, null)).toEqual({ type: "param", name: "periode" });
    expect(newValue("indicator", parameters, null)).toEqual({
      type: "indicator",
      kind: "sma",
      args: [20],
      offset: 0,
    });
  });

  it("keeps sub conditions when switching between and and or", () => {
    const and = {
      type: "and" as const,
      items: [{ type: "in_position" as const }, { type: "flag" as const, value: true }],
    };
    expect(switchCondition(and, "or", [])).toEqual({ type: "or", items: and.items });
    expect(switchCondition(and, "in_position", [])).toEqual({ type: "in_position" });
  });

  it("moves items and names new parameters uniquely", () => {
    expect(moveAt(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
    expect(moveAt(["a", "b"], 0, -1)).toEqual(["a", "b"]);
    const first = newParameter([]);
    expect(newParameter([first]).name).not.toBe(first.name);
  });

  it("sends a builder run without a sizing stop", () => {
    const form: TestRunForm = {
      assetId: "asset-sie",
      sizingMethod: "risk_percent",
      sizingValue: "1",
      compounding: false,
      costPreset: "ing",
      start: "2024-01-01",
      end: "",
    };
    const body = testRunBody(starterDraft(), form) as Record<string, unknown>;
    expect(body.strategy).toBe("builder");
    expect(body.sizing).toEqual({
      method: "risk_percent",
      compounding: false,
      units: null,
      amount: null,
      percent: "1",
      stop: null,
    });
    expect(body.start).toBe("2024-01-01T00:00:00Z");
    expect(body.end).toBeNull();
    expect(body.builder_parameters).toEqual([
      {
        name: "periode",
        kind: "integer",
        default: "20",
        minimum: "5",
        maximum: "100",
        step: "5",
        optimizer_enabled: true,
      },
    ]);
  });
});
