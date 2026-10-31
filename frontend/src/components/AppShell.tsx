import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";

import { pages } from "../app/routes";
import { Backdrop } from "../design/Backdrop";
import { ThemeToggle } from "../design/ThemeToggle";
import { ApiStatus } from "./ApiStatus";

type AppShellProps = {
  children: ReactNode;
};

export function AppShell({ children }: AppShellProps) {
  return (
    <div className="shell">
      <Backdrop />
      <aside className="sidebar">
        <p className="brand">Trading Research</p>
        <nav aria-label="Hauptnavigation">
          {pages.map((page) => (
            <NavLink
              key={page.path}
              to={page.path}
              end={page.path === "/"}
              className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
            >
              {page.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <ApiStatus />
          <ThemeToggle />
        </header>
        <main>{children}</main>
      </div>
    </div>
  );
}
