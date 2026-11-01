import { useEffect, useState } from "react";

import { PageHeader } from "../../components/PageHeader";
import { Kpi, Panel } from "../../design/Panel";
import { getDataHealth, type SeriesHealth } from "../../services/overview";
import { errorText } from "./errors";
import "../dashboard/dashboard.css";

const STATUS_LABEL: Record<string, string> = {
  ok: "in Ordnung",
  warning: "Hinweis",
  error: "Fehler",
};

const STATUS_CHIP: Record<string, string> = {
  ok: "ui-chip-ok",
  warning: "ui-chip-warn",
  error: "ui-chip-error",
};

const TIMEFRAME_LABEL: Record<string, string> = {
  "1day": "Daily",
  "4h": "4 Stunden",
  "5min": "5 Minuten",
};

export function DataHealthPage() {
  const [health, setHealth] = useState<SeriesHealth[] | null>(null);
  const [error, setError] = useState("");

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

  return (
    <section className="page">
      <PageHeader
        title="Datenqualität"
        intro="Prüft jede gespeicherte Serie auf Lücken, Reihenfolge, OHLC, Zeitzone und Aktualität."
      />
      {error ? <p className="overview-error">{error}</p> : null}
      {health === null ? (
        error ? null : <p className="ui-empty">Datenqualität wird geladen.</p>
      ) : (
        <HealthTable rows={health} />
      )}
    </section>
  );
}

function HealthTable({ rows }: { rows: SeriesHealth[] }) {
  const errors = rows.filter((row) => row.status === "error").length;
  const warnings = rows.filter((row) => row.status === "warning").length;
  const ok = rows.filter((row) => row.status === "ok").length;
  return (
    <div className="ui-stack">
      <div className="ui-kpis">
        <Kpi label="Fehler" value={errors} sub="Serien mit Datenfehler" />
        <Kpi label="Hinweise" value={warnings} sub="Feiertage und Alter bleiben Hinweise" />
        <Kpi label="In Ordnung" value={ok} sub={`von ${rows.length} Serien`} />
      </div>
      <Panel title="Serien" solid>
        {rows.length === 0 ? (
          <p className="ui-empty">Keine Serie gespeichert.</p>
        ) : (
          <div className="ui-panel-flush">
            <table>
              <thead>
                <tr>
                  <th>Titel</th>
                  <th>Zeit</th>
                  <th>Status</th>
                  <th>Von</th>
                  <th>Bis</th>
                  <th className="num">Kerzen</th>
                  <th>Hinweis</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={`${row.asset_id}-${row.timeframe}`}>
                    <td className="overview-symbol">{row.symbol}</td>
                    <td>{TIMEFRAME_LABEL[row.timeframe] ?? row.timeframe}</td>
                    <td>
                      <span className={`ui-chip ${STATUS_CHIP[row.status] ?? ""}`}>
                        {STATUS_LABEL[row.status] ?? row.status}
                      </span>
                    </td>
                    <td>{stamp(row.first, row.timeframe)}</td>
                    <td>{stamp(row.last, row.timeframe)}</td>
                    <td className="num">{row.bar_count}</td>
                    <td className="ui-note wrap">{hint(row)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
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
