import { useEffect, useState } from "react";

import { getWatchlist, type Taxonomy, type WatchlistRow } from "../../services/watchlist";
import { matchesSearch, parsePrefs, type BoardPrefs } from "./boardView";

const STORAGE_KEY = "trp.watchlist";

export type WatchBoard = {
  prefs: BoardPrefs;
  setPrefs: (next: BoardPrefs) => void;
  rows: WatchlistRow[];
  visible: WatchlistRow[];
  loading: boolean;
  message: string;
  query: string;
  setQuery: (next: string) => void;
  focused: WatchlistRow | null;
  toggleFocus: (assetId: string) => void;
  closeFocus: () => void;
  saveTaxonomy: (assetId: string, taxonomy: Taxonomy) => void;
};

export function useWatchBoard(): WatchBoard {
  const [prefs, setPrefsState] = useState<BoardPrefs>(() => parsePrefs(readStored()));
  const [rows, setRows] = useState<WatchlistRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState("");
  const [focus, setFocus] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    getWatchlist(prefs.range)
      .then((loaded) => {
        if (active) {
          setRows(loaded);
          setFailed(false);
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

  const visible = rows.filter((row) => matchesSearch(row, query));
  const message = failed
    ? "Die API antwortet nicht."
    : loading && rows.length === 0
      ? "Watchlist wird geladen."
      : rows.length === 0
        ? "Keine Assets gespeichert."
        : visible.length === 0
          ? `Keine Treffer für „${query.trim()}“.`
          : "";

  return {
    prefs,
    setPrefs,
    rows,
    visible,
    loading,
    message,
    query,
    setQuery,
    focused: rows.find((row) => row.asset_id === focus) ?? null,
    toggleFocus: (assetId) => setFocus((current) => (current === assetId ? null : assetId)),
    closeFocus: () => setFocus(null),
    saveTaxonomy,
  };
}

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}
