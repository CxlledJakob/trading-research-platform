import { useSyncExternalStore } from "react";

import type { Workspace } from "./navigation";

const STORAGE_KEY = "trp.workspace";

const listeners = new Set<() => void>();
let current: Workspace = parseWorkspace(readStored());

export function parseWorkspace(value: string | null): Workspace {
  return value === "finvault" ? "finvault" : "research";
}

export function setWorkspace(next: Workspace): void {
  try {
    localStorage.setItem(STORAGE_KEY, next);
  } catch {
    // The choice still applies for this visit when storage is blocked.
  }
  current = next;
  for (const listener of listeners) {
    listener();
  }
}

export function useWorkspace(): Workspace {
  return useSyncExternalStore(subscribe, () => current);
}

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
