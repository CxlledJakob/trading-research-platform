import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { allowedIn } from "../../app/navigation";
import { useWorkspace } from "../../app/workspace";
import { PageHeader } from "../../components/PageHeader";
import { Kpi, Panel } from "../../design/Panel";
import { ApiError } from "../../services/client";
import { getDashboard, type Dashboard } from "../../services/overview";
import { formatMoney } from "../watchlist/watchlistView";
import "./dashboard.css";

export function DashboardPage() {
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [error, setError] = useState("");
  const workspace = useWorkspace();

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

  function jump(path: string, label: string) {
    return allowedIn(workspace, path) ? <Link to={path}>{label}</Link> : null;
  }

  return (
    <section className="page">
      <PageHeader
        title="Dashboard"
        intro="Überblick über die gespeicherten Assets, die letzten Backtests und die Alerts."
      />
      {error ? <p className="overview-error">{error}</p> : null}
      {dashboard === null ? (
        <p className="ui-empty">Lade die Übersicht.</p>
      ) : (
        <div className="ui-stack">
          <div className="ui-kpis">
            <Kpi
              feature
              label="Portfolio"
              value={formatMoney(dashboard.portfolio_cash, "EUR")}
              sub="Cash im manuellen Depot"
            />
            <Kpi
              label="Paper Trading"
              value={formatMoney(dashboard.paper_cash, "EUR")}
              sub="Cash im Übungsdepot"
            />
            <Kpi label="Assets" value={dashboard.asset_count} sub="gespeicherte Titel" />
          </div>

          <div className="ui-grid">
            <Panel title="Relevante Assets" actions={jump("/watchlist", "Watchlist")}>
              {dashboard.relevant.length === 0 ? (
                <p className="ui-empty">Noch keine Position, kein Backtest und keine Auslösung.</p>
              ) : (
                <div className="ui-panel-flush">
                  <table>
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
                          <td>
                            <Link
                              className="overview-symbol"
                              to={`/chart?asset=${encodeURIComponent(asset.asset_id)}`}
                            >
                              {asset.symbol}
                            </Link>
                          </td>
                          <td>{asset.name}</td>
                          <td>{asset.currency}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Panel>

            <Panel title="Letzte Backtests" actions={jump("/backtesting", "Backtest")}>
              {dashboard.runs.length === 0 ? (
                <p className="ui-empty">Noch kein Backtest.</p>
              ) : (
                <div className="ui-panel-flush">
                  <table>
                    <thead>
                      <tr>
                        <th>Zeit (UTC)</th>
                        <th>Asset</th>
                        <th>Strategie</th>
                        <th className="num">Gewinn</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dashboard.runs.map((run) => (
                        <tr key={run.run_id}>
                          <td title={run.created_at}>{shortStamp(run.created_at)}</td>
                          <td>{run.symbol}</td>
                          <td>{run.strategy_name}</td>
                          <td className={`num ${profitClass(run.net_profit)}`}>
                            {formatMoney(run.net_profit, run.currency)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Panel>

            <Panel title="Alerts" actions={jump("/alerts", "Regeln")}>
              {dashboard.events.length === 0 ? (
                <p className="ui-empty">Noch keine Auslösung.</p>
              ) : (
                <div className="ui-panel-flush">
                  <table>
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
                </div>
              )}
            </Panel>
          </div>
        </div>
      )}
    </section>
  );
}

function shortStamp(value: string): string {
  return `${value.slice(8, 10)}.${value.slice(5, 7)}. ${value.slice(11, 16)}`;
}

function profitClass(value: string): string {
  const number = Number(value);
  if (number > 0) {
    return "overview-up";
  }
  return number < 0 ? "overview-down" : "";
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
