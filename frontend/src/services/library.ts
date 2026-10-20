import type { StrategyInfo } from "./backtests";
import { parameterBodies, type BuilderParameter, type ParameterKind, type ProgramNode } from "./builder";
import { apiGet, apiPost } from "./client";

export type SavedParameter = {
  name: string;
  kind: ParameterKind;
  default: string;
  minimum: string | null;
  maximum: string | null;
  step: string | null;
  optimizer_enabled: boolean;
};

export type SavedVersion = {
  version: number;
  program: ProgramNode;
  parameters: SavedParameter[];
  notes: string;
  created_at: string;
};

export type LibraryStrategy = {
  strategy_id: string;
  name: string;
  kind: string;
  archived: boolean;
  created_at: string;
  latest_version: number;
  versions: SavedVersion[];
};

export type LibraryOverview = {
  python: StrategyInfo[];
  strategies: LibraryStrategy[];
};

export function listLibrary(archived: boolean): Promise<LibraryOverview> {
  return apiGet(`/library?archived=${archived ? "true" : "false"}`);
}

export function getStrategy(strategyId: string): Promise<LibraryStrategy> {
  return apiGet(`/library/${encodeURIComponent(strategyId)}`);
}

export function createStrategy(
  name: string,
  program: ProgramNode,
  parameters: readonly BuilderParameter[],
  notes: string,
): Promise<LibraryStrategy> {
  return apiPost("/library", { name, program, parameters: parameterBodies(parameters), notes });
}

export function addVersion(
  strategyId: string,
  program: ProgramNode,
  parameters: readonly BuilderParameter[],
  notes: string,
): Promise<LibraryStrategy> {
  return apiPost(`/library/${encodeURIComponent(strategyId)}/versions`, {
    program,
    parameters: parameterBodies(parameters),
    notes,
  });
}

export function cloneStrategy(
  strategyId: string,
  version: number,
  name: string,
): Promise<LibraryStrategy> {
  return apiPost(`/library/${encodeURIComponent(strategyId)}/clone`, { version, name });
}

export function addExamples(): Promise<{ created: string[] }> {
  return apiPost("/library/examples", {});
}

export function setArchived(strategyId: string, archived: boolean): Promise<LibraryStrategy> {
  const action = archived ? "archive" : "restore";
  return apiPost(`/library/${encodeURIComponent(strategyId)}/${action}`, {});
}
