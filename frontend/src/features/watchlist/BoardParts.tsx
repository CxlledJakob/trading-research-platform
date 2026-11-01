import { useId, type KeyboardEvent } from "react";

import type { UserLabel, WatchlistRow } from "../../services/watchlist";
import {
  autoLabel,
  averageChange,
  formatPercent,
  heatStyle,
  PERFORMANCE,
  ratioOf,
  rangeInfo,
  sparkGeometry,
  userLabels,
  type BoardPrefs,
  type RowGroup,
} from "./boardView";
import { formatMoney, formatRounded, rsiPosition } from "./watchlistView";

type SparklineProps = {
  closes: readonly string[];
  width: number;
  height: number;
  color?: string;
  fill?: number;
  stroke?: number;
  base?: boolean;
};

export function Sparkline({ closes, width, height, color, fill = 0.28, stroke = 1.6, base = false }: SparklineProps) {
  const gradient = `spark-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const shape = sparkGeometry(closes, width, height);
  if (shape === null) {
    return <div className="spark-empty" style={{ height }} aria-hidden="true" />;
  }
  const tone = color ?? (shape.rising ? "var(--up)" : "var(--down)");
  return (
    <svg
      className="spark"
      viewBox={`0 0 ${width} ${height}`}
      height={height}
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={gradient} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor={tone} stopOpacity={fill} />
          <stop offset="1" stopColor={tone} stopOpacity={0} />
        </linearGradient>
      </defs>
      {base ? (
        <line
          className="spark-base"
          x1="0"
          x2={width}
          y1={shape.baseY}
          y2={shape.baseY}
          vectorEffect="non-scaling-stroke"
        />
      ) : null}
      <path d={shape.area} fill={`url(#${gradient})`} />
      <path
        d={shape.line}
        fill="none"
        stroke={tone}
        strokeWidth={stroke}
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

export function UserChip({ label }: { label: UserLabel }) {
  return <span className={`user-chip color-${label.color}`}>{label.name}</span>;
}

export function LabelChip({ code }: { code: string }) {
  const label = autoLabel(code);
  return <span className={`watch-chip tone-${label.tone}`}>{label.text}</span>;
}

export function RsiBar({ value }: { value: string | null }) {
  const position = rsiPosition(value);
  return (
    <div className="rsi-bar" title={`RSI 14: ${formatRounded(value, 0)}`}>
      {position === null ? null : <i style={{ left: `${position}%` }} />}
    </div>
  );
}

export function GroupHead({ group, prefs }: { group: RowGroup; prefs: BoardPrefs }) {
  const average = averageChange(group.rows);
  return (
    <div className="group-head">
      <h2>{group.label}</h2>
      <span className="group-meta">
        {group.rows.length} Titel
        {average === null ? null : (
          <>
            {" · Ø "}
            <span className={average >= 0 ? "tone-up" : "tone-down"}>{formatPercent(average)}</span>
            {` in ${rangeInfo(prefs.range).short}`}
          </>
        )}
      </span>
    </div>
  );
}

type PickProps = {
  row: WatchlistRow;
  on: boolean;
  onPick: (assetId: string) => void;
};

function pickHandlers({ row, on, onPick }: PickProps) {
  return {
    role: "button",
    tabIndex: 0,
    "aria-pressed": on,
    "aria-label": `${row.symbol} ${row.name}`,
    onClick: () => onPick(row.asset_id),
    onKeyDown: (event: KeyboardEvent) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        onPick(row.asset_id);
      }
    },
  } as const;
}

export function WatchTile(props: PickProps & { prefs: BoardPrefs; labels: readonly UserLabel[] }) {
  const { row, on, prefs, labels } = props;
  const own = userLabels(row, labels);
  const change = row.spark?.change ?? null;
  const distance = ratioOf(row.distance_sma_200);
  return (
    <article className={`ui-card watch-tile${on ? " on" : ""}`} {...pickHandlers(props)}>
      <div className="tile-top">
        <div className="tile-title">
          <div className="tile-symbol">{row.symbol}</div>
          <div className="tile-name">{row.name}</div>
        </div>
        <div className="tile-quote">
          <div className="tile-price">{formatMoney(row.price, row.currency)}</div>
          <div>
            <span className="heat-chip" style={heatStyle(change)}>
              {formatPercent(change)}
            </span>{" "}
            <span className="tile-range">{rangeInfo(prefs.range).short}</span>
          </div>
        </div>
      </div>
      {prefs.fields.spark ? <Sparkline closes={row.spark?.closes ?? []} width={240} height={54} /> : null}
      {prefs.fields.performance ? (
        <div className="perf-strip">
          {PERFORMANCE.map((period) => (
            <div key={period.id} style={heatStyle(row.performance[period.id])}>
              <small>{period.short}</small>
              {formatPercent(row.performance[period.id], 0)}
            </div>
          ))}
        </div>
      ) : null}
      {prefs.fields.technik ? (
        <div className="tile-tech">
          <div>
            <span className="label-s">RSI {formatRounded(row.rsi, 0)}</span>
            <RsiBar value={row.rsi} />
          </div>
          <div className="num">
            <span className="label-s">zu SMA 200</span>
            <b className={distance === null ? undefined : distance >= 0 ? "tone-up" : "tone-down"}>
              {formatPercent(row.distance_sma_200)}
            </b>
          </div>
        </div>
      ) : null}
      {prefs.fields.labels ? (
        <div className="tile-labels">
          {own.map((label) => (
            <UserChip key={label.label_id} label={label} />
          ))}
          {row.labels.slice(0, 3).map((code) => (
            <LabelChip key={code} code={code} />
          ))}
        </div>
      ) : null}
    </article>
  );
}

export function HeatTile(props: PickProps & { labels: readonly UserLabel[] }) {
  const { row, on, labels } = props;
  const change = row.spark?.change ?? null;
  const own = userLabels(row, labels);
  return (
    <div className={`heat-tile${on ? " on" : ""}`} style={heatStyle(change, 0.15)} {...pickHandlers(props)}>
      <div>
        <div className="heat-symbol">{row.symbol}</div>
        <div className="heat-pct">{formatPercent(change)}</div>
        {own.length === 0 ? null : (
          <div className="heat-dots">
            {own.map((label) => (
              <i key={label.label_id} className={`color-${label.color}`} title={label.name} />
            ))}
          </div>
        )}
      </div>
      <Sparkline
        closes={row.spark?.closes ?? []}
        width={110}
        height={26}
        color="currentColor"
        fill={0.18}
        stroke={1.3}
      />
    </div>
  );
}
