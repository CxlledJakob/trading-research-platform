import { useSyncExternalStore } from "react";

export type ThemeChoice = "system" | "light" | "dark";
export type Theme = "light" | "dark";

type ThemeState = {
  choice: ThemeChoice;
  theme: Theme;
};

const STORAGE_KEY = "trp.theme";
const DARK_QUERY = "(prefers-color-scheme: dark)";

const listeners = new Set<() => void>();
let state: ThemeState = { choice: "system", theme: "light" };

export function parseChoice(value: string | null): ThemeChoice {
  return value === "light" || value === "dark" ? value : "system";
}

export function resolveTheme(choice: ThemeChoice, prefersDark: boolean): Theme {
  if (choice === "system") {
    return prefersDark ? "dark" : "light";
  }
  return choice;
}

export function startTheme(): void {
  apply(parseChoice(readStored()));
  window.matchMedia(DARK_QUERY).addEventListener("change", () => apply(state.choice));
}

export function setThemeChoice(choice: ThemeChoice): void {
  try {
    if (choice === "system") {
      localStorage.removeItem(STORAGE_KEY);
    } else {
      localStorage.setItem(STORAGE_KEY, choice);
    }
  } catch {
    // The choice still applies for this visit when storage is blocked.
  }
  apply(choice);
}

export function useTheme(): ThemeState {
  return useSyncExternalStore(subscribe, () => state);
}

function apply(choice: ThemeChoice): void {
  const theme = resolveTheme(choice, window.matchMedia(DARK_QUERY).matches);
  document.documentElement.dataset.theme = theme;
  state = { choice, theme };
  for (const listener of listeners) {
    listener();
  }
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
