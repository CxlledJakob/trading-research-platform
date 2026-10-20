import { apiGet, apiPost } from "./client";

export type PriceField = "open" | "high" | "low" | "close";
export type IndicatorKind = "sma" | "ema" | "rsi" | "macd" | "macd_signal" | "macd_histogram";
export type ArithOp = "+" | "-" | "*" | "/";
export type CompareOp = ">" | ">=" | "<" | "<=" | "==" | "!=";
export type CrossDirection = "above" | "below";

export type ParamRef = { type: "param"; name: string };

export type ValueNode =
  | { type: "const"; value: string }
  | ParamRef
  | { type: "price"; field: PriceField; offset: number }
  | { type: "volume"; offset: number }
  | { type: "indicator"; kind: IndicatorKind; args: Array<number | ParamRef>; offset: number }
  | { type: "arith"; op: ArithOp; left: ValueNode; right: ValueNode };

export type ConditionNode =
  | { type: "compare"; op: CompareOp; left: ValueNode; right: ValueNode }
  | { type: "cross"; direction: CrossDirection; left: ValueNode; right: ValueNode }
  | { type: "and"; items: ConditionNode[] }
  | { type: "or"; items: ConditionNode[] }
  | { type: "not"; item: ConditionNode }
  | { type: "flag"; value: boolean }
  | { type: "in_position" }
  | ParamRef;

export type StatementNode =
  | { type: "if"; condition: ConditionNode; then: StatementNode[]; else: StatementNode[] }
  | { type: "buy" }
  | { type: "sell"; fraction: ValueNode | null; units: ValueNode | null }
  | { type: "close" }
  | { type: "set_stop"; price: ValueNode | null; trail: ValueNode | null }
  | { type: "set_target"; price: ValueNode };

export type ProgramNode = { ir_version: 1; body: StatementNode[] };

export type ParameterKind = "integer" | "decimal" | "boolean";

export type BuilderParameter = {
  name: string;
  kind: ParameterKind;
  default: string;
  minimum: string;
  maximum: string;
  step: string;
  optimizer_enabled: boolean;
};

export type Problem = { path: string; message: string };

export type CheckResult = {
  valid: boolean;
  text: string | null;
  problems: Problem[];
};

export type Catalog = {
  price_fields: PriceField[];
  indicators: Array<{ kind: IndicatorKind; args: Array<{ name: string; default: number }> }>;
  compare_ops: CompareOp[];
  arith_ops: ArithOp[];
  cross_directions: CrossDirection[];
  parameter_kinds: ParameterKind[];
};

export function getCatalog(): Promise<Catalog> {
  return apiGet("/builder/catalog");
}

export function checkProgram(
  program: ProgramNode,
  parameters: readonly BuilderParameter[],
): Promise<CheckResult> {
  return apiPost("/builder/check", { program, parameters: parameterBodies(parameters) });
}

export function parameterBodies(parameters: readonly BuilderParameter[]): unknown[] {
  return parameters.map((parameter) => {
    const numeric = parameter.kind !== "boolean";
    return {
      name: parameter.name,
      kind: parameter.kind,
      default: parameter.default,
      minimum: numeric ? blank(parameter.minimum) : null,
      maximum: numeric ? blank(parameter.maximum) : null,
      step: numeric ? blank(parameter.step) : null,
      optimizer_enabled: parameter.optimizer_enabled,
    };
  });
}

function blank(value: string): string | null {
  const text = value.trim();
  return text ? text : null;
}
