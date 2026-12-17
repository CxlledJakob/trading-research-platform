import type { ComponentType } from "react";

import { AlertsPage } from "../features/alerts/AlertsPage";
import { BacktestPage } from "../features/backtest/BacktestPage";
import { BuilderPage } from "../features/builder/BuilderPage";
import { ExperimentsPage } from "../features/builder/ExperimentsPage";
import { OptimizationPage } from "../features/builder/OptimizationPage";
import { ChartPage } from "../features/chart/ChartPage";
import { DashboardPage } from "../features/dashboard/DashboardPage";
import { PaperPage } from "../features/paper/PaperPage";
import { PortfolioPage } from "../features/portfolio/PortfolioPage";
import { DataHealthPage } from "../features/settings/DataHealthPage";
import { DataUpdatePage } from "../features/settings/DataUpdatePage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { BahnPage } from "../features/finvault/BahnPage";
import { RadarPage } from "../features/finvault/RadarPage";
import { WaagePage } from "../features/finvault/WaagePage";
import { WellePage } from "../features/finvault/WellePage";
import { HeatmapPage } from "../features/watchlist/HeatmapPage";
import { WatchlistPage } from "../features/watchlist/WatchlistPage";

export type PageRoute = {
  path: string;
  label: string;
  Page: ComponentType;
};

export const pages: readonly PageRoute[] = [
  { path: "/", label: "Dashboard", Page: DashboardPage },
  { path: "/watchlist", label: "Watchlist", Page: WatchlistPage },
  { path: "/watchlist/heatmap", label: "Heatmap", Page: HeatmapPage },
  { path: "/chart", label: "Chart", Page: ChartPage },
  { path: "/waage", label: "Waage", Page: WaagePage },
  { path: "/radar", label: "Radar", Page: RadarPage },
  { path: "/welle", label: "Welle", Page: WellePage },
  { path: "/bahn", label: "Bahn", Page: BahnPage },
  { path: "/builder", label: "Strategie bearbeiten", Page: BuilderPage },
  { path: "/backtesting", label: "Backtest", Page: BacktestPage },
  { path: "/optimization", label: "Optimierung", Page: OptimizationPage },
  { path: "/experiments", label: "Experimente", Page: ExperimentsPage },
  { path: "/portfolio", label: "Portfolio", Page: PortfolioPage },
  { path: "/paper", label: "Paper Trading", Page: PaperPage },
  { path: "/alerts", label: "Alerts", Page: AlertsPage },
  { path: "/settings", label: "Einstellungen", Page: SettingsPage },
  { path: "/settings/data-update", label: "Datenupdate", Page: DataUpdatePage },
  { path: "/settings/data-health", label: "Datenqualität", Page: DataHealthPage },
];
