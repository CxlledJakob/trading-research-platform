import { Link, useSearchParams } from "react-router-dom";

import { PageHeader } from "../../components/PageHeader";
import { isSymbol, stampKey } from "./vaultModel";
import {
  along,
  chartOf,
  isWave,
  lineThrough,
  MARKET,
  RIDERS,
  ridersOn,
  SUB,
  subPosition,
  waveIndex,
  WAVES,
  type CountChart,
  type Point,
  type Rider,
  type WaveId,
} from "./waveModel";
import "./finvault.css";
import "./welle.css";

export function WellePage() {
  const [params, setParams] = useSearchParams();
  const waveParam = params.get("wave");
  const symbolParam = params.get("symbol");
  const wave: WaveId | null = isWave(waveParam) ? waveParam : null;
  const symbol = isSymbol(symbolParam) ? symbolParam : null;
  const chart = symbol ? chartOf(symbol) : null;

  function openWave(next: WaveId) {
    setParams({ wave: next });
  }

  function openSymbol(next: string, on?: WaveId) {
    setParams(on ? { wave: on, symbol: next } : { symbol: next });
  }

  return (
    <section className="welle-page">
      <PageHeader
        title="Welle"
        intro="Der Leitcount. Eine Welle öffnet die Titel, die darin stehen. Ein Titel öffnet seine eigene Zählung."
      />
      <p className="vault-kicker">Beispiel. Die Counts sind noch nicht aus den Ständen gerechnet.</p>
      <nav className="crumb" aria-label="Tiefe">
        <button type="button" onClick={() => setParams({})} className={wave || symbol ? undefined : "is-on"}>
          Markt
        </button>
        {wave ? (
          <button type="button" onClick={() => openWave(wave)} className={symbol ? undefined : "is-on"}>
            Welle {wave}
          </button>
        ) : null}
        {symbol ? <span className="is-on">{symbol}</span> : null}
      </nav>

      {chart ? (
        <StockCount chart={chart} />
      ) : symbol ? (
        <EmptyWave title={`${symbol} hat keine Zählung`} hint="Ohne Preis im Stand liegt der Titel nicht auf einer Welle." />
      ) : wave ? (
        <SubStage wave={wave} onSymbol={(next) => openSymbol(next, wave)} />
      ) : (
        <MarketStage onWave={openWave} onSymbol={openSymbol} />
      )}

      <div className="wave-rails">
        <WaveRail label="Impuls" group="impuls" active={wave} onWave={openWave} />
        <WaveRail label="Korrektur danach" group="korrektur" active={wave} onWave={openWave} />
      </div>
    </section>
  );
}

function MarketStage({
  onWave,
  onSymbol,
}: {
  onWave: (wave: WaveId) => void;
  onSymbol: (symbol: string, wave?: WaveId) => void;
}) {
  return (
    <div className="stage">
      <div className="stage-caption">
        <strong>Käufe sitzen am Ende von 2 und 4.</strong>
        <span>Rechts, gestrichelt, die ABC-Korrektur. Sie kommt erst, wenn Welle 5 fertig ist.</span>
      </div>
      <svg viewBox="0 0 1100 520" className="wave-svg" aria-hidden="true">
        <Glow />
        <path className="wave-glow" d={lineThrough(MARKET.slice(0, 6))} pathLength={1} />
        <path className="wave-line draw" d={lineThrough(MARKET.slice(0, 6))} pathLength={1} />
        <path className="wave-next" d={lineThrough(MARKET.slice(5))} />
        {(["2", "4"] as const).map((id) => {
          const index = waveIndex(id);
          const from = MARKET[index - 1];
          const to = MARKET[index];
          return [0.34, 0.67].map((t) => (
            <path key={`${id}-${t}`} className="wave-tick" d={tick(from, to, t)} />
          ));
        })}
        {WAVES.map((item) => {
          const index = waveIndex(item.id);
          return (
            <path
              key={item.id}
              className="wave-hit"
              d={lineThrough([MARKET[index - 1], MARKET[index]])}
              onClick={() => onWave(item.id)}
            >
              <title>{item.title}</title>
            </path>
          );
        })}
        {WAVES.map((item) => {
          const index = waveIndex(item.id);
          const at = MARKET[index];
          const peak = at.y < MARKET[index - 1].y;
          return (
            <text
              key={item.id}
              className={item.group === "korrektur" ? "wave-num is-next" : "wave-num"}
              x={at.x}
              y={peak ? at.y - 18 : at.y + 28}
              textAnchor="middle"
            >
              {item.id}
            </text>
          );
        })}
        {RIDERS.map((rider) => {
          const index = waveIndex(rider.wave);
          const at = along(MARKET[index - 1], MARKET[index], rider.t);
          return (
            <RiderNode key={rider.symbol} rider={rider} at={at} onClick={() => onSymbol(rider.symbol, rider.wave)} />
          );
        })}
      </svg>
      <div className="rider-list">
        {RIDERS.map((rider) => (
          <button key={rider.symbol} type="button" onClick={() => onSymbol(rider.symbol, rider.wave)}>
            <strong className={`stamp stamp-${stampKey(rider.stamp)}`}>{rider.symbol}</strong>
            <span>
              Welle {rider.wave} · {rider.place}
            </span>
          </button>
        ))}
      </div>
      <div className="off-count">
        <button type="button" onClick={() => onSymbol("NVO")}>
          <strong className="stamp stamp-raus">RAUS</strong>
          NVO ist aus dem Count gefallen
        </button>
        <p>CRWD und META haben keine Zählung. Ohne Preis liegen sie nicht auf der Welle.</p>
      </div>
    </div>
  );
}

function WaveRail({
  label,
  group,
  active,
  onWave,
}: {
  label: string;
  group: "impuls" | "korrektur";
  active: WaveId | null;
  onWave: (wave: WaveId) => void;
}) {
  const items = WAVES.filter((item) => item.group === group);
  return (
    <div className={group === "korrektur" ? "wave-rail is-next" : "wave-rail"}>
      <p>{label}</p>
      <div role="group" aria-label={label}>
        {items.map((item) => {
          const count = ridersOn(item.id).length;
          return (
            <button
              key={item.id}
              type="button"
              className={active === item.id ? "is-on" : undefined}
              onClick={() => onWave(item.id)}
            >
              <strong>{item.title}</strong>
              <em>{count === 0 ? "leer" : `${count} Titel`}</em>
              <span>{item.hint}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

function SubStage({ wave, onSymbol }: { wave: WaveId; onSymbol: (symbol: string) => void }) {
  const sub = SUB[wave];
  const riders = ridersOn(wave);
  return (
    <div className="stage">
      <div className="stage-caption">
        <strong>Welle {wave}, eine Ebene tiefer.</strong>
        <span>{sub.kicker}</span>
      </div>
      <svg viewBox="0 0 1000 520" className="wave-svg" aria-hidden="true">
        <Glow />
        <path className="wave-line draw" d={lineThrough(sub.points)} pathLength={1} />
        {sub.legs.map((leg, index) => (
          <text
            key={leg}
            className="wave-num"
            x={(sub.points[index].x + sub.points[index + 1].x) / 2}
            y={(sub.points[index].y + sub.points[index + 1].y) / 2 - 16}
          >
            {leg}
          </text>
        ))}
        {riders.map((rider) => {
          const at = subPosition(rider.symbol, sub.points);
          if (!at) {
            return null;
          }
          return (
            <RiderNode key={rider.symbol} rider={rider} at={at} detail onClick={() => onSymbol(rider.symbol)} />
          );
        })}
      </svg>
      {riders.length > 0 ? (
        <div className="rider-list">
          {riders.map((rider) => (
            <button key={rider.symbol} type="button" onClick={() => onSymbol(rider.symbol)}>
              <strong className={`stamp stamp-${stampKey(rider.stamp)}`}>{rider.symbol}</strong>
              <span>{rider.place}</span>
            </button>
          ))}
        </div>
      ) : (
        <p className="off-count">In dieser Substruktur liegt niemand aus der Liste.</p>
      )}
    </div>
  );
}

function EmptyWave({ wave, title, hint }: { wave?: WaveId; title?: string; hint?: string }) {
  const meta = WAVES.find((item) => item.id === wave);
  return (
    <div className="stage stage-empty">
      <p className="stamp stamp-liegen">Leer</p>
      <h2>{title ?? `Welle ${wave}`}</h2>
      <p>{hint ?? `${meta?.hint} Aus der heißen Liste liegt hier niemand.`}</p>
    </div>
  );
}

function StockCount({ chart }: { chart: CountChart }) {
  const confirmed = chart.points.filter((point) => !point.projected);
  const projected = chart.points.filter((point) => point.projected);
  const bridge = projected.length > 0 ? [confirmed[confirmed.length - 1], ...projected] : [];
  const broken = chart.theory < 20;
  return (
    <div className="count-layout">
      <div className="stage">
        <div className="stage-caption">
          <strong>{chart.symbol}</strong>
          <span>{chart.degree}</span>
        </div>
        <svg viewBox="0 0 860 420" className="wave-svg" role="img" aria-label={`Wellenzählung von ${chart.symbol}`}>
          <Glow />
          {[80, 160, 240, 320].map((y) => (
            <line key={y} className="grid-line" x1="40" x2="820" y1={y} y2={y} />
          ))}
          {chart.fibs.map((fib) => (
            <g key={fib.label}>
              <line className="fib-line" x1="40" x2="820" y1={fib.y} y2={fib.y} />
              <text className="fib-label" x="828" y={fib.y + 4}>
                {fib.label}
              </text>
            </g>
          ))}
          <line className={broken ? "kill-line is-hit" : "kill-line"} x1="40" x2="820" y1={chart.killY} y2={chart.killY} />
          <text className="fib-label" x="828" y={chart.killY + 4}>
            {broken ? "gebrochen" : "Aufgabe"}
          </text>
          <path className="wave-line draw" d={lineThrough(confirmed)} pathLength={1} />
          {bridge.length > 1 ? <path className="wave-plan" d={lineThrough(bridge)} /> : null}
          {chart.points.map((point) => (
            <g key={point.label}>
              <circle className={point.projected ? "pivot is-plan" : "pivot"} cx={point.x} cy={point.y} r="5" />
              <text className="pivot-label" x={point.x + 10} y={point.y - 10}>
                {point.label}
              </text>
            </g>
          ))}
        </svg>
      </div>
      <aside className="count-side">
        <Ring value={chart.theory} broken={broken} />
        <p className="decision-line">{chart.headline}</p>
        <p>{chart.theoryWhy}</p>
        <ul className="rule-list">
          {chart.rules.map((rule) => (
            <li key={rule.name} className={`rule rule-${rule.state}`}>
              <strong>{rule.state}</strong>
              <span>{rule.name}</span>
              <em>{rule.detail}</em>
            </li>
          ))}
        </ul>
        <p className="analyst-line">{chart.analyst}</p>
        <div className="count-links">
          <Link to={`/bahn?symbol=${chart.symbol}`}>Auf der Bahn</Link>
          <Link to={`/waage?sicht=titel&symbol=${chart.symbol}`}>Im Stand</Link>
        </div>
      </aside>
    </div>
  );
}

function RiderNode({
  rider,
  at,
  onClick,
  detail = false,
}: {
  rider: Rider;
  at: Point;
  onClick: () => void;
  detail?: boolean;
}) {
  return (
    <g className={`rider rider-${stampKey(rider.stamp)}`} transform={`translate(${at.x} ${at.y})`} onClick={onClick}>
      <circle r="8" />
      <text className="rider-symbol" textAnchor="middle" y="-14">
        {rider.symbol}
      </text>
      {detail ? (
        <text className="rider-place" textAnchor="middle" y="26">
          {rider.place}
        </text>
      ) : null}
    </g>
  );
}

function Ring({ value, broken }: { value: number; broken: boolean }) {
  const length = 289;
  return (
    <div className="ring">
      <svg viewBox="0 0 120 120" aria-hidden="true">
        <circle className="ring-track" cx="60" cy="60" r="46" />
        <circle
          className={broken ? "ring-value is-broken" : "ring-value"}
          cx="60"
          cy="60"
          r="46"
          strokeDasharray={`${(value / 100) * length} ${length}`}
        />
      </svg>
      <div>
        <strong>{value}</strong>
        <span>Theorie</span>
      </div>
    </div>
  );
}

function tick(from: Point, to: Point, t: number): string {
  const at = along(from, to, t);
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.hypot(dx, dy) || 1;
  const px = (-dy / length) * 8;
  const py = (dx / length) * 8;
  return `M${at.x - px} ${at.y - py}L${at.x + px} ${at.y + py}`;
}

function Glow() {
  return (
    <defs>
      <filter id="wave-glow" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur stdDeviation="4" result="blur" />
        <feMerge>
          <feMergeNode in="blur" />
          <feMergeNode in="SourceGraphic" />
        </feMerge>
      </filter>
    </defs>
  );
}
