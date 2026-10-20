import {
  parameterBodies,
  type BuilderParameter,
  type Catalog,
  type ConditionNode,
  type IndicatorKind,
  type ParamRef,
  type Problem,
  type ProgramNode,
  type StatementNode,
  type ValueNode,
} from "../../services/builder";
import type { SavedVersion } from "../../services/library";

export const DRAFT_KEY = "trp.builder.draft.v1";
export const ORIGIN_KEY = "trp.builder.origin.v1";

export type Draft = {
  program: ProgramNode;
  parameters: BuilderParameter[];
};

/** The saved version a draft was opened from, and whether it changed since. */
export type Origin = {
  strategyId: string;
  name: string;
  version: number;
  dirty: boolean;
};

export type TestRunForm = {
  assetId: string;
  sizingMethod: "fixed_units" | "fixed_amount" | "account_percent" | "risk_percent";
  sizingValue: string;
  compounding: boolean;
  costPreset: "zero" | "trade_republic" | "ing";
  start: string;
  end: string;
};

export type ValueSource = ValueNode["type"];
export type ConditionKind = ConditionNode["type"];
export type StatementKind = StatementNode["type"];

const CLOSE: ValueNode = { type: "price", field: "close", offset: 0 };

export function starterDraft(): Draft {
  const average: ValueNode = {
    type: "indicator",
    kind: "sma",
    args: [{ type: "param", name: "periode" }],
    offset: 0,
  };
  return {
    program: {
      ir_version: 1,
      body: [
        {
          type: "if",
          condition: { type: "cross", direction: "above", left: CLOSE, right: average },
          then: [newStatement("set_stop"), newStatement("buy")],
          else: [],
        },
        {
          type: "if",
          condition: { type: "cross", direction: "below", left: CLOSE, right: average },
          then: [newStatement("close")],
          else: [],
        },
      ],
    },
    parameters: [
      {
        name: "periode",
        kind: "integer",
        default: "20",
        minimum: "5",
        maximum: "100",
        step: "5",
        optimizer_enabled: true,
      },
    ],
  };
}

export function newParameter(existing: readonly BuilderParameter[]): BuilderParameter {
  let index = existing.length + 1;
  const names = new Set(existing.map((parameter) => parameter.name));
  while (names.has(`p${index}`)) {
    index += 1;
  }
  return {
    name: `p${index}`,
    kind: "integer",
    default: "10",
    minimum: "1",
    maximum: "50",
    step: "1",
    optimizer_enabled: true,
  };
}

export function numericParameters(parameters: readonly BuilderParameter[]): string[] {
  return parameters.filter((p) => p.kind !== "boolean").map((p) => p.name);
}

export function integerParameters(parameters: readonly BuilderParameter[]): string[] {
  return parameters.filter((p) => p.kind === "integer").map((p) => p.name);
}

export function booleanParameters(parameters: readonly BuilderParameter[]): string[] {
  return parameters.filter((p) => p.kind === "boolean").map((p) => p.name);
}

export function newValue(
  source: ValueSource,
  parameters: readonly BuilderParameter[],
  catalog: Catalog | null,
): ValueNode {
  switch (source) {
    case "const":
      return { type: "const", value: "0" };
    case "param":
      return { type: "param", name: numericParameters(parameters)[0] ?? "" };
    case "price":
      return CLOSE;
    case "volume":
      return { type: "volume", offset: 0 };
    case "indicator":
      return { type: "indicator", kind: "sma", args: indicatorArgs("sma", catalog), offset: 0 };
    case "arith":
      return { type: "arith", op: "*", left: CLOSE, right: { type: "const", value: "1" } };
  }
}

export function indicatorArgs(kind: IndicatorKind, catalog: Catalog | null): Array<number | ParamRef> {
  const entry = catalog?.indicators.find((item) => item.kind === kind);
  if (entry) {
    return entry.args.map((arg) => arg.default);
  }
  return kind.startsWith("macd") ? [12, 26, 9] : [kind === "rsi" ? 14 : 20];
}

export function newCondition(kind: ConditionKind, parameters: readonly BuilderParameter[]): ConditionNode {
  switch (kind) {
    case "compare":
      return { type: "compare", op: ">", left: CLOSE, right: { type: "const", value: "0" } };
    case "cross":
      return {
        type: "cross",
        direction: "above",
        left: CLOSE,
        right: { type: "indicator", kind: "sma", args: [20], offset: 0 },
      };
    case "and":
    case "or":
      return {
        type: kind,
        items: [newCondition("compare", parameters), newCondition("in_position", parameters)],
      };
    case "not":
      return { type: "not", item: { type: "in_position" } };
    case "flag":
      return { type: "flag", value: true };
    case "in_position":
      return { type: "in_position" };
    case "param":
      return { type: "param", name: booleanParameters(parameters)[0] ?? "" };
  }
}

export function switchCondition(
  node: ConditionNode,
  kind: ConditionKind,
  parameters: readonly BuilderParameter[],
): ConditionNode {
  if ((kind === "and" || kind === "or") && (node.type === "and" || node.type === "or")) {
    return { type: kind, items: node.items };
  }
  if ((kind === "compare" || kind === "cross") && (node.type === "compare" || node.type === "cross")) {
    return kind === "compare"
      ? { type: "compare", op: ">", left: node.left, right: node.right }
      : { type: "cross", direction: "above", left: node.left, right: node.right };
  }
  return newCondition(kind, parameters);
}

export function newStatement(kind: StatementKind): StatementNode {
  switch (kind) {
    case "if":
      return { type: "if", condition: { type: "in_position" }, then: [], else: [] };
    case "buy":
      return { type: "buy" };
    case "sell":
      return { type: "sell", fraction: { type: "const", value: "0.5" }, units: null };
    case "close":
      return { type: "close" };
    case "set_stop":
      return {
        type: "set_stop",
        price: { type: "arith", op: "*", left: CLOSE, right: { type: "const", value: "0.95" } },
        trail: null,
      };
    case "set_target":
      return {
        type: "set_target",
        price: { type: "arith", op: "*", left: CLOSE, right: { type: "const", value: "1.1" } },
      };
  }
}

export function replaceAt<T>(items: readonly T[], index: number, item: T): T[] {
  return items.map((current, position) => (position === index ? item : current));
}

export function removeAt<T>(items: readonly T[], index: number): T[] {
  return items.filter((_, position) => position !== index);
}

export function moveAt<T>(items: readonly T[], index: number, delta: number): T[] {
  const target = index + delta;
  if (target < 0 || target >= items.length) {
    return [...items];
  }
  const next = [...items];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}

export function problemsAt(problems: readonly Problem[], path: string): Problem[] {
  return problems.filter((problem) => problem.path === path);
}

export function problemsWithin(problems: readonly Problem[], path: string): boolean {
  return problems.some(
    (problem) =>
      problem.path === path ||
      problem.path.startsWith(`${path}.`) ||
      problem.path.startsWith(`${path}[`),
  );
}

export function exportDraft(draft: Draft): string {
  return `${JSON.stringify(draft, null, 2)}\n`;
}

export function parseDraft(text: string): Draft {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error("Die Datei ist kein JSON.");
  }
  if (!isRecord(data) || !isRecord(data.program) || !Array.isArray(data.parameters)) {
    throw new Error("Die Datei ist kein Builder-Entwurf.");
  }
  const program = data.program;
  if (program.ir_version !== 1 || !Array.isArray(program.body)) {
    throw new Error("Der Entwurf hat eine unbekannte IR-Version.");
  }
  const parameters = data.parameters.map((item) => {
    if (!isRecord(item) || typeof item.name !== "string") {
      throw new Error("Ein Parameter im Entwurf ist unvollständig.");
    }
    return {
      name: item.name,
      kind: item.kind === "decimal" || item.kind === "boolean" ? item.kind : "integer",
      default: asText(item.default),
      minimum: asText(item.minimum),
      maximum: asText(item.maximum),
      step: asText(item.step),
      optimizer_enabled: item.optimizer_enabled !== false,
    } satisfies BuilderParameter;
  });
  return { program: program as ProgramNode, parameters };
}

export function loadDraft(storage: Pick<Storage, "getItem">): Draft {
  const text = storage.getItem(DRAFT_KEY);
  if (!text) {
    return starterDraft();
  }
  try {
    return parseDraft(text);
  } catch {
    return starterDraft();
  }
}

export function saveDraft(storage: Pick<Storage, "setItem">, draft: Draft): void {
  storage.setItem(DRAFT_KEY, JSON.stringify(draft));
}

export function loadOrigin(storage: Pick<Storage, "getItem">): Origin | null {
  const text = storage.getItem(ORIGIN_KEY);
  if (!text) {
    return null;
  }
  try {
    const data: unknown = JSON.parse(text);
    if (
      isRecord(data) &&
      typeof data.strategyId === "string" &&
      typeof data.name === "string" &&
      typeof data.version === "number"
    ) {
      return {
        strategyId: data.strategyId,
        name: data.name,
        version: data.version,
        dirty: data.dirty === true,
      };
    }
  } catch {
    return null;
  }
  return null;
}

export function saveOrigin(storage: Pick<Storage, "setItem" | "removeItem">, origin: Origin | null): void {
  if (origin === null) {
    storage.removeItem(ORIGIN_KEY);
  } else {
    storage.setItem(ORIGIN_KEY, JSON.stringify(origin));
  }
}

export function draftFromVersion(version: SavedVersion): Draft {
  return {
    program: version.program,
    parameters: version.parameters.map((parameter) => ({
      name: parameter.name,
      kind: parameter.kind,
      default: parameter.default,
      minimum: parameter.minimum ?? "",
      maximum: parameter.maximum ?? "",
      step: parameter.step ?? "",
      optimizer_enabled: parameter.optimizer_enabled,
    })),
  };
}

export function originLabel(origin: Origin | null): string {
  if (origin === null) {
    return "Entwurf · nicht gespeichert";
  }
  const label = `${origin.name} v${origin.version}`;
  return origin.dirty ? `${label} · geändert` : label;
}

export function testRunBody(draft: Draft, form: TestRunForm, origin: Origin | null = null): unknown {
  const value = form.sizingValue.trim() || null;
  const source =
    origin !== null && !origin.dirty
      ? { library_strategy_id: origin.strategyId, library_version: origin.version }
      : { program: draft.program, builder_parameters: parameterBodies(draft.parameters) };
  return {
    asset_id: form.assetId,
    strategy: "builder",
    sizing: {
      method: form.sizingMethod,
      compounding: form.compounding,
      units: form.sizingMethod === "fixed_units" ? value : null,
      amount: form.sizingMethod === "fixed_amount" ? value : null,
      percent:
        form.sizingMethod === "account_percent" || form.sizingMethod === "risk_percent" ? value : null,
      stop: null,
    },
    costs: { preset: form.costPreset },
    start: form.start ? `${form.start}T00:00:00Z` : null,
    end: form.end ? `${form.end}T23:59:59Z` : null,
    ...source,
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asText(value: unknown): string {
  return typeof value === "string" ? value : value === undefined || value === null ? "" : String(value);
}
