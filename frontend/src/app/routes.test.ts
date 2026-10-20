import { expect, it } from "vitest";

import { pages } from "./routes";

it("lists the V1 pages and the strategy builder in the navigation order", () => {
  expect(pages.map((page) => [page.path, page.label])).toEqual([
    ["/", "Dashboard"],
    ["/watchlist", "Watchlist"],
    ["/chart", "Chart"],
    ["/backtesting", "Backtesting"],
    ["/builder", "Strategie-Builder"],
    ["/portfolio", "Portfolio"],
    ["/paper", "Paper Trading"],
    ["/alerts", "Alerts"],
    ["/settings", "Einstellungen"],
  ]);
});
