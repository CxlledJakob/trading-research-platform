import { Fragment, useState } from "react";

import {
  PAGE_SIZE,
  heatmap,
  pageCount,
  pageOf,
  ranking,
  valueLabel,
  variedNames,
  type HeatCell,
  type VisualPoint,
} from "./optimizerVisual";

export function OptimizerCharts({
  points,
  recommended,
  busy,
  onOpen,
}: {
  points: VisualPoint[];
  recommended: number | null;
  busy: boolean;
  onOpen: (candidate: number) => void;
}) {
  const names = variedNames(points);
  const [axes, setAxes] = useState<string[]>([]);
  const [page, setPage] = useState(1);
  const [picked, setPicked] = useState<number | null>(null);
  const x = names.includes(axes[0] ?? "") ? (axes[0] as string) : (names[0] ?? "");
  const fallback = names.find((name) => name !== x) ?? x;
  const y = names.includes(axes[1] ?? "") && axes[1] !== x ? (axes[1] as string) : fallback;
  const selected = points.find((point) => point.candidate === picked) ?? null;

  if (names.length === 0) {
    return null;
  }

  function choose(axis: "x" | "y", name: string) {
    const nextX = axis === "x" ? name : x;
    let nextY = axis === "y" ? name : y;
    if (nextX === nextY) {
      nextY = names.find((item) => item !== nextX) ?? nextY;
    }
    setAxes([nextX, nextY]);
  }

  return (
    <section className="ui-card ui-panel optimizer-charts">
      <h2>Suchraum</h2>
      {names.length === 1 ? <Ranking name={names[0] as string} points={points} recommended={recommended} onPick={setPicked} /> : null}
      {names.length >= 2 ? (
        <Heatmap
          points={points}
          names={names}
          x={x}
          y={y}
          selectable={names.length > 2}
          recommended={recommended}
          onChoose={choose}
          onPick={setPicked}
        />
      ) : null}
      {names.length > 2
        ? names.map((name) => (
            <Ranking key={name} name={name} points={points} recommended={recommended} onPick={setPicked} />
          ))
        : null}
      {selected ? (
        <p className="optimizer-pick">
          {valuesText(selected.values)} · Score {selected.score.toFixed(4)}
          {selected.valid ? "" : " · ungültig"}
          <button
            type="button"
            disabled={busy || selected.error !== null}
            onClick={() => onOpen(selected.candidate)}
          >
            Als Backtest öffnen
          </button>
        </p>
      ) : null}
      {names.length > 2 ? (
        <CandidateTable
          points={points}
          page={page}
          recommended={recommended}
          busy={busy}
          onPage={setPage}
          onOpen={onOpen}
        />
      ) : null}
    </section>
  );
}

function Ranking({
  name,
  points,
  recommended,
  onPick,
}: {
  name: string;
  points: VisualPoint[];
  recommended: number | null;
  onPick: (candidate: number) => void;
}) {
  return (
    <div className="optimizer-rank">
      <h3>Bester Score je {name}</h3>
      {ranking(points, name).map((row) => (
        <button
          key={row.value}
          type="button"
          className={row.candidate === recommended ? "optimizer-recommended" : undefined}
          disabled={row.candidate === null}
          onClick={() => row.candidate !== null && onPick(row.candidate)}
        >
          <span>{row.label}</span>
          <span className="optimizer-rank-track">
            <span
              className={row.valid ? "optimizer-rank-bar" : "optimizer-rank-bar optimizer-rank-invalid"}
              style={{ width: `${Math.round((row.score ?? 0) * 100)}%` }}
            />
          </span>
          <span>{row.valid ? row.score?.toFixed(2) : "ungültig"}</span>
        </button>
      ))}
    </div>
  );
}

function Heatmap({
  points,
  names,
  x,
  y,
  selectable,
  recommended,
  onChoose,
  onPick,
}: {
  points: VisualPoint[];
  names: string[];
  x: string;
  y: string;
  selectable: boolean;
  recommended: number | null;
  onChoose: (axis: "x" | "y", name: string) => void;
  onPick: (candidate: number) => void;
}) {
  const chart = heatmap(points, x, y);
  return (
    <div className="optimizer-heatmap">
      <h3>Heatmap</h3>
      {selectable ? (
        <div className="optimizer-axes">
          <label>
            Spalten
            <Axis name={x} other={y} names={names} onChange={(name) => onChoose("x", name)} />
          </label>
          <label>
            Zeilen
            <Axis name={y} other={x} names={names} onChange={(name) => onChoose("y", name)} />
          </label>
        </div>
      ) : (
        <p className="builder-note">
          Spalten {x}, Zeilen {y}.
        </p>
      )}
      <div
        className="optimizer-heat"
        style={{ gridTemplateColumns: `auto repeat(${chart.xValues.length}, minmax(2.6rem, 1fr))` }}
      >
        <span />
        {chart.xValues.map((value) => (
          <span key={value} className="optimizer-heat-label">
            {valueLabel(value)}
          </span>
        ))}
        {chart.yValues.map((value, row) => (
          <Fragment key={value}>
            <span className="optimizer-heat-label">{valueLabel(value)}</span>
            {(chart.cells[row] ?? []).map((cell, column) => (
              <HeatButton
                key={`${value}-${chart.xValues[column]}`}
                cell={cell}
                recommended={recommended}
                onPick={onPick}
              />
            ))}
          </Fragment>
        ))}
      </div>
      <p className="builder-note">
        Farbe ist der beste gültige Train-Score, 0 hell und 1 kräftig. Ungültige Zellen sind grau,
        ungetestete bleiben leer.
      </p>
    </div>
  );
}

function Axis({
  name,
  other,
  names,
  onChange,
}: {
  name: string;
  other: string;
  names: string[];
  onChange: (name: string) => void;
}) {
  return (
    <select value={name} onChange={(event) => onChange(event.target.value)}>
      {names.map((item) => (
        <option key={item} value={item} disabled={item === other}>
          {item}
        </option>
      ))}
    </select>
  );
}

function HeatButton({
  cell,
  recommended,
  onPick,
}: {
  cell: HeatCell;
  recommended: number | null;
  onPick: (candidate: number) => void;
}) {
  const marked = cell.candidate !== null && cell.candidate === recommended;
  return (
    <button
      type="button"
      disabled={cell.candidate === null}
      className={marked ? "optimizer-recommended" : undefined}
      style={{ background: cellColor(cell) }}
      title={cell.candidate === null ? "nicht getestet" : `Kandidat ${cell.candidate}`}
      onClick={() => cell.candidate !== null && onPick(cell.candidate)}
    >
      {cell.score === null ? "" : cell.score.toFixed(2)}
    </button>
  );
}

function CandidateTable({
  points,
  page,
  recommended,
  busy,
  onPage,
  onOpen,
}: {
  points: VisualPoint[];
  page: number;
  recommended: number | null;
  busy: boolean;
  onPage: (page: number) => void;
  onOpen: (candidate: number) => void;
}) {
  const pages = pageCount(points.length);
  const current = Math.min(page, pages);
  const rows = pageOf(points, current);
  const start = (current - 1) * PAGE_SIZE;
  return (
    <div className="optimizer-all">
      <h3>Alle Kandidaten</h3>
      <table>
        <thead>
          <tr>
            <th>Rang</th>
            <th>Parameter</th>
            <th>Score</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {rows.map((point, index) => (
            <tr
              key={point.candidate}
              className={
                point.candidate === recommended
                  ? "optimizer-recommended"
                  : point.valid
                    ? undefined
                    : "optimizer-invalid"
              }
            >
              <td>
                {start + index + 1}
                {point.candidate === recommended ? " · Empfohlen" : ""}
              </td>
              <td>{valuesText(point.values)}</td>
              <td>{point.valid ? point.score.toFixed(4) : "ungültig"}</td>
              <td>
                <button
                  type="button"
                  disabled={busy || point.error !== null}
                  onClick={() => onOpen(point.candidate)}
                >
                  Als Backtest öffnen
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {pages > 1 ? (
        <div className="optimizer-actions">
          <button type="button" disabled={current === 1} onClick={() => onPage(current - 1)}>
            Zurück
          </button>
          <span>
            Seite {current} von {pages}
          </span>
          <button type="button" disabled={current === pages} onClick={() => onPage(current + 1)}>
            Weiter
          </button>
        </div>
      ) : null}
    </div>
  );
}

function valuesText(values: VisualPoint["values"]): string {
  return Object.entries(values)
    .map(([name, value]) => `${name} = ${typeof value === "boolean" ? valueLabel(String(value)) : value}`)
    .join(", ");
}

function cellColor(cell: HeatCell): string | undefined {
  if (cell.count === 0 || cell.score === null) {
    return undefined;
  }
  if (!cell.valid) {
    return "var(--line)";
  }
  const mix = Math.round(Math.min(1, Math.max(0, cell.score)) * 100);
  return `color-mix(in srgb, var(--accent) ${mix}%, var(--bg))`;
}
