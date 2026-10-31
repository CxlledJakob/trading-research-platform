import { useEffect, useState } from "react";

import { PageHeader } from "../../components/PageHeader";
import { ApiError } from "../../services/client";
import { getDashboard, type Dashboard } from "../../services/overview";
import { formatMoney } from "../watchlist/watchlistView";
import "./dashboard.css";

export function DashboardPage() {
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getDashboard()
      .then((next) => {
        if (active) {
          setDashboard(next);
        }
      })
      .catch((cause: unknown) => {
        if (active) {
          setError(errorText(cause));
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="page">
      <PageHeader
        title="Dashboard"
        intro="Überblick über die gespeicherten Assets, die letzten Backtests und die Alerts."
      />
      {error ? <p className="overview-error">{error}</p> : null}
      {dashboard === null ? (
        <p className="overview-note">Lade die Übersicht.</p>
      ) : (
        <>
          <div className="overview-grid">
            <div>
              <span>Assets</span>
              <p>{dashboard.asset_count}</p>
            </div>
            <div>
              <span>Portfolio</span>
              <p>{formatMoney(dashboard.portfolio_cash, "EUR")}</p>
            </div>
            <div>
              <span>Paper Trading</span>
              <p>{formatMoney(dashboard.paper_cash, "EUR")}</p>
            </div>
          </div>

          <h2>Relevante Assets</h2>
          {dashboard.relevant.length === 0 ? (
            <p className="overview-note">
              Noch keine Position, kein Backtest und keine Auslösung.
            </p>
          ) : (
            <table className="overview-table">
              <thead>
                <tr>
                  <th>Symbol</th>
                  <th>Name</th>
                  <th>Währung</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.relevant.map((asset) => (
                  <tr key={asset.asset_id}>
                    <td>{asset.symbol}</td>
                    <td>{asset.name}</td>
                    <td>{asset.currency}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          <h2>Letzte Backtests</h2>
          {dashboard.runs.length === 0 ? (
            <p className="overview-note">Noch kein Backtest.</p>
          ) : (
            <table className="overview-table">
              <thead>
                <tr>
                  <th>Zeit</th>
                  <th>Asset</th>
                  <th>Strategie</th>
                  <th>Gewinn</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.runs.map((run) => (
                  <tr key={run.run_id}>
                    <td>{run.created_at.slice(0, 16).replace("T", " ")}</td>
                    <td>{run.symbol}</td>
                    <td>{run.strategy_name}</td>
                    <td>{formatMoney(run.net_profit, run.currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          <h2>Alerts</h2>
          {dashboard.events.length === 0 ? (
            <p className="overview-note">Noch keine Auslösung.</p>
          ) : (
            <table className="overview-table">
              <thead>
                <tr>
                  <th>Tag</th>
                  <th>Asset</th>
                  <th>Regel</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.events.map((event) => (
                  <tr key={event.event_id}>
                    <td>{event.bar_time.slice(0, 10)}</td>
                    <td>{event.symbol}</td>
                    <td>{event.rule_name}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
    </section>
  );
}

function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Die API antwortet nicht.";
  }
  try {
    const body = JSON.parse(error.message) as { detail?: string };
    if (body.detail) {
      return body.detail;
    }
  } catch {
    return error.message || "Die Anfrage wurde abgelehnt.";
  }
  return error.message || "Die Anfrage wurde abgelehnt.";
}
