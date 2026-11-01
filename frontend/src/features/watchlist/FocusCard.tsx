import { useEffect, useId, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { ApiError } from "../../services/client";
import {
  putTaxonomy,
  type Collection,
  type Taxonomy,
  type UserLabel,
  type WatchlistRow,
} from "../../services/watchlist";
import { LabelChip, RsiBar, Sparkline } from "./BoardParts";
import { MarksPanel } from "./MarksPanel";
import {
  countryLabel,
  formatPercent,
  heatStyle,
  PERFORMANCE,
  ratioOf,
  rangeInfo,
  typeLabel,
  type BoardPrefs,
} from "./boardView";
import { changeDirection, formatMoney, formatRounded, formatTrend, trendDirection } from "./watchlistView";

type FocusCardProps = {
  row: WatchlistRow;
  rows: readonly WatchlistRow[];
  prefs: BoardPrefs;
  onClose: () => void;
  onTaxonomy: (assetId: string, taxonomy: Taxonomy) => void;
  labels: readonly UserLabel[];
  collections: readonly Collection[];
  onLabel: (label: UserLabel) => void;
  onDropLabel: (labelId: string) => void;
  onLabelMembership: (assetId: string, labelIds: readonly string[]) => void;
  onCollectionMembership: (assetId: string, collectionIds: readonly string[]) => void;
};

const TAXONOMY_FIELDS: readonly { id: keyof Taxonomy; label: string; hint: string }[] = [
  { id: "country", label: "Land", hint: "Zwei Buchstaben, z. B. DE" },
  { id: "exchange", label: "Börse", hint: "z. B. XETRA" },
  { id: "sector", label: "Sektor", hint: "z. B. Industrie" },
  { id: "industry", label: "Branche", hint: "z. B. Maschinenbau" },
];

export function FocusCard({
  row,
  rows,
  prefs,
  onClose,
  onTaxonomy,
  labels,
  collections,
  onLabel,
  onDropLabel,
  onLabelMembership,
  onCollectionMembership,
}: FocusCardProps) {
  const spark = row.spark;
  const change = spark?.change ?? null;
  const move = changeDirection(row.daily_change);
  const range = rangeInfo(prefs.range);
  const source = spark === null ? "" : spark.timeframe === "4h" ? " · 4H-Kerzen" : " · Daily";
  const where = [
    typeLabel(row.asset_type),
    row.country === null ? null : countryLabel(row.country),
    row.sector,
  ].filter((part, index, all): part is string => part !== null && all.indexOf(part) === index);

  return (
    <aside className="ui-card ui-panel-solid focus-card" aria-label={`Fokus ${row.symbol}`}>
      <button type="button" className="ui-btn ui-btn-ghost focus-close" title="Auswahl aufheben" aria-label="Auswahl aufheben" onClick={onClose}>
        ✕
      </button>
      <div className="focus-head">
        <div>
          <div className="label-s">{where.join(" · ")}</div>
          <div className="focus-title">
            {row.symbol} <span>{row.name}</span>
          </div>
        </div>
        <div className="num">
          <div className="focus-price">{formatMoney(row.price, row.currency)}</div>
          <div className={`tone-${move === "flat" ? "flat" : move}`}>
            {move === "up" ? "▲ " : move === "down" ? "▼ " : ""}
            {formatMoney(unsigned(row.daily_change_amount), row.currency)} · {formatPercent(row.daily_change, 2)}
          </div>
        </div>
      </div>
      <div className="focus-chart">
        <Sparkline closes={spark?.closes ?? []} width={600} height={170} base fill={0.32} stroke={2} />
      </div>
      <div className="focus-chart-meta">
        <span>
          {range.label}
          {source}
        </span>
        <span className="heat-chip" style={heatStyle(change)}>
          {formatPercent(change)}
        </span>
      </div>
      <div className="focus-kpis">
        <Kpi label="SMA 50">{formatMoney(row.sma_50, row.currency)}</Kpi>
        <Kpi label="SMA 100">{formatMoney(row.sma_100, row.currency)}</Kpi>
        <Kpi label="SMA 200">{formatMoney(row.sma_200, row.currency)}</Kpi>
        <Kpi label="RSI 14">
          {formatRounded(row.rsi, 0)}
          <RsiBar value={row.rsi} />
        </Kpi>
        <Kpi label="MACD">
          <span className={`tone-${changeDirection(row.macd_histogram)}`} title="MACD-Histogramm bestimmt die Farbe">
            {formatRounded(row.macd, 2)}
          </span>
        </Kpi>
        <Kpi label="Trend">
          <TrendMark trend={row.trend} />
        </Kpi>
      </div>
      <div className="label-s">Performance</div>
      <div className="focus-bars">
        {PERFORMANCE.map((period) => (
          <PerformanceBar key={period.id} label={period.short} value={row.performance[period.id]} />
        ))}
      </div>
      <div className="label-s focus-section">Auto-Labels</div>
      <div className="tile-labels">
        {row.labels.length === 0 ? <span className="ui-note">Keine Auto-Labels</span> : null}
        {row.labels.map((code) => (
          <LabelChip key={code} code={code} />
        ))}
      </div>
      <MarksPanel
        key={row.asset_id}
        row={row}
        labels={labels}
        collections={collections}
        onLabel={onLabel}
        onDropLabel={onDropLabel}
        onLabelMembership={onLabelMembership}
        onCollectionMembership={onCollectionMembership}
      />
      <TaxonomyPanel key={`${row.asset_id}-taxonomy`} row={row} rows={rows} onSaved={onTaxonomy} />
      <div className="focus-actions">
        <Link className="ui-btn ui-btn-primary" to={`/chart?asset=${encodeURIComponent(row.asset_id)}`}>
          Im Chart öffnen
        </Link>
      </div>
    </aside>
  );
}

function Kpi({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <span className="label-s">{label}</span>
      <b>{children}</b>
    </div>
  );
}

function TrendMark({ trend }: { trend: string | null }) {
  const direction = trendDirection(trend);
  if (direction === null) {
    return <span className="tone-flat">—</span>;
  }
  const mark = direction === "up" ? "▲" : direction === "down" ? "▼" : "▬";
  return (
    <span className={`tone-${direction}`}>
      {mark} {formatTrend(trend).toLowerCase()}
    </span>
  );
}

function PerformanceBar({ label, value }: { label: string; value: string | null }) {
  const ratio = ratioOf(value);
  const width = ratio === null ? 0 : Math.min(Math.abs(ratio) / 0.6, 1) * 50;
  const rising = ratio !== null && ratio >= 0;
  return (
    <div>
      <span className="label-s">{label}</span>
      <span className="focus-track">
        {ratio === null ? null : (
          <span
            className={rising ? "rising" : "falling"}
            style={rising ? { left: "50%", width: `${width}%` } : { right: "50%", width: `${width}%` }}
          />
        )}
      </span>
      <span className={`num ${ratio === null ? "tone-flat" : rising ? "tone-up" : "tone-down"}`}>
        {formatPercent(value)}
      </span>
    </div>
  );
}

function TaxonomyPanel({
  row,
  rows,
  onSaved,
}: {
  row: WatchlistRow;
  rows: readonly WatchlistRow[];
  onSaved: (assetId: string, taxonomy: Taxonomy) => void;
}) {
  const listId = useId();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Taxonomy>(() => taxonomyOf(row));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!editing) {
      setDraft(taxonomyOf(row));
    }
  }, [editing, row]);

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const saved = await putTaxonomy(row.asset_id, draft);
      onSaved(row.asset_id, taxonomyOf(saved));
      setEditing(false);
    } catch (caught) {
      setError(
        caught instanceof ApiError && caught.status === 422
          ? "Nicht gespeichert. Das Land braucht zwei Buchstaben, zum Beispiel DE."
          : "Nicht gespeichert. Die API antwortet nicht.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="focus-taxonomy">
      <div className="focus-taxonomy-head">
        <span className="label-s">Klassifizierung</span>
        {editing ? null : (
          <button type="button" className="ui-btn ui-btn-ghost" onClick={() => setEditing(true)}>
            Bearbeiten
          </button>
        )}
      </div>
      {editing ? (
        <form className="taxonomy-form" onSubmit={save}>
          {TAXONOMY_FIELDS.map((field) => (
            <label key={field.id}>
              <span className="label-s">{field.label}</span>
              <input
                className="ui-input"
                value={draft[field.id] ?? ""}
                placeholder={field.hint}
                list={`${listId}-${field.id}`}
                onChange={(event) => setDraft({ ...draft, [field.id]: event.target.value })}
              />
              <datalist id={`${listId}-${field.id}`}>
                {suggestions(rows, field.id).map((value) => (
                  <option key={value} value={value} />
                ))}
              </datalist>
            </label>
          ))}
          {error ? <p className="taxonomy-error">{error}</p> : null}
          <div className="taxonomy-buttons">
            <button type="submit" className="ui-btn ui-btn-primary" disabled={busy}>
              Speichern
            </button>
            <button
              type="button"
              className="ui-btn ui-btn-ghost"
              disabled={busy}
              onClick={() => {
                setEditing(false);
                setError("");
              }}
            >
              Abbrechen
            </button>
          </div>
        </form>
      ) : (
        <dl className="taxonomy-list">
          {TAXONOMY_FIELDS.map((field) => (
            <div key={field.id}>
              <dt>{field.label}</dt>
              <dd>{row[field.id] ?? "—"}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

function taxonomyOf(source: Taxonomy): Taxonomy {
  return {
    country: source.country,
    exchange: source.exchange,
    sector: source.sector,
    industry: source.industry,
  };
}

function suggestions(rows: readonly WatchlistRow[], field: keyof Taxonomy): string[] {
  const values = new Set<string>();
  for (const row of rows) {
    const value = row[field];
    if (value) {
      values.add(value);
    }
  }
  return [...values].sort((left, right) => left.localeCompare(right, "de"));
}

function unsigned(value: string | null): string | null {
  if (value === null) {
    return null;
  }
  return value.startsWith("-") ? value.slice(1) : value;
}
