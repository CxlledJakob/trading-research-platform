import type { ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";

import { sectionOf } from "../app/navigation";

type PageHeaderProps = {
  title: string;
  intro?: ReactNode;
  actions?: ReactNode;
};

export function PageHeader({ title, intro, actions }: PageHeaderProps) {
  const { pathname } = useLocation();
  const section = sectionOf(pathname);
  const pages = section?.pages ?? [];

  return (
    <header className="page-header">
      <div className="page-heading">
        <div>
          {pages.length > 0 ? <p className="page-eyebrow">{section?.label}</p> : null}
          <h1>{title}</h1>
          {intro ? <p className="page-intro">{intro}</p> : null}
        </div>
        {actions ? <div className="page-actions">{actions}</div> : null}
      </div>
      {pages.length > 0 ? (
        <nav className="page-tabs" aria-label={section?.label}>
          {pages.map((page) => (
            <NavLink
              key={page.path}
              to={page.path}
              end
              className={({ isActive }) => (isActive ? "page-tab active" : "page-tab")}
            >
              {page.label}
            </NavLink>
          ))}
        </nav>
      ) : null}
    </header>
  );
}
