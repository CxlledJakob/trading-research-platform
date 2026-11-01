import { useEffect, useState } from "react";

import {
  getWatchlist,
  type Collection,
  type Taxonomy,
  type UserLabel,
  type WatchlistRow,
} from "../../services/watchlist";
import { matchesSearch, parsePrefs, type BoardPrefs } from "./boardView";

const STORAGE_KEY = "trp.watchlist";

export type WatchBoard = {
  prefs: BoardPrefs;
  setPrefs: (next: BoardPrefs) => void;
  rows: WatchlistRow[];
  visible: WatchlistRow[];
  labels: UserLabel[];
  collections: Collection[];
  loading: boolean;
  message: string;
  query: string;
  setQuery: (next: string) => void;
  focused: WatchlistRow | null;
  toggleFocus: (assetId: string) => void;
  closeFocus: () => void;
  saveTaxonomy: (assetId: string, taxonomy: Taxonomy) => void;
  saveLabel: (label: UserLabel) => void;
  dropLabel: (labelId: string) => void;
  saveLabelMembership: (assetId: string, labelIds: readonly string[]) => void;
  saveCollection: (collection: Collection) => void;
  dropCollection: (collectionId: string) => void;
  saveCollectionMembership: (assetId: string, collectionIds: readonly string[]) => void;
};

export function useWatchBoard(): WatchBoard {
  const [prefs, setPrefsState] = useState<BoardPrefs>(() => parsePrefs(readStored()));
  const [rows, setRows] = useState<WatchlistRow[]>([]);
  const [labels, setLabels] = useState<UserLabel[]>([]);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState("");
  const [focus, setFocus] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    getWatchlist(prefs.range)
      .then((loaded) => {
        if (!active) {
          return;
        }
        setRows(loaded.items);
        setLabels(loaded.labels);
        setCollections(loaded.collections);
        setFailed(false);
        if (
          prefs.collection !== null &&
          !loaded.collections.some((item) => item.collection_id === prefs.collection)
        ) {
          setPrefs({ ...prefs, collection: null });
        }
      })
      .catch(() => {
        if (active) {
          setFailed(true);
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, [prefs.range]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setFocus(null);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function setPrefs(next: BoardPrefs) {
    setPrefsState(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // The choice still applies for this visit when storage is blocked.
    }
  }

  function saveTaxonomy(assetId: string, taxonomy: Taxonomy) {
    setRows((current) =>
      current.map((row) => (row.asset_id === assetId ? { ...row, ...taxonomy } : row)),
    );
  }

  function saveLabel(label: UserLabel) {
    setLabels((current) =>
      current.some((item) => item.label_id === label.label_id)
        ? current.map((item) => (item.label_id === label.label_id ? label : item))
        : [...current, label],
    );
  }

  function dropLabel(labelId: string) {
    setLabels((current) => current.filter((item) => item.label_id !== labelId));
    setRows((current) =>
      current.map((row) => ({
        ...row,
        label_ids: row.label_ids.filter((id) => id !== labelId),
      })),
    );
  }

  function saveLabelMembership(assetId: string, labelIds: readonly string[]) {
    setRows((current) =>
      current.map((row) => (row.asset_id === assetId ? { ...row, label_ids: [...labelIds] } : row)),
    );
  }

  function saveCollection(collection: Collection) {
    setCollections((current) =>
      current.some((item) => item.collection_id === collection.collection_id)
        ? current.map((item) =>
            item.collection_id === collection.collection_id ? collection : item,
          )
        : [...current, collection],
    );
  }

  function dropCollection(collectionId: string) {
    setCollections((current) => current.filter((item) => item.collection_id !== collectionId));
    setRows((current) =>
      current.map((row) => ({
        ...row,
        collection_ids: row.collection_ids.filter((id) => id !== collectionId),
      })),
    );
    if (prefs.collection === collectionId) {
      setPrefs({ ...prefs, collection: null });
    }
  }

  function saveCollectionMembership(assetId: string, collectionIds: readonly string[]) {
    setRows((current) =>
      current.map((row) =>
        row.asset_id === assetId ? { ...row, collection_ids: [...collectionIds] } : row,
      ),
    );
  }

  const inCollection =
    prefs.collection === null
      ? rows
      : rows.filter((row) => row.collection_ids.includes(prefs.collection ?? ""));
  const visible = inCollection.filter((row) => matchesSearch(row, query));
  const message = failed
    ? "Die API antwortet nicht."
    : loading && rows.length === 0
      ? "Watchlist wird geladen."
      : rows.length === 0
        ? "Keine Assets gespeichert."
        : inCollection.length === 0
          ? "Diese Sammlung ist leer."
          : visible.length === 0
            ? `Keine Treffer für „${query.trim()}“.`
            : "";

  return {
    prefs,
    setPrefs,
    rows,
    visible,
    labels,
    collections,
    loading,
    message,
    query,
    setQuery,
    focused: rows.find((row) => row.asset_id === focus) ?? null,
    toggleFocus: (assetId) => setFocus((current) => (current === assetId ? null : assetId)),
    closeFocus: () => setFocus(null),
    saveTaxonomy,
    saveLabel,
    dropLabel,
    saveLabelMembership,
    saveCollection,
    dropCollection,
    saveCollectionMembership,
  };
}

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}
