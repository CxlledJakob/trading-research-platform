import type { ReactNode } from "react";

type PanelProps = {
  title?: string;
  actions?: ReactNode;
  solid?: boolean;
  className?: string;
  children: ReactNode;
};

export function Panel({ title, actions, solid = false, className = "", children }: PanelProps) {
  const classes = ["ui-card", "ui-panel", solid ? "ui-panel-solid" : "", className]
    .filter(Boolean)
    .join(" ");
  return (
    <section className={classes}>
      {title || actions ? (
        <header className="ui-panel-head">
          {title ? <h2>{title}</h2> : <span />}
          {actions ? <div className="ui-panel-actions">{actions}</div> : null}
        </header>
      ) : null}
      {children}
    </section>
  );
}

type KpiProps = {
  label: string;
  value: ReactNode;
  sub?: ReactNode;
  feature?: boolean;
};

export function Kpi({ label, value, sub, feature = false }: KpiProps) {
  return (
    <div className={feature ? "ui-card ui-card-feature ui-kpi" : "ui-card ui-kpi"}>
      <span className="ui-kpi-label">{label}</span>
      <span className="ui-kpi-value">{value}</span>
      {sub ? <span className="ui-kpi-sub">{sub}</span> : null}
    </div>
  );
}
