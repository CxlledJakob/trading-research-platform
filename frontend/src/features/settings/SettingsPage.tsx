import { useEffect, useState } from "react";

import { PageHeader } from "../../components/PageHeader";
import { Panel } from "../../design/Panel";
import { ThemeToggle } from "../../design/ThemeToggle";
import { listCostProfiles, type CostProfile } from "../../services/backtests";
import { getSettings, type SettingsView } from "../../services/overview";
import { formatMoney } from "../watchlist/watchlistView";
import { errorText } from "./errors";
import "../dashboard/dashboard.css";

const PROVIDERS: Record<string, string> = {
  yfinance: "Yahoo Finance",
  alpaca: "Alpaca",
  twelvedata: "Twelve Data",
};

export function SettingsPage() {
  const [settings, setSettings] = useState<SettingsView | null>(null);
  const [costs, setCosts] = useState<CostProfile[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([getSettings(), listCostProfiles("EUR")])
      .then(([next, profiles]) => {
        if (!active) {
          return;
        }
        setSettings(next);
        setCosts(profiles);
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
      <PageHeader title="Allgemein" intro="Darstellung, Provider und die gespeicherten Kostenprofile." />
      {error ? <p className="overview-error">{error}</p> : null}
      <div className="ui-grid">
        <Panel title="Darstellung">
          <div className="overview-actions">
            <ThemeToggle />
          </div>
          <p className="ui-note">System folgt der Einstellung des Betriebssystems.</p>
        </Panel>

        <Panel title="Provider">
          {settings === null ? (
            <p className="ui-empty">Lade die Einstellungen.</p>
          ) : (
            <div className="ui-panel-flush">
              <table>
                <thead>
                  <tr>
                    <th>Provider</th>
                    <th>Schlüssel</th>
                    <th className="num">Mappings</th>
                  </tr>
                </thead>
                <tbody>
                  {settings.providers.map((provider) => (
                    <tr key={provider.name}>
                      <td>{PROVIDERS[provider.name] ?? provider.name}</td>
                      <td>
                        <span
                          className={`ui-chip ${provider.configured ? "ui-chip-ok" : "ui-chip-warn"}`}
                        >
                          {provider.configured ? "vorhanden" : "fehlt"}
                        </span>
                      </td>
                      <td className="num">{provider.mappings}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <Panel title="Kostenprofile">
          <div className="ui-panel-flush">
            <table>
              <thead>
                <tr>
                  <th>Profil</th>
                  <th className="num">Fix</th>
                  <th className="num">Prozent</th>
                </tr>
              </thead>
              <tbody>
                {costs.map((profile) => (
                  <tr key={profile.name}>
                    <td>{profile.name}</td>
                    <td className="num">{formatMoney(profile.fixed, profile.currency)}</td>
                    <td className="num">{profile.percent}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </section>
  );
}
