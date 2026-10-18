import { useEffect, useState } from "react";

import { ApiError } from "../../services/client";
import { listCostProfiles, type CostProfile } from "../../services/backtests";
import { getSettings, runDataUpdate, type SettingsView } from "../../services/overview";
import { formatMoney } from "../watchlist/watchlistView";
import "../dashboard/dashboard.css";

const PROVIDERS: Record<string, string> = {
  yfinance: "Yahoo Finance",
  alpaca: "Alpaca",
  twelvedata: "Twelve Data",
};

export function SettingsPage() {
  const [settings, setSettings] = useState<SettingsView | null>(null);
  const [costs, setCosts] = useState<CostProfile[]>([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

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

  async function onUpdate() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const report = await runDataUpdate();
      setSettings(await getSettings());
      setNotice(
        `Aktualisiert ${report.updated}, fehlgeschlagen ${report.failed}, übersprungen ${report.skipped}.`,
      );
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page">
      <h1>Einstellungen</h1>
      <p>Provider, Datenupdate und die gespeicherten Kostenprofile.</p>
      {error ? <p className="overview-error">{error}</p> : null}
      {notice ? <p className="overview-note">{notice}</p> : null}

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

      <h2>Datenupdate</h2>
      <div className="overview-actions">
        <button type="button" onClick={onUpdate} disabled={busy || settings === null}>
          Daten aktualisieren
        </button>
      </div>
      {settings === null ? null : (
        <p className="overview-note">
          Zuletzt: {settings.updated} aktualisiert, {settings.failed} fehlgeschlagen,{" "}
          {settings.skipped} übersprungen.
        </p>
      )}
      {settings !== null && settings.updates.length > 0 ? (
        <table className="overview-table">
          <thead>
            <tr>
              <th>Asset</th>
              <th>Zeit</th>
              <th>Fehler</th>
            </tr>
          </thead>
          <tbody>
            {settings.updates.map((item) => (
              <tr key={`${item.asset_id}-${item.timeframe}`}>
                <td>{item.asset_id}</td>
                <td>{item.timeframe}</td>
                <td>{item.error}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}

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
