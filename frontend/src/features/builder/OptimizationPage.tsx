import { useEffect, useState } from "react";

import { PageHeader } from "../../components/PageHeader";
import { listAssets, type AssetSummary } from "../../services/market";
import { loadOrigin, originLabel } from "./builderModel";
import { OptimizerPanel } from "./OptimizerPanel";
import "./builder.css";

export function OptimizationPage() {
  const [origin] = useState(() => loadOrigin(window.localStorage));
  const [assets, setAssets] = useState<AssetSummary[] | null>(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    listAssets(true)
      .then((loaded) => {
        if (active) {
          setAssets(loaded);
        }
      })
      .catch(() => {
        if (active) {
          setMessage("Die API antwortet nicht.");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="page builder-page">
      <PageHeader
        title="Optimierung"
        intro={`Gespeicherte Versionen über Parameter-Raster suchen und auf Robustheit prüfen. Im Builder offen: ${originLabel(origin)}.`}
      />
      {message ? <p className="builder-message">{message}</p> : null}
      {assets === null ? null : (
        <OptimizerPanel origin={origin?.dirty ? null : origin} assets={assets} />
      )}
    </section>
  );
}
