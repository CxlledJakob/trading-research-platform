import { Link, useSearchParams } from "react-router-dom";

import { PageHeader } from "../../components/PageHeader";
import { isSymbol, nameBy, stampKey } from "./vaultModel";
import { lineThrough, ORBIT, orbitOf, readingOf } from "./waveModel";
import "./finvault.css";
import "./bahn.css";

export function BahnPage() {
  const [params, setParams] = useSearchParams();
  const symbolParam = params.get("symbol");
  const symbol = isSymbol(symbolParam) ? symbolParam : "ASML";
  const body = orbitOf(symbol) ?? ORBIT[0];
  const file = nameBy(body.symbol);
  const reading = readingOf(body);

  return (
    <section className="bahn-page">
      <PageHeader
        title="Bahn"
        intro="Oben rechts wird gekauft. Unten links ist der Count tot. Der Schweif ist der Weg des Stands, nicht der Kurs."
      />
      <p className="bahn-read">
        {reading.corner}: {file.symbol}. {reading.says}
      </p>
      <p className="vault-kicker">Beispiel. Die Ecken kommen aus Wellenregeln und Ständen.</p>
      <div className="bahn-layout">
        <div className="orbit-stage">
          <svg viewBox="-150 -150 300 300" className="orbit-svg" role="img" aria-label="Phasenfeld der Counts">
            <circle className="orbit-ring" r="108" />
            <circle className="orbit-ring" r="72" />
            <circle className="orbit-ring" r="36" />
            <line className="orbit-axis" x1="-118" x2="118" y1="0" y2="0" />
            <line className="orbit-axis" x1="0" x2="0" y1="-118" y2="118" />
            <text className="quad quad-take" x="62" y="-100" textAnchor="middle">
              Kaufen
            </text>
            <text className="quad" x="-62" y="-100" textAnchor="middle">
              Zuschauen
            </text>
            <text className="quad quad-early" x="62" y="112" textAnchor="middle">
              Zu früh
            </text>
            <text className="quad quad-dead" x="-62" y="112" textAnchor="middle">
              Raus
            </text>
            <text className="axis-label" x="118" y="-6" textAnchor="end">
              Preis ist da
            </text>
            <text className="axis-label" x="-118" y="-6">
              Preis woanders
            </text>
            <text className="axis-label" x="6" y="-116">
              Regeln halten
            </text>
            <text className="axis-label" x="6" y="124">
              Regeln gebrochen
            </text>
            {ORBIT.map((item) => (
              <g key={item.symbol} className={item.symbol === body.symbol ? "body is-on" : "body"}>
                <path className="tail" d={lineThrough(item.tail.map((point) => ({ x: point.x, y: -point.y })))} />
                <g transform={`translate(${item.x} ${-item.y})`} onClick={() => setParams({ symbol: item.symbol })}>
                  <circle className={`dot dot-${stampKey(nameBy(item.symbol).stamp)}`} r={item.symbol === body.symbol ? 9 : 6} />
                  <text className="dot-label" y={-12} textAnchor="middle">
                    {item.symbol}
                  </text>
                </g>
              </g>
            ))}
        </svg>
        <div className="orbit-picks">
          {ORBIT.map((item) => (
            <button
              key={item.symbol}
              type="button"
              className={item.symbol === body.symbol ? "is-on" : undefined}
              onClick={() => setParams({ symbol: item.symbol })}
            >
              {item.symbol}
            </button>
          ))}
        </div>
      </div>
        <aside className="bahn-side">
          <p className={`stamp stamp-${stampKey(file.stamp)}`}>{file.stamp}</p>
          <h2>
            {file.symbol} <span>{file.name}</span>
          </h2>
          <p className="decision-line">{file.decision}</p>
          <p>{body.heading}</p>
          <h3>Wo die Quellen übereinanderliegen</h3>
          {body.bands.length === 0 ? (
            <p className="no-band">Keine Zone, also kein Leuchten. Ohne Preis gibt es nichts, das zusammenfallen könnte.</p>
          ) : (
            <div className="well" aria-hidden="true">
              {body.bands.map((band) => (
                <div
                  key={band.label}
                  className={`band band-${band.sources}`}
                  style={{ top: `${band.top}%`, height: `${band.height}%` }}
                >
                  <span>
                    {band.label}
                    <em>{band.sources}</em>
                  </span>
                </div>
              ))}
            </div>
          )}
          <div className="count-links">
            <Link to={`/welle?symbol=${file.symbol}`}>Count öffnen</Link>
            <Link to={`/waage?sicht=titel&symbol=${file.symbol}`}>Stand lesen</Link>
          </div>
        </aside>
      </div>
      <ul className="orbit-key">
        <li>Rechts: der Preis steht da, wo der Count ihn haben will.</li>
        <li>Oben: die Elliott-Regeln, die sich jetzt prüfen lassen, halten.</li>
        <li>Der Schweif zeigt, aus welcher Ecke der Stand den Titel hergezogen hat.</li>
      </ul>
    </section>
  );
}
