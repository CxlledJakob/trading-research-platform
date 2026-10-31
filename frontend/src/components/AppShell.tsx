import { useEffect, type KeyboardEvent, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import {
  WORKSPACES,
  allowedIn,
  sectionOf,
  sectionsFor,
  type NavSection,
  type Workspace,
} from "../app/navigation";
import { useRecentCharts } from "../app/recent";
import { pages } from "../app/routes";
import { setWorkspace, useWorkspace } from "../app/workspace";
import { Backdrop } from "../design/Backdrop";
import { setThemeChoice, useTheme } from "../design/theme";
import { HeaderStatus } from "./HeaderStatus";

const BRAND: Record<Workspace, string> = {
  research: "Trading Research",
  finvault: "FinVault",
};

type AppShellProps = {
  children: ReactNode;
};

export function AppShell({ children }: AppShellProps) {
  const workspace = useWorkspace();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const allowed = allowedIn(workspace, pathname);
  const title = pages.find((page) => page.path === pathname)?.label;

  useEffect(() => {
    if (!allowed) {
      navigate("/", { replace: true });
    }
  }, [allowed, navigate]);

  useEffect(() => {
    document.title = title ? `${title} · ${BRAND[workspace]}` : BRAND[workspace];
  }, [title, workspace]);

  return (
    <div className="shell" data-workspace={workspace}>
      <Backdrop />
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="brand">
            <BrandMark />
            <span className="brand-name">{BRAND[workspace]}</span>
          </Link>
          <WorkspaceSwitch workspace={workspace} />
          <nav className="main-nav" aria-label="Hauptnavigation">
            {sectionsFor(workspace).map((section) => (
              <NavItem key={section.path} section={section} pathname={pathname} />
            ))}
          </nav>
          <div className="topbar-tools">
            <HeaderStatus linked={workspace === "research"} />
            <ThemeButton />
          </div>
        </div>
      </header>
      <main className="workspace">{allowed ? children : null}</main>
    </div>
  );
}

function NavItem({ section, pathname }: { section: NavSection; pathname: string }) {
  const recent = useRecentCharts();
  const active = sectionOf(pathname) === section;
  const quick = section.path === "/chart" ? recent : [];
  const hasMenu = section.pages.length > 0 || quick.length > 0;

  return (
    <div className={hasMenu ? "nav-item has-menu" : "nav-item"} onKeyDown={closeOnEscape}>
      <Link
        to={section.path}
        className={active ? "nav-pill active" : "nav-pill"}
        aria-current={active ? "page" : undefined}
        aria-haspopup={hasMenu ? "true" : undefined}
      >
        {section.label}
        {hasMenu ? <Chevron /> : null}
      </Link>
      {hasMenu ? (
        <div className="nav-menu">
          {section.pages.map((page) => (
            <Link
              key={page.path}
              to={page.path}
              className={page.path === pathname ? "nav-entry active" : "nav-entry"}
              onClick={releaseFocus}
            >
              <span className="nav-entry-label">{page.label}</span>
              <span className="nav-entry-hint">{page.hint}</span>
            </Link>
          ))}
          {quick.length > 0 ? (
            <>
              <p className="nav-menu-title">Zuletzt geöffnet</p>
              {quick.map((item) => (
                <Link
                  key={item.assetId}
                  to={`/chart?asset=${encodeURIComponent(item.assetId)}`}
                  className="nav-entry nav-entry-quick"
                  onClick={releaseFocus}
                >
                  <span className="nav-entry-label">{item.label}</span>
                </Link>
              ))}
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function WorkspaceSwitch({ workspace }: { workspace: Workspace }) {
  return (
    <div className="workspace-switch" role="group" aria-label="Arbeitsbereich">
      {WORKSPACES.map((item) => (
        <button
          key={item.value}
          type="button"
          aria-pressed={workspace === item.value}
          onClick={() => setWorkspace(item.value)}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}

function ThemeButton() {
  const { theme } = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  const label = next === "dark" ? "Dunkel darstellen" : "Hell darstellen";
  return (
    <button
      type="button"
      className="theme-button"
      aria-label={label}
      title={label}
      onClick={() => setThemeChoice(next)}
    >
      {theme === "dark" ? <SunIcon /> : <MoonIcon />}
    </button>
  );
}

function releaseFocus() {
  if (document.activeElement instanceof HTMLElement) {
    document.activeElement.blur();
  }
}

function closeOnEscape(event: KeyboardEvent) {
  if (event.key === "Escape") {
    releaseFocus();
  }
}

function BrandMark() {
  return (
    <svg className="brand-mark" viewBox="0 0 32 32" aria-hidden="true">
      <defs>
        <linearGradient id="brand-fill" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--primary)" />
          <stop offset="1" stopColor="var(--secondary)" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="9" fill="url(#brand-fill)" />
      <path
        d="M6 21 L12 15 L16 18 L22 10 L26 13"
        fill="none"
        stroke="#fff"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function Chevron() {
  return (
    <svg className="nav-chevron" viewBox="0 0 12 12" aria-hidden="true">
      <path d="M3 4.5 L6 7.5 L9 4.5" fill="none" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}

function SunIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="12" r="4.2" fill="none" stroke="currentColor" strokeWidth="1.8" />
      <path
        d="M12 2.5v2.4M12 19.1v2.4M2.5 12h2.4M19.1 12h2.4M5.3 5.3l1.7 1.7M17 17l1.7 1.7M5.3 18.7 7 17M17 7l1.7-1.7"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
      />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
    </svg>
  );
}
