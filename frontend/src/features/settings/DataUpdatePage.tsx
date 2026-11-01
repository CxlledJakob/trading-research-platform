import { useEffect, useState } from "react";

import { refreshStatus } from "../../components/HeaderStatus";
import { PageHeader } from "../../components/PageHeader";
import { Kpi, Panel } from "../../design/Panel";
import { getSettings, runDataUpdate, type SettingsView } from "../../services/overview";
import { errorText } from "./errors";
import "../dashboard/dashboard.css";

export function DataUpdatePage() {
  const [settings, setSettings] = useState<SettingsView | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    getSettings()
      .then((next) => {
        if (active) {
          setSettings(next);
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
      refreshStatus();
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
      <PageHeader
        title="Datenupdate"
        intro="Lädt neue Kerzen für alle gespeicherten Serien bei den hinterlegten Providern."
        actions={
          <button
            type="button"
            className="ui-btn ui-btn-primary"
            onClick={() => void onUpdate()}
            disabled={busy || settings === null}
          >
            {busy ? "Aktualisiert …" : "Daten aktualisieren"}
          </button>
        }
      />
      {error ? <p className="overview-error">{error}</p> : null}
      {notice ? <p className="overview-note">{notice}</p> : null}

      {settings === null ? (
        <p className="ui-empty">Lade den letzten Stand.</p>
      ) : (
        <div className="ui-stack">
          <div className="ui-kpis">
            <Kpi feature label="Letztes Update" value={lastUpdate(settings.last_update)} />
            <Kpi label="Aktualisiert" value={settings.updated} sub="Serien mit neuen Kerzen" />
            <Kpi label="Fehlgeschlagen" value={settings.failed} sub="Serien mit Fehler" />
            <Kpi label="Übersprungen" value={settings.skipped} sub="inaktive Titel" />
          </div>
          {settings.updates.length > 0 ? (
            <Panel title="Fehler">
              <div className="ui-panel-flush">
                <table>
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
                        <td className="overview-down wrap">{item.error}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
          ) : null}
        </div>
      )}
    </section>
  );
}

function lastUpdate(value: string | null): string {
  return value === null ? "nie" : new Date(value).toLocaleString("de-DE");
}
