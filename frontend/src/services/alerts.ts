import { apiGet, apiPost } from "./client";

export type AlertCondition = {
  left: string;
  operator: string;
  right_value: string | null;
  right_field: string | null;
};

export type AlertRule = {
  rule_id: string;
  name: string;
  asset_id: string;
  combiner: "and" | "or";
  enabled: boolean;
  conditions: AlertCondition[];
};

export type AlertEvent = {
  event_id: string;
  rule_id: string;
  asset_id: string;
  bar_time: string;
};

export type AlertSnapshot = {
  rules: AlertRule[];
  events: AlertEvent[];
};

export type AlertConditionInput = {
  left: string;
  operator: string;
  right_value: string | null;
  right_field: string | null;
};

export type AlertRuleInput = {
  name: string;
  asset_id: string;
  combiner: "and" | "or";
  conditions: AlertConditionInput[];
};

export function getAlerts(): Promise<AlertSnapshot> {
  return apiGet("/alerts");
}

export function createAlert(body: AlertRuleInput): Promise<AlertRule> {
  return apiPost("/alerts/rules", body);
}

export function toggleAlert(ruleId: string): Promise<AlertRule> {
  return apiPost(`/alerts/rules/${encodeURIComponent(ruleId)}/toggle`, {});
}

export function evaluateAlerts(): Promise<AlertEvent[]> {
  return apiPost("/alerts/evaluate", {});
}
