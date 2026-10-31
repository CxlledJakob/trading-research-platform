import { useEffect, useState } from "react";

import { ApiError } from "../../services/client";
import { listCostProfiles, type CostProfile } from "../../services/backtests";
import {
  getDataHealth,
  getSettings,
  runDataUpdate,
  type SeriesHealth,
  type SettingsView,
} from "../../services/overview";
import { formatMoney } from "../watchlist/watchlistView";
import "../dashboard/dashboard.css";

const PROVIDERS: Record<string, string> = {
  yfinance: "Yahoo Finance",
  alpaca: "Alpaca",
  twelvedata: "Twelve Data",
};

export function SettingsPage() {
  const [settings, setSettings] = useState<SettingsView | null>(null);
  const [health, setHealth] = useState<SeriesHealth[] | null>(null);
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

  useEffect(() => {
    let active = true;
    getDataHealth()
      .then((rows) => {
        if (active) {
          setHealth(rows);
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

      <h2>Datenqualität</h2>
      {health === null ? (
        <p className="overview-note">Datenqualität wird geladen.</p>
      ) : (
        <HealthTable rows={health} />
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

const STATUS_LABEL: Record<string, string> = {
  ok: "in Ordnung",
  warning: "Hinweis",
  error: "Fehler",
};

const TIMEFRAME_LABEL: Record<string, string> = {
  "1day": "Daily",
  "4h": "4 Stunden",
  "5min": "5 Minuten",
};

function HealthTable({ rows }: { rows: SeriesHealth[] }) {
  const errors = rows.filter((row) => row.status === "error").length;
  const warnings = rows.filter((row) => row.status === "warning").length;
  const ok = rows.filter((row) => row.status === "ok").length;
  return (
    <>
      <p className="overview-note">
        {errors} Fehler, {warnings} Hinweise, {ok} in Ordnung. Feiertage erscheinen als
        Hinweis. Alter allein bleibt ein Hinweis.
      </p>
      {rows.length === 0 ? (
        <p className="overview-note">Keine Serie gespeichert.</p>
      ) : (
        <table className="overview-table">
          <thead>
            <tr>
              <th>Titel</th>
              <th>Zeit</th>
              <th>Status</th>
              <th>Von</th>
              <th>Bis</th>
              <th>Kerzen</th>
              <th>Hinweis</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={`${row.asset_id}-${row.timeframe}`}>
                <td>{row.symbol}</td>
                <td>{TIMEFRAME_LABEL[row.timeframe] ?? row.timeframe}</td>
                <td className={`health-${row.status}`}>{STATUS_LABEL[row.status] ?? row.status}</td>
                <td>{stamp(row.first, row.timeframe)}</td>
                <td>{stamp(row.last, row.timeframe)}</td>
                <td>{row.bar_count}</td>
                <td>{hint(row)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

function stamp(value: string | null, timeframe: string): string {
  if (value === null) {
    return "–";
  }
  if (timeframe === "1day") {
    return value.slice(0, 10);
  }
  return value.slice(0, 16).replace("T", " ");
}

function hint(row: SeriesHealth): string {
  const notes = row.checks.filter((check) => check.status !== "ok").map((check) => check.detail);
  return notes.length === 0 ? "in Ordnung" : notes.join("; ");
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
