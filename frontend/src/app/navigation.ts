export type Workspace = "research" | "finvault";

export type NavPage = {
  path: string;
  label: string;
  hint: string;
};

export type NavSection = {
  label: string;
  path: string;
  finvault: boolean;
  /** Visible in FinVault and hidden while the research workspace is open. */
  vaultOnly?: boolean;
  pages: readonly NavPage[];
};

export const WORKSPACES: readonly { value: Workspace; label: string }[] = [
  { value: "research", label: "Research" },
  { value: "finvault", label: "FinVault" },
];

export const sections: readonly NavSection[] = [
  { label: "Dashboard", path: "/", finvault: true, pages: [] },
  {
    label: "Watchlist",
    path: "/watchlist",
    finvault: true,
    pages: [
      { path: "/watchlist", label: "Watchlist", hint: "Alle Titel als Kacheln mit Kennzahlen" },
      { path: "/watchlist/heatmap", label: "Heatmap", hint: "Alle Titel nach Performance" },
    ],
  },
  { label: "Chart", path: "/chart", finvault: true, pages: [] },
  {
    label: "Waage",
    path: "/waage",
    finvault: true,
    vaultOnly: true,
    pages: [],
  },
  {
    label: "Radar",
    path: "/radar",
    finvault: true,
    vaultOnly: true,
    pages: [],
  },
  {
    label: "Welle",
    path: "/welle",
    finvault: true,
    vaultOnly: true,
    pages: [],
  },
  {
    label: "Bahn",
    path: "/bahn",
    finvault: true,
    vaultOnly: true,
    pages: [],
  },
  {
    label: "Strategie-Builder",
    path: "/builder",
    finvault: false,
    pages: [
      { path: "/builder", label: "Bearbeiten", hint: "Strategie aus Blöcken bauen und speichern" },
      { path: "/backtesting", label: "Backtest", hint: "Läufe starten und Kennzahlen lesen" },
      { path: "/optimization", label: "Optimierung", hint: "Parameter-Raster und Robustheit" },
      { path: "/experiments", label: "Experimente", hint: "Gesicherte Optimierungen mit Notizen" },
    ],
  },
  {
    label: "Portfolio",
    path: "/portfolio",
    finvault: false,
    pages: [
      { path: "/portfolio", label: "Portfolio", hint: "Manuelles Depot mit Cash und Positionen" },
      { path: "/paper", label: "Paper Trading", hint: "Simuliertes Depot zum Üben" },
    ],
  },
  { label: "Alerts", path: "/alerts", finvault: false, pages: [] },
  {
    label: "Einstellungen",
    path: "/settings",
    finvault: false,
    pages: [
      { path: "/settings", label: "Allgemein", hint: "Provider, Darstellung und Kosten" },
      { path: "/settings/data-update", label: "Datenupdate", hint: "Kurse laden und Fehler sehen" },
      {
        path: "/settings/data-health",
        label: "Datenqualität",
        hint: "Prüfung jeder gespeicherten Serie",
      },
    ],
  },
];

export function sectionsFor(workspace: Workspace): NavSection[] {
  return sections.filter((section) =>
    workspace === "finvault" ? section.finvault : !section.vaultOnly,
  );
}

export function sectionOf(pathname: string): NavSection | undefined {
  return sections.find(
    (section) =>
      section.path === pathname || section.pages.some((page) => page.path === pathname),
  );
}

export function allowedIn(workspace: Workspace, pathname: string): boolean {
  return sectionsFor(workspace).some((section) => section === sectionOf(pathname));
}
