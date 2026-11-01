import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { PageHeader } from "../../components/PageHeader";
import { getWatchlist, type WatchlistRow } from "../../services/watchlist";
import "./watchlist.css";
import {
  changeDirection,
  formatChange,
  formatMoney,
  formatRounded,
  formatSide,
  formatTrend,
  rsiPosition,
  sideDirection,
  trendDirection,
} from "./watchlistView";

type SortKey =
  | "symbol"
  | "price"
  | "change"
  | "percent"
  | "sma50"
  | "sma100"
  | "sma200"
  | "rsi"
  | "macd";

export function WatchlistPage() {
  const [rows, setRows] = useState<WatchlistRow[]>([]);
  const [message, setMessage] = useState("Watchlist wird geladen.");
  const [sortKey, setSortKey] = useState<SortKey>("symbol");
  const [sortAscending, setSortAscending] = useState(true);

  useEffect(() => {
    let active = true;
    getWatchlist()
      .then((loaded) => {
        if (!active) {
          return;
        }
        setRows(loaded);
        setMessage(loaded.length === 0 ? "Keine Assets gespeichert." : "");
      })
      .catch(() => {
        if (active) {
          setRows([]);
          setMessage("Die API antwortet nicht.");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const ordered = [...rows].sort((left, right) => {
    const result = compareRows(left, right, sortKey);
    return sortAscending ? result : -result;
  });

  function sortBy(key: SortKey) {
    if (key === sortKey) {
      setSortAscending((current) => !current);
      return;
    }
    setSortKey(key);
    setSortAscending(key === "symbol");
  }

  return (
    <section className="page watchlist-page">
      <PageHeader
        title="Watchlist"
        intro="Alle gespeicherten Titel mit Kurs, Tagesänderung, Trend und RSI."
      />
      {message ? <p className="watchlist-message">{message}</p> : null}
      {rows.length > 0 ? (
        <div className="ui-card ui-panel-solid watchlist-scroll">
          <table className="watchlist-table">
            <thead>
              <tr>
                <SortHeader label="Symbol" sortKey="symbol" active={sortKey} ascending={sortAscending} onSort={sortBy} />
                <SortHeader label="Kurs" sortKey="price" active={sortKey} ascending={sortAscending} onSort={sortBy} align="right" />
                <SortHeader label="Änd." sortKey="change" active={sortKey} ascending={sortAscending} onSort={sortBy} align="right" />
                <SortHeader label="%" sortKey="percent" active={sortKey} ascending={sortAscending} onSort={sortBy} align="right" />
                <SortHeader label="SMA 50" sortKey="sma50" active={sortKey} ascending={sortAscending} onSort={sortBy} align="right" />
                <SortHeader label="SMA 100" sortKey="sma100" active={sortKey} ascending={sortAscending} onSort={sortBy} align="right" />
                <SortHeader label="SMA 200" sortKey="sma200" active={sortKey} ascending={sortAscending} onSort={sortBy} align="right" />
                <th>Trend</th>
                <SortHeader label="RSI" sortKey="rsi" active={sortKey} ascending={sortAscending} onSort={sortBy} align="right" />
                <SortHeader label="MACD" sortKey="macd" active={sortKey} ascending={sortAscending} onSort={sortBy} align="right" />
              </tr>
            </thead>
            <tbody>
              {ordered.map((row) => (
                <WatchRow key={row.asset_id} row={row} />
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}

function WatchRow({ row }: { row: WatchlistRow }) {
  const move = changeDirection(row.daily_change_amount);
  const macdMove = changeDirection(row.macd_histogram);
  return (
    <tr>
      <td className="symbol-col">
        <Link to={`/chart?asset=${encodeURIComponent(row.asset_id)}`}>
          <span className="ticker">{row.symbol}</span>
          <span className="asset-name">{row.name}</span>
        </Link>
      </td>
      <td className="num">{formatMoney(row.price, row.currency)}</td>
      <td className={`num move-${move}`}>
        <span className="move-value">
          <Arrow direction={row.daily_change_amount === null ? null : move} />
          {formatMoney(unsigned(row.daily_change_amount), row.currency)}
        </span>
      </td>
      <td className={`num move-${move}`}>{formatChange(row.daily_change)}</td>
      <td className="num">{formatMoney(row.sma_50, row.currency)}</td>
      <td className="num">{formatMoney(row.sma_100, row.currency)}</td>
      <td className="num">
        <span className="move-value" title={sideTitle(row.versus_sma_200)}>
          {formatMoney(row.sma_200, row.currency)}
          <Arrow direction={sideDirection(row.versus_sma_200)} />
        </span>
      </td>
      <td className="trend" aria-label={`Trend ${formatTrend(row.trend)}`}>
        <Arrow direction={trendDirection(row.trend)} />
      </td>
      <td className="num">
        <RsiMeter value={row.rsi} />
      </td>
      <td className={`num move-${macdMove}`} title="MACD-Histogramm bestimmt die Farbe">
        {formatMoney(row.macd, row.currency)}
      </td>
    </tr>
  );
}

function SortHeader({
  label,
  sortKey,
  active,
  ascending,
  onSort,
  align = "left",
}: {
  label: string;
  sortKey: SortKey;
  active: SortKey;
  ascending: boolean;
  onSort: (key: SortKey) => void;
  align?: "left" | "right";
}) {
  const mark = active === sortKey ? (ascending ? " ↑" : " ↓") : "";
  return (
    <th className={align === "right" ? "num" : undefined}>
      <button type="button" className="sort-button" onClick={() => onSort(sortKey)}>
        {label}
        {mark}
      </button>
    </th>
  );
}

function RsiMeter({ value }: { value: string | null }) {
  const position = rsiPosition(value);
  const zone = position === null ? "mid" : position >= 70 ? "high" : position <= 30 ? "low" : "mid";
  return (
    <span className="rsi" title="RSI 14">
      <span className="rsi-track" aria-hidden="true">
        {position === null ? null : (
          <span className={`rsi-mark rsi-${zone}`} style={{ left: `${position}%` }} />
        )}
      </span>
      <span>{formatRounded(value, 0)}</span>
    </span>
  );
}

function Arrow({ direction }: { direction: "up" | "down" | "flat" | null }) {
  if (direction === null) {
    return null;
  }
  if (direction === "flat") {
    return (
      <span className="arrow arrow-flat" aria-hidden="true">
        <span />
      </span>
    );
  }
  return (
    <svg className={`arrow arrow-${direction}`} viewBox="0 0 12 12" aria-hidden="true">
      <path d={direction === "up" ? "M6 1.5 L11 9.5 H1 Z" : "M6 10.5 L1 2.5 H11 Z"} />
    </svg>
  );
}

function unsigned(value: string | null): string | null {
  if (value === null) {
    return null;
  }
  return value.startsWith("-") ? value.slice(1) : value;
}

function sideTitle(value: string | null): string {
  const side = formatSide(value);
  return side === "—" ? "SMA 200" : `Kurs ${side} SMA 200`;
}

function compareRows(left: WatchlistRow, right: WatchlistRow, key: SortKey): number {
  if (key === "symbol") {
    return left.symbol.localeCompare(right.symbol, "de");
  }
  const leftValue = numberOf(left, key);
  const rightValue = numberOf(right, key);
  if (leftValue === null && rightValue === null) {
    return 0;
  }
  if (leftValue === null) {
    return 1;
  }
  if (rightValue === null) {
    return -1;
  }
  return leftValue - rightValue;
}

function numberOf(row: WatchlistRow, key: SortKey): number | null {
  const value =
    key === "price"
      ? row.price
      : key === "change"
        ? row.daily_change_amount
        : key === "percent"
          ? row.daily_change
          : key === "sma50"
            ? row.sma_50
            : key === "sma100"
              ? row.sma_100
              : key === "sma200"
                ? row.sma_200
                : key === "rsi"
                  ? row.rsi
                  : row.macd;
  if (value === null || !/^-?\d+(\.\d+)?$/.test(value)) {
    return null;
  }
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}
