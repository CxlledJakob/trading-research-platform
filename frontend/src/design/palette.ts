export const CHART_UP = "#16b37d";
export const CHART_DOWN = "#ef4f5f";

export const SERIES = {
  blue: "#2ba3e0",
  pink: "#d83995",
  violet: "#8b6ce0",
} as const;

export type ChartChrome = {
  text: string;
  grid: string;
};

export function chartChrome(): ChartChrome {
  const style = getComputedStyle(document.documentElement);
  return {
    text: style.getPropertyValue("--muted").trim(),
    grid: style.getPropertyValue("--line").trim(),
  };
}
