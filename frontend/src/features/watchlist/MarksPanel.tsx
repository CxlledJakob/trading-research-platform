import { useState } from "react";

import { ApiError } from "../../services/client";
import {
  deleteLabel,
  postLabel,
  putCollectionMembership,
  putLabelMembership,
  type Collection,
  type LabelColor,
  type UserLabel,
  type WatchlistRow,
} from "../../services/watchlist";
import { userLabels } from "./boardView";

const COLORS: readonly { id: LabelColor; label: string }[] = [
  { id: "blue", label: "Blau" },
  { id: "pink", label: "Pink" },
  { id: "yellow", label: "Gelb" },
  { id: "violet", label: "Violett" },
  { id: "grey", label: "Grau" },
];

type MarksPanelProps = {
  row: WatchlistRow;
  labels: readonly UserLabel[];
  collections: readonly Collection[];
  onLabel: (label: UserLabel) => void;
  onDropLabel: (labelId: string) => void;
  onLabelMembership: (assetId: string, labelIds: readonly string[]) => void;
  onCollectionMembership: (assetId: string, collectionIds: readonly string[]) => void;
};

export function MarksPanel({
  row,
  labels,
  collections,
  onLabel,
  onDropLabel,
  onLabelMembership,
  onCollectionMembership,
}: MarksPanelProps) {
  const [name, setName] = useState("");
  const [color, setColor] = useState<LabelColor>("blue");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState<string | null>(null);
  const assigned = userLabels(row, labels);
  const open = labels.filter((label) => !row.label_ids.includes(label.label_id));

  async function assign(labelIds: readonly string[]) {
    setBusy(true);
    setError("");
    try {
      const saved = await putLabelMembership(row.asset_id, labelIds);
      onLabelMembership(row.asset_id, saved.label_ids);
    } catch (caught) {
      setError(markFailure(caught, "Diesen Namen gibt es schon."));
    } finally {
      setBusy(false);
    }
  }

  async function create() {
    setBusy(true);
    setError("");
    try {
      const created = await postLabel(name, color);
      onLabel(created);
      const saved = await putLabelMembership(row.asset_id, [...row.label_ids, created.label_id]);
      onLabelMembership(row.asset_id, saved.label_ids);
      setName("");
    } catch (caught) {
      setError(markFailure(caught, "Diesen Namen gibt es schon."));
    } finally {
      setBusy(false);
    }
  }

  async function remove(labelId: string) {
    setBusy(true);
    setError("");
    try {
      await deleteLabel(labelId);
      onDropLabel(labelId);
      setConfirm(null);
    } catch (caught) {
      setError(markFailure(caught, "Diesen Namen gibt es schon."));
    } finally {
      setBusy(false);
    }
  }

  async function toggleCollection(collectionId: string, on: boolean) {
    const next = on
      ? [...row.collection_ids, collectionId]
      : row.collection_ids.filter((id) => id !== collectionId);
    setBusy(true);
    setError("");
    try {
      const saved = await putCollectionMembership(row.asset_id, next);
      onCollectionMembership(row.asset_id, saved.collection_ids);
    } catch (caught) {
      setError(markFailure(caught, "Diesen Namen gibt es schon."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="focus-marks">
      <div className="label-s focus-section">Eigene Labels</div>
      <div className="tile-labels">
        {assigned.length === 0 ? <span className="ui-note">Keine eigenen Labels</span> : null}
        {assigned.map((label) => (
          <span key={label.label_id} className={`user-chip color-${label.color}`}>
            {label.name}
            <button
              type="button"
              aria-label={`${label.name} von diesem Titel nehmen`}
              disabled={busy}
              onClick={() => assign(row.label_ids.filter((id) => id !== label.label_id))}
            >
              ×
            </button>
          </span>
        ))}
      </div>
      {open.length > 0 ? (
        <div className="mark-assign">
          {open.map((label) => (
            <button
              key={label.label_id}
              type="button"
              className="ui-btn ui-btn-ghost"
              disabled={busy}
              onClick={() => assign([...row.label_ids, label.label_id])}
            >
              <i className={`mark-dot color-${label.color}`} />
              {label.name} setzen
            </button>
          ))}
        </div>
      ) : null}
      <div className="mark-create">
        <input
          className="ui-input"
          value={name}
          placeholder="Neues Label"
          aria-label="Neues Label"
          maxLength={40}
          onChange={(event) => setName(event.target.value)}
        />
        <div className="mark-colors" role="group" aria-label="Farbe">
          {COLORS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`mark-swatch color-${item.id}${color === item.id ? " on" : ""}`}
              title={item.label}
              aria-label={item.label}
              aria-pressed={color === item.id}
              onClick={() => setColor(item.id)}
            />
          ))}
        </div>
        <button
          type="button"
          className="ui-btn ui-btn-primary"
          disabled={busy || name.trim() === ""}
          onClick={create}
        >
          Anlegen
        </button>
      </div>
      {labels.length > 0 ? (
        <div className="mark-delete">
          {labels.map((label) => (
            <button
              key={label.label_id}
              type="button"
              className="ui-btn ui-btn-ghost"
              disabled={busy}
              onClick={() => (confirm === label.label_id ? remove(label.label_id) : setConfirm(label.label_id))}
            >
              {confirm === label.label_id ? `${label.name} endgültig löschen` : `${label.name} löschen`}
            </button>
          ))}
        </div>
      ) : null}
      <div className="label-s focus-section">Sammlungen</div>
      {collections.length === 0 ? (
        <p className="ui-note">Noch keine Sammlung. Leg eine in der Leiste an.</p>
      ) : (
        <div className="mark-collections">
          {collections.map((collection) => (
            <label key={collection.collection_id}>
              <input
                type="checkbox"
                checked={row.collection_ids.includes(collection.collection_id)}
                disabled={busy}
                onChange={(event) => toggleCollection(collection.collection_id, event.target.checked)}
              />
              {collection.name}
            </label>
          ))}
        </div>
      )}
      {error ? <p className="taxonomy-error">{error}</p> : null}
    </div>
  );
}

export function markFailure(caught: unknown, duplicate: string): string {
  if (!(caught instanceof ApiError) || caught.status !== 422) {
    return "Nicht gespeichert. Die API antwortet nicht.";
  }
  if (caught.message.includes("already exists")) {
    return duplicate;
  }
  if (caught.message.includes("1 to 40")) {
    return "Der Name braucht 1 bis 40 Zeichen.";
  }
  return "Nicht gespeichert.";
}
