import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import {
  addExamples,
  cloneStrategy,
  getStrategy,
  listLibrary,
  setArchived,
  type LibraryOverview,
  type LibraryStrategy,
  type SavedVersion,
} from "../../services/library";
import type { Origin } from "./builderModel";

const PYTHON_LABELS: Record<string, string> = {
  sma_cross: "SMA-Kreuz",
  protected_entry: "Geschützter Einstieg",
};

export function LibraryPanel({
  origin,
  refresh,
  onOpen,
  onMessage,
}: {
  origin: Origin | null;
  refresh: number;
  onOpen: (strategy: LibraryStrategy, version: SavedVersion) => void;
  onMessage: (message: string) => void;
}) {
  const [overview, setOverview] = useState<LibraryOverview | null>(null);
  const [showArchived, setShowArchived] = useState(false);
  const [details, setDetails] = useState<Record<string, LibraryStrategy>>({});
  const [reload, setReload] = useState(0);
  const [cloning, setCloning] = useState<{ strategyId: string; name: string } | null>(null);

  useEffect(() => {
    let active = true;
    listLibrary(showArchived)
      .then((loaded) => {
        if (active) {
          setOverview(loaded);
        }
      })
      .catch(() => {
        if (active) {
          onMessage("Die Bibliothek ist nicht erreichbar.");
        }
      });
    return () => {
      active = false;
    };
  }, [showArchived, refresh, reload, onMessage]);

  useEffect(() => {
    setDetails({});
  }, [refresh, reload]);

  async function toggle(strategyId: string) {
    if (details[strategyId]) {
      const next = { ...details };
      delete next[strategyId];
      setDetails(next);
      return;
    }
    try {
      const loaded = await getStrategy(strategyId);
      setDetails((current) => ({ ...current, [strategyId]: loaded }));
    } catch (error) {
      onMessage(errorMessage(error));
    }
  }

  async function clone(strategy: LibraryStrategy, version: number, name: string) {
    try {
      const created = await cloneStrategy(strategy.strategy_id, version, name);
      onMessage(`${created.name} v1 angelegt.`);
      setCloning(null);
      setReload((value) => value + 1);
    } catch (error) {
      onMessage(errorMessage(error));
    }
  }

  async function createExamples() {
    try {
      const result = await addExamples();
      onMessage(
        result.created.length > 0
          ? `Angelegt: ${result.created.join(", ")}.`
          : "Die Beispiele sind schon in der Bibliothek.",
      );
      setReload((value) => value + 1);
    } catch (error) {
      onMessage(errorMessage(error));
    }
  }

  async function archive(strategy: LibraryStrategy, archived: boolean) {
    try {
      await setArchived(strategy.strategy_id, archived);
      onMessage(archived ? `${strategy.name} archiviert.` : `${strategy.name} wiederhergestellt.`);
      setReload((value) => value + 1);
    } catch (error) {
      onMessage(errorMessage(error));
    }
  }

  return (
    <aside className="ui-card library-panel">
      <h2>Bibliothek</h2>
      <label className="check library-archived">
        <input
          type="checkbox"
          checked={showArchived}
          onChange={(event) => setShowArchived(event.target.checked)}
        />
        Archivierte zeigen
      </label>
      {overview === null ? (
        <p className="builder-note">Wird geladen.</p>
      ) : overview.strategies.length === 0 ? (
        <p className="builder-note">Noch keine gespeicherte Strategie.</p>
      ) : (
        <ul className="library-list">
          {overview.strategies.map((strategy) => {
            const detail = details[strategy.strategy_id];
            const current = origin?.strategyId === strategy.strategy_id;
            return (
              <li
                key={strategy.strategy_id}
                className={`${current ? "current" : ""}${strategy.archived ? " archived" : ""}`}
              >
                <div className="library-row">
                  <button
                    type="button"
                    className="library-name"
                    onClick={() => void toggle(strategy.strategy_id)}
                  >
                    {detail ? "▾" : "▸"} {strategy.name}
                  </button>
                  <span className="library-meta">v{strategy.latest_version}</span>
                </div>
                <div className="library-actions">
                  <button
                    type="button"
                    onClick={() =>
                      setCloning({
                        strategyId: strategy.strategy_id,
                        name: `${strategy.name} (Kopie)`,
                      })
                    }
                  >
                    Klonen
                  </button>
                  <button type="button" onClick={() => void archive(strategy, !strategy.archived)}>
                    {strategy.archived ? "Wiederherstellen" : "Archivieren"}
                  </button>
                </div>
                {cloning?.strategyId === strategy.strategy_id ? (
                  <form
                    className="library-clone"
                    onSubmit={(event) => {
                      event.preventDefault();
                      void clone(strategy, strategy.latest_version, cloning.name);
                    }}
                  >
                    <label>
                      Name der Kopie von v{strategy.latest_version}
                      <input
                        autoFocus
                        value={cloning.name}
                        onChange={(event) =>
                          setCloning({ ...cloning, name: event.target.value })
                        }
                      />
                    </label>
                    <div className="library-actions">
                      <button type="submit" disabled={!cloning.name.trim()}>
                        Anlegen
                      </button>
                      <button type="button" onClick={() => setCloning(null)}>
                        Abbrechen
                      </button>
                    </div>
                  </form>
                ) : null}
                {detail ? (
                  <ol className="library-versions" reversed>
                    {[...detail.versions].reverse().map((version) => (
                      <li
                        key={version.version}
                        className={
                          current && origin?.version === version.version ? "current" : ""
                        }
                      >
                        <span>
                          v{version.version} · {version.created_at.slice(0, 16).replace("T", " ")}
                        </span>
                        {version.notes ? <span className="library-notes">{version.notes}</span> : null}
                        <button type="button" onClick={() => onOpen(detail, version)}>
                          Öffnen
                        </button>
                      </li>
                    ))}
                  </ol>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
      <button
        type="button"
        className="library-examples"
        title="Drei Beispielstrategien mit verschiedenen Indikatoren und Parametern anlegen"
        onClick={() => void createExamples()}
      >
        Beispiele hinzufügen
      </button>
      <h3>Python-Strategien</h3>
      <p className="builder-note">
        Nur lesend; ihre Version folgt dem Code. Sie laufen über die{" "}
        <Link to="/backtesting">Backtesting-Seite</Link>.
      </p>
      <ul className="library-python">
        {(overview?.python ?? []).map((info) => (
          <li key={info.name}>
            <strong>{PYTHON_LABELS[info.name] ?? info.name}</strong>
            <span className="library-notes">{info.description}</span>
          </li>
        ))}
      </ul>
    </aside>
  );
}

function errorMessage(error: unknown): string {
  if (error instanceof Error && error.message) {
    try {
      const body = JSON.parse(error.message) as { detail?: unknown };
      if (typeof body.detail === "string") {
        return body.detail;
      }
    } catch {
      return error.message;
    }
    return error.message;
  }
  return "Die API antwortet nicht.";
}
