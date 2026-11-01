import { useEffect, useState, type FormEvent } from "react";

import { PageHeader } from "../../components/PageHeader";
import { Panel } from "../../design/Panel";
import { ApiError } from "../../services/client";
import {
  createAlert,
  evaluateAlerts,
  getAlerts,
  toggleAlert,
  type AlertSnapshot,
} from "../../services/alerts";
import { listAssets, type AssetSummary } from "../../services/market";
import {
  ALERT_FIELDS,
  ALERT_OPERATORS,
  alertBody,
  emptyCondition,
  ruleText,
  type ConditionDraft,
} from "./alertView";
import "./alert.css";

export function AlertsPage() {
  const [snapshot, setSnapshot] = useState<AlertSnapshot | null>(null);
  const [assets, setAssets] = useState<AssetSummary[]>([]);
  const [name, setName] = useState("");
  const [assetId, setAssetId] = useState("");
  const [combiner, setCombiner] = useState<"and" | "or">("and");
  const [conditions, setConditions] = useState<ConditionDraft[]>([emptyCondition()]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([getAlerts(), listAssets()])
      .then(([next, listed]) => {
        if (!active) {
          return;
        }
        setSnapshot(next);
        setAssets(listed);
        setAssetId((current) => current || listed[0]?.asset_id || "");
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

  function updateCondition(index: number, patch: Partial<ConditionDraft>) {
    setConditions((current) =>
      current.map((condition, position) =>
        position === index ? { ...condition, ...patch } : condition,
      ),
    );
  }

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await createAlert(
        alertBody({ name, assetId, combiner, conditions }),
      );
      setSnapshot(await getAlerts());
      setName("");
      setConditions([emptyCondition()]);
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  async function onToggle(ruleId: string) {
    setBusy(true);
    setError("");
    try {
      await toggleAlert(ruleId);
      setSnapshot(await getAlerts());
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  async function onEvaluate() {
    setBusy(true);
    setError("");
    try {
      const created = await evaluateAlerts();
      setSnapshot(await getAlerts());
      setNotice(
        created.length === 0
          ? "Keine neue Auslösung."
          : created.length === 1
            ? "1 neue Auslösung."
            : `${created.length} neue Auslösungen.`,
      );
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  const symbols = new Map(assets.map((asset) => [asset.asset_id, asset.symbol]));
  const names = new Map((snapshot?.rules ?? []).map((rule) => [rule.rule_id, rule.name]));
  const ready =
    name.trim() !== "" &&
    assetId !== "" &&
    conditions.every((condition) => condition.right.trim() !== "");

  return (
    <section className="page">
      <PageHeader
        title="Alerts"
        intro="Eine Regel vergleicht Kurs und Indikatoren des letzten Daily-Bars. Mehrere Bedingungen gelten zusammen mit UND oder ODER."
      />
      <div className="ui-stack">
        {error ? <p className="alert-error">{error}</p> : null}
        {notice ? <p className="alert-note">{notice}</p> : null}
        <Panel title="Neue Regel">
          <form className="ui-form alert-form" onSubmit={onCreate}>
            <label>
              Name
              <input value={name} onChange={(event) => setName(event.target.value)} />
            </label>
            <label>
              Wertpapier
              <select value={assetId} onChange={(event) => setAssetId(event.target.value)}>
                {assets.map((asset) => (
                  <option key={asset.asset_id} value={asset.asset_id}>
                    {asset.symbol}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Verknüpfung
              <select
                value={combiner}
                onChange={(event) => setCombiner(event.target.value as "and" | "or")}
              >
                <option value="and">UND</option>
                <option value="or">ODER</option>
              </select>
            </label>
            {conditions.map((condition, index) => (
              <div className="alert-condition" key={index}>
                <label>
                  Feld
                  <select
                    value={condition.left}
                    onChange={(event) => updateCondition(index, { left: event.target.value })}
                  >
                    {ALERT_FIELDS.map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Vergleich
                  <select
                    value={condition.operator}
                    onChange={(event) =>
                      updateCondition(index, {
                        operator: event.target.value as ConditionDraft["operator"],
                      })
                    }
                  >
                    {ALERT_OPERATORS.map((operator) => (
                      <option key={operator} value={operator}>
                        {operator}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Gegen
                  <select
                    value={condition.rightMode}
                    onChange={(event) =>
                      updateCondition(index, {
                        rightMode: event.target.value as ConditionDraft["rightMode"],
                        right: event.target.value === "field" ? "sma_50" : "",
                      })
                    }
                  >
                    <option value="value">Zahl</option>
                    <option value="field">Feld</option>
                  </select>
                </label>
                {condition.rightMode === "value" ? (
                  <label>
                    Wert
                    <input
                      value={condition.right}
                      onChange={(event) => updateCondition(index, { right: event.target.value })}
                    />
                  </label>
                ) : (
                  <label>
                    Feld
                    <select
                      value={condition.right}
                      onChange={(event) => updateCondition(index, { right: event.target.value })}
                    >
                      {ALERT_FIELDS.map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
              </div>
            ))}
            <button
              type="button"
              onClick={() => setConditions((current) => [...current, emptyCondition()])}
            >
              Bedingung
            </button>
            <button type="submit" disabled={busy || !ready}>
              Regel speichern
            </button>
          </form>
        </Panel>
        <div className="ui-grid">
          <Panel
            title="Regeln"
            actions={
              <button type="button" onClick={onEvaluate} disabled={busy || snapshot === null}>
                Prüfen
              </button>
            }
          >
            {snapshot === null ? (
              <p className="ui-empty">Lade die Regeln.</p>
            ) : snapshot.rules.length === 0 ? (
              <p className="ui-empty">Noch keine Regel.</p>
            ) : (
              <ul className="alert-list">
                {snapshot.rules.map((rule) => (
                  <li key={rule.rule_id}>
                    <div>
                      <strong>{rule.name}</strong>
                      <span className="muted"> {symbols.get(rule.asset_id) ?? rule.asset_id}</span>
                      <p>{ruleText(rule.combiner, rule.conditions)}</p>
                      <span className={`ui-chip ${rule.enabled ? "ui-chip-ok" : ""}`}>
                        {rule.enabled ? "Aktiv" : "Pausiert"}
                      </span>
                    </div>
                    <button type="button" onClick={() => onToggle(rule.rule_id)} disabled={busy}>
                      {rule.enabled ? "Pausieren" : "Aktivieren"}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
          <Panel title="Auslösungen">
            {snapshot === null || snapshot.events.length === 0 ? (
              <p className="ui-empty">Noch keine Auslösung.</p>
            ) : (
              <div className="ui-panel-flush">
                <table>
                  <thead>
                    <tr>
                      <th>Tag</th>
                      <th>Symbol</th>
                      <th>Regel</th>
                    </tr>
                  </thead>
                  <tbody>
                    {snapshot.events.map((item) => (
                      <tr key={item.event_id}>
                        <td>{item.bar_time.slice(0, 10)}</td>
                        <td>{symbols.get(item.asset_id) ?? item.asset_id}</td>
                        <td>{names.get(item.rule_id) ?? item.rule_id}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        </div>
      </div>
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
