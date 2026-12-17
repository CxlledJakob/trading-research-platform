import { expect, it } from "vitest";

import { allowedIn, sectionOf, sectionsFor } from "./navigation";
import { parseRecent, withRecent } from "./recent";
import { parseWorkspace } from "./workspace";

it("groups the research pages into seven sections", () => {
  expect(sectionsFor("research").map((section) => section.label)).toEqual([
    "Dashboard",
    "Watchlist",
    "Chart",
    "Strategie-Builder",
    "Portfolio",
    "Alerts",
    "Einstellungen",
  ]);
  expect(sectionOf("/optimization")?.label).toBe("Strategie-Builder");
  expect(sectionOf("/paper")?.label).toBe("Portfolio");
  expect(sectionOf("/settings/data-health")?.label).toBe("Einstellungen");
  expect(sectionOf("/watchlist/heatmap")?.label).toBe("Watchlist");
  expect(sectionOf("/nowhere")).toBeUndefined();
});

it("shows FinVault only the dashboard, the watchlist and the chart", () => {
  expect(sectionsFor("finvault").map((section) => section.path)).toEqual([
    "/",
    "/watchlist",
    "/chart",
    "/waage",
    "/radar",
    "/welle",
    "/bahn",
  ]);
  expect(allowedIn("finvault", "/chart")).toBe(true);
  expect(allowedIn("finvault", "/waage")).toBe(true);
  expect(allowedIn("research", "/radar")).toBe(false);
  expect(allowedIn("finvault", "/watchlist/heatmap")).toBe(true);
  expect(allowedIn("finvault", "/backtesting")).toBe(false);
  expect(allowedIn("research", "/backtesting")).toBe(true);
  expect(allowedIn("research", "/nowhere")).toBe(false);
});

it("reads an unknown workspace as research", () => {
  expect(parseWorkspace("finvault")).toBe("finvault");
  expect(parseWorkspace(null)).toBe("research");
  expect(parseWorkspace("other")).toBe("research");
});

it("keeps the five latest charts without duplicates", () => {
  let list = parseRecent(null);
  for (const id of ["a", "b", "c", "d", "e", "f", "c"]) {
    list = withRecent(list, { assetId: id, label: id.toUpperCase() });
  }
  expect(list.map((item) => item.assetId)).toEqual(["c", "f", "e", "d", "b"]);
  expect(parseRecent(JSON.stringify(list)).length).toBe(5);
  expect(parseRecent("not json")).toEqual([]);
  expect(parseRecent('[{"assetId": 1}]')).toEqual([]);
});
