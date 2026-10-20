import type { ComponentType } from "react";

import { AlertsPage } from "../features/alerts/AlertsPage";
import { BacktestPage } from "../features/backtest/BacktestPage";
import { BuilderPage } from "../features/builder/BuilderPage";
import { ChartPage } from "../features/chart/ChartPage";
import { DashboardPage } from "../features/dashboard/DashboardPage";
import { PaperPage } from "../features/paper/PaperPage";
import { PortfolioPage } from "../features/portfolio/PortfolioPage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { WatchlistPage } from "../features/watchlist/WatchlistPage";

export type PageRoute = {
  path: string;
  label: string;
  Page: ComponentType;
};

export const pages: readonly PageRoute[] = [
  { path: "/", label: "Dashboard", Page: DashboardPage },
  { path: "/watchlist", label: "Watchlist", Page: WatchlistPage },
  { path: "/chart", label: "Chart", Page: ChartPage },
  { path: "/backtesting", label: "Backtesting", Page: BacktestPage },
  { path: "/builder", label: "Strategie-Builder", Page: BuilderPage },
  { path: "/portfolio", label: "Portfolio", Page: PortfolioPage },
  { path: "/paper", label: "Paper Trading", Page: PaperPage },
  { path: "/alerts", label: "Alerts", Page: AlertsPage },
  { path: "/settings", label: "Einstellungen", Page: SettingsPage },
];
