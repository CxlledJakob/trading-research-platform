import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { PageHeader } from "../../components/PageHeader";
import { ApiError } from "../../services/client";
import { listAssets, type AssetSummary } from "../../services/market";
import { listExperiments, updateExperiment, type Experiment } from "../../services/optimizer";
import { ExperimentList } from "./ExperimentList";
import "./builder.css";

export function ExperimentsPage() {
  const [experiments, setExperiments] = useState<Experiment[] | null>(null);
  const [assets, setAssets] = useState<AssetSummary[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([listExperiments(), listAssets(true)])
      .then(([loaded, loadedAssets]) => {
        if (active) {
          setExperiments(loaded);
          setAssets(loadedAssets);
        }
      })
      .catch((error) => {
        if (active) {
          setMessage(errorText(error));
        }
      });
    return () => {
      active = false;
    };
  }, [reload]);

  async function change(id: string, name: string, notes: string, tags: string[]) {
    setBusy(true);
    try {
      await updateExperiment(id, name, notes, tags);
      setMessage("Experiment aktualisiert.");
      setReload((value) => value + 1);
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  const assetLabel = (assetId: string) =>
    assets.find((asset) => asset.asset_id === assetId)?.symbol ?? assetId;

  return (
    <section className="page builder-page">
      <PageHeader
        title="Experimente"
        intro="Gesicherte Optimierungen mit Kandidat, Robustheit, Notiz und Tags."
      />
      {message ? <p className="builder-message">{message}</p> : null}
      {experiments === null ? null : experiments.length === 0 ? (
        <p className="builder-note">
          Noch keine Experimente. Unter <Link to="/optimization">Optimierung</Link> lässt sich ein
          Lauf mit empfohlenem Kandidaten als Experiment sichern.
        </p>
      ) : (
        <ExperimentList
          experiments={experiments}
          assetLabel={assetLabel}
          busy={busy}
          onUpdate={(id, name, notes, tags) => void change(id, name, notes, tags)}
        />
      )}
    </section>
  );
}

function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Die API antwortet nicht.";
  }
  try {
    const body = JSON.parse(error.message) as { detail?: unknown };
    if (typeof body.detail === "string") {
      return body.detail;
    }
  } catch {
    return error.message || "Die Anfrage wurde abgelehnt.";
  }
  return error.message || "Die Anfrage wurde abgelehnt.";
}
