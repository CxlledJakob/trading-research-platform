import { useEffect, useRef, useState } from "react";

import {
  deleteCollection,
  postCollection,
  putCollection,
  type Collection,
} from "../../services/watchlist";
import {
  applyPreset,
  GROUPINGS,
  presetOf,
  RANGES,
  TILE_FIELDS,
  toggleRange,
  type BoardPrefs,
  type Grouping,
} from "./boardView";
import { markFailure } from "./MarksPanel";

type WatchToolbarProps = {
  prefs: BoardPrefs;
  onPrefs: (next: BoardPrefs) => void;
  query: string;
  onQuery: (next: string) => void;
  showFields: boolean;
  collections: readonly Collection[];
  counts: Readonly<Record<string, number>>;
  onCollection: (collection: Collection) => void;
  onDropCollection: (collectionId: string) => void;
};

export function WatchToolbar({
  prefs,
  onPrefs,
  query,
  onQuery,
  showFields,
  collections,
  counts,
  onCollection,
  onDropCollection,
}: WatchToolbarProps) {
  const preset = presetOf(prefs.range);
  return (
    <div className="ui-card watch-toolbar">
      <label className="watch-search">
        <span aria-hidden="true">⌕</span>
        <input
          type="search"
          value={query}
          placeholder="Symbol oder Name suchen"
          aria-label="Symbol oder Name suchen"
          onChange={(event) => onQuery(event.target.value)}
        />
      </label>
      <CollectionMenu
        prefs={prefs}
        onPrefs={onPrefs}
        collections={collections}
        counts={counts}
        onCollection={onCollection}
        onDropCollection={onDropCollection}
      />
      <label className="watch-field">
        Gruppieren
        <select
          className="ui-input"
          value={prefs.grouping}
          onChange={(event) => onPrefs({ ...prefs, grouping: event.target.value as Grouping })}
        >
          {GROUPINGS.map((grouping) => (
            <option key={grouping.id} value={grouping.id}>
              {grouping.label}
            </option>
          ))}
        </select>
      </label>
      <span className="watch-spacer" />
      <button
        type="button"
        className={`watch-preset${preset === "trade" ? " on" : ""}`}
        title="Kurze Zeiträume für Trades"
        aria-pressed={preset === "trade"}
        onClick={() => onPrefs(applyPreset(prefs, "trade"))}
      >
        Trade
      </button>
      <button
        type="button"
        className={`watch-preset${preset === "invest" ? " on" : ""}`}
        title="Lange Zeiträume für Investments"
        aria-pressed={preset === "invest"}
        onClick={() => onPrefs(applyPreset(prefs, "invest"))}
      >
        Invest
      </button>
      <div className="ui-segmented" role="group" aria-label="Zeitraum">
        {RANGES.filter((range) => prefs.shown.includes(range.id)).map((range) => (
          <button
            key={range.id}
            type="button"
            title={range.label}
            aria-pressed={range.id === prefs.range}
            onClick={() => onPrefs({ ...prefs, range: range.id })}
          >
            {range.short}
          </button>
        ))}
      </div>
      <GearMenu prefs={prefs} onPrefs={onPrefs} showFields={showFields} />
    </div>
  );
}

function GearMenu({
  prefs,
  onPrefs,
  showFields,
}: {
  prefs: BoardPrefs;
  onPrefs: (next: BoardPrefs) => void;
  showFields: boolean;
}) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    function onPointer(event: PointerEvent) {
      if (box.current && !box.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("pointerdown", onPointer);
    return () => document.removeEventListener("pointerdown", onPointer);
  }, [open]);

  return (
    <div className="watch-gear" ref={box}>
      <button
        type="button"
        className="watch-gear-button"
        title="Ansicht einstellen"
        aria-label="Ansicht einstellen"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="12" cy="12" r="3.2" fill="none" stroke="currentColor" strokeWidth="1.8" />
          <path
            d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </svg>
      </button>
      {open ? (
        <div className="ui-card ui-panel-solid watch-pop">
          <h4>Zeiträume in der Leiste</h4>
          {RANGES.map((range) => (
            <label key={range.id}>
              <input
                type="checkbox"
                checked={prefs.shown.includes(range.id)}
                disabled={prefs.shown.length === 1 && prefs.shown.includes(range.id)}
                onChange={(event) => onPrefs(toggleRange(prefs, range.id, event.target.checked))}
              />
              {range.short} · {range.label}
            </label>
          ))}
          {showFields ? (
            <>
              <h4>Felder der Kachel</h4>
              {TILE_FIELDS.map((field) => (
                <label key={field.id}>
                  <input
                    type="checkbox"
                    checked={prefs.fields[field.id]}
                    onChange={(event) =>
                      onPrefs({ ...prefs, fields: { ...prefs.fields, [field.id]: event.target.checked } })
                    }
                  />
                  {field.label}
                </label>
              ))}
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function CollectionMenu({
  prefs,
  onPrefs,
  collections,
  counts,
  onCollection,
  onDropCollection,
}: {
  prefs: BoardPrefs;
  onPrefs: (next: BoardPrefs) => void;
  collections: readonly Collection[];
  counts: Readonly<Record<string, number>>;
  onCollection: (collection: Collection) => void;
  onDropCollection: (collectionId: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [rename, setRename] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const current = collections.find((item) => item.collection_id === prefs.collection) ?? null;

  useEffect(() => {
    if (!open) {
      return;
    }
    function onPointer(event: PointerEvent) {
      if (box.current && !box.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("pointerdown", onPointer);
    return () => document.removeEventListener("pointerdown", onPointer);
  }, [open]);

  useEffect(() => {
    setRename(current?.name ?? "");
    setConfirm(false);
  }, [current?.collection_id, current?.name]);

  async function create() {
    setBusy(true);
    setError("");
    try {
      const created = await postCollection(name);
      onCollection(created);
      onPrefs({ ...prefs, collection: created.collection_id });
      setName("");
    } catch (caught) {
      setError(markFailure(caught, "Diesen Namen gibt es schon."));
    } finally {
      setBusy(false);
    }
  }

  async function saveName() {
    if (current === null) {
      return;
    }
    setBusy(true);
    setError("");
    try {
      onCollection(await putCollection(current.collection_id, rename));
    } catch (caught) {
      setError(markFailure(caught, "Diesen Namen gibt es schon."));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (current === null) {
      return;
    }
    if (!confirm) {
      setConfirm(true);
      return;
    }
    setBusy(true);
    setError("");
    try {
      await deleteCollection(current.collection_id);
      onDropCollection(current.collection_id);
      setConfirm(false);
    } catch (caught) {
      setError(markFailure(caught, "Diesen Namen gibt es schon."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="watch-collection" ref={box}>
      <button
        type="button"
        className="watch-collection-button"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        {current?.name ?? "Alle Titel"}
      </button>
      {open ? (
        <div className="ui-card ui-panel-solid watch-pop watch-pop-start">
          <button
            type="button"
            className={current === null ? "on" : ""}
            aria-pressed={current === null}
            onClick={() => onPrefs({ ...prefs, collection: null })}
          >
            Alle Titel
            <span>{counts.all ?? 0}</span>
          </button>
          {collections.map((collection) => (
            <button
              key={collection.collection_id}
              type="button"
              className={collection.collection_id === prefs.collection ? "on" : ""}
              aria-pressed={collection.collection_id === prefs.collection}
              onClick={() => onPrefs({ ...prefs, collection: collection.collection_id })}
            >
              {collection.name}
              <span>{counts[collection.collection_id] ?? 0}</span>
            </button>
          ))}
          {current === null ? null : (
            <div className="collection-edit">
              <input
                className="ui-input"
                value={rename}
                aria-label="Sammlung umbenennen"
                maxLength={40}
                onChange={(event) => setRename(event.target.value)}
              />
              <button type="button" className="ui-btn ui-btn-ghost" disabled={busy || rename.trim() === ""} onClick={saveName}>
                Umbenennen
              </button>
              <button type="button" className="ui-btn ui-btn-ghost" disabled={busy} onClick={remove}>
                {confirm ? "Endgültig löschen" : "Löschen"}
              </button>
            </div>
          )}
          <h4>Neue Sammlung</h4>
          <div className="collection-edit">
            <input
              className="ui-input"
              value={name}
              placeholder="Name"
              aria-label="Name der neuen Sammlung"
              maxLength={40}
              onChange={(event) => setName(event.target.value)}
            />
            <button type="button" className="ui-btn ui-btn-primary" disabled={busy || name.trim() === ""} onClick={create}>
              Anlegen
            </button>
          </div>
          {error ? <p className="taxonomy-error">{error}</p> : null}
        </div>
      ) : null}
    </div>
  );
}
