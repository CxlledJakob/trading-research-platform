import type { AlertCondition, AlertRuleInput } from "../../services/alerts";

export const ALERT_FIELDS: ReadonlyArray<readonly [string, string]> = [
  ["close", "Kurs"],
  ["sma_50", "SMA 50"],
  ["sma_100", "SMA 100"],
  ["sma_200", "SMA 200"],
  ["rsi_14", "RSI"],
  ["macd_12_26", "MACD"],
  ["macd_12_26_signal_9", "MACD-Signal"],
  ["macd_12_26_histogram_9", "MACD-Histogramm"],
];

export const ALERT_OPERATORS = [">", ">=", "<", "<=", "="] as const;

const LABELS = new Map(ALERT_FIELDS);

export type ConditionDraft = {
  left: string;
  operator: (typeof ALERT_OPERATORS)[number];
  rightMode: "value" | "field";
  right: string;
};

export type AlertDraft = {
  name: string;
  assetId: string;
  combiner: "and" | "or";
  conditions: ConditionDraft[];
};

export function emptyCondition(): ConditionDraft {
  return { left: "close", operator: ">", rightMode: "value", right: "" };
}

export function alertBody(draft: AlertDraft): AlertRuleInput {
  return {
    name: draft.name.trim(),
    asset_id: draft.assetId,
    combiner: draft.combiner,
    conditions: draft.conditions.map((condition) => ({
      left: condition.left,
      operator: condition.operator,
      right_value: condition.rightMode === "value" ? condition.right.trim() : null,
      right_field: condition.rightMode === "field" ? condition.right : null,
    })),
  };
}

export function conditionText(condition: AlertCondition): string {
  const left = LABELS.get(condition.left) ?? condition.left;
  const right =
    condition.right_field !== null
      ? (LABELS.get(condition.right_field) ?? condition.right_field)
      : condition.right_value;
  return `${left} ${condition.operator} ${right ?? ""}`.trim();
}

export function ruleText(combiner: "and" | "or", conditions: AlertCondition[]): string {
  const word = combiner === "and" ? "und" : "oder";
  return conditions.map(conditionText).join(` ${word} `);
}
