import { expect, it } from "vitest";

import { sections } from "./navigation";
import { pages } from "./routes";

it("keeps every route in the navigation order", () => {
  expect(pages.map((page) => page.path)).toEqual([
    "/",
    "/watchlist",
    "/watchlist/heatmap",
    "/chart",
    "/waage",
    "/radar",
    "/welle",
    "/bahn",
    "/builder",
    "/backtesting",
    "/optimization",
    "/experiments",
    "/portfolio",
    "/paper",
    "/alerts",
    "/settings",
    "/settings/data-update",
    "/settings/data-health",
  ]);
});

it("reaches every route from the navigation and nothing else", () => {
  const linked = sections.flatMap((section) =>
    section.pages.length > 0 ? section.pages.map((page) => page.path) : [section.path],
  );
  expect(linked).toEqual(pages.map((page) => page.path));
});
