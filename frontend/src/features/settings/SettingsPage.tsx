import { useEffect, useState } from "react";

import { PageHeader } from "../../components/PageHeader";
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

      <h2>Darstellung</h2>
      <div className="overview-actions">
        <ThemeToggle />
      </div>
      <p className="overview-note">System folgt der Einstellung des Betriebssystems.</p>

      <h2>Provider</h2>
      {settings === null ? (
        <p className="overview-note">Lade die Einstellungen.</p>
      ) : (
        <table className="overview-table">
          <thead>
            <tr>
              <th>Provider</th>
              <th>Schlüssel</th>
              <th>Mappings</th>
            </tr>
          </thead>
          <tbody>
            {settings.providers.map((provider) => (
              <tr key={provider.name}>
                <td>{PROVIDERS[provider.name] ?? provider.name}</td>
                <td>{provider.configured ? "vorhanden" : "fehlt"}</td>
                <td>{provider.mappings}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>Kostenprofile</h2>
      <table className="overview-table">
        <thead>
          <tr>
            <th>Profil</th>
            <th>Fix</th>
            <th>Prozent</th>
          </tr>
        </thead>
        <tbody>
          {costs.map((profile) => (
            <tr key={profile.name}>
              <td>{profile.name}</td>
              <td>{formatMoney(profile.fixed, profile.currency)}</td>
              <td>{profile.percent}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
