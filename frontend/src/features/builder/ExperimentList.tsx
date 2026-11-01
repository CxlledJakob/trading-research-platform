import { useState } from "react";

import type { Experiment } from "../../services/optimizer";
import { asMoney, asPercent, asScore, day } from "./optimizerFormat";

export function ExperimentList({
  experiments,
  assetLabel,
  busy,
  onUpdate,
}: {
  experiments: Experiment[];
  assetLabel: (assetId: string) => string;
  busy: boolean;
  onUpdate: (id: string, name: string, notes: string, tags: string[]) => void;
}) {
  const [selected, setSelected] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [notes, setNotes] = useState("");
  const [tags, setTags] = useState("");
  const current = experiments.find((item) => item.experiment_id === selected) ?? null;

  function choose(item: Experiment) {
    setSelected(item.experiment_id);
    setName(item.name);
    setNotes(item.notes);
    setTags(item.tags.join(", "));
  }

  return (
    <section className="ui-card ui-panel optimizer-experiments">
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Strategie</th>
            <th>Asset</th>
            <th>Fenster</th>
            <th>Zeitraum</th>
            <th>Kandidat</th>
            <th>Score</th>
            <th>Holdout</th>
            <th>Walk-Forward</th>
            <th>Monte Carlo</th>
            <th>Edge</th>
          </tr>
        </thead>
        <tbody>
          {experiments.map((item) => (
            <tr
              key={item.experiment_id}
              className={item.experiment_id === selected ? "optimizer-recommended" : undefined}
              onClick={() => choose(item)}
            >
              <td>{item.name}</td>
              <td>
                {item.strategy_name} v{item.strategy_version}
              </td>
              <td>{assetLabel(item.asset_id)}</td>
              <td>{item.split_policy === "full_period" ? "Gesamt" : "60/20/20"}</td>
              <td>
                {day(item.period_start)} bis {day(item.period_end)}
              </td>
              <td>{item.candidate}</td>
              <td>{asScore(item.score)}</td>
              <td>{item.oos_error ?? asMoney(item.oos_net_profit)}</td>
              <td>{asScore(item.walk_mean)}</td>
              <td>{asPercent(item.monte_loss)}</td>
              <td>{asPercent(item.edge_share)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="builder-note">
        Bei 60/20/20 läuft der Zeitraum bis zum Ende des gesperrten Tests. Die Suche selbst sah nur
        das Train.
      </p>
      {current ? (
        <form
          className="optimizer-experiment-edit"
          onSubmit={(event) => {
            event.preventDefault();
            onUpdate(
              current.experiment_id,
              name.trim(),
              notes,
              tags
                .split(",")
                .map((item) => item.trim())
                .filter((item) => item.length > 0),
            );
          }}
        >
          <label>
            Name
            <input value={name} onChange={(event) => setName(event.target.value)} />
          </label>
          <label>
            Notiz
            <input value={notes} onChange={(event) => setNotes(event.target.value)} />
          </label>
          <label>
            Tags
            <input
              value={tags}
              onChange={(event) => setTags(event.target.value)}
              placeholder="mit Komma trennen"
            />
          </label>
          <button type="submit" disabled={busy}>
            Speichern
          </button>
        </form>
      ) : (
        <p className="builder-note">Zeile wählen, um Name, Notiz und Tags zu ändern.</p>
      )}
    </section>
  );
}
