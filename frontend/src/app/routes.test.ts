import { expect, it } from "vitest";

import { pages } from "./routes";

it("lists the eight V1 pages in the navigation order", () => {
  expect(pages.map((page) => [page.path, page.label])).toEqual([
    ["/", "Dashboard"],
    ["/watchlist", "Watchlist"],
    ["/chart", "Chart"],
    ["/backtesting", "Backtesting"],
    ["/portfolio", "Portfolio"],
    ["/paper", "Paper Trading"],
    ["/alerts", "Alerts"],
    ["/settings", "Einstellungen"],
  ]);
});
