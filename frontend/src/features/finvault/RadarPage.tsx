import { useState } from "react";
import { Link } from "react-router-dom";

import { PageHeader } from "../../components/PageHeader";
import { FileSheet } from "./FileSheet";
import { bench, DELTA_LABEL, heroes, QUIET_COUNT, stampKey, type NameFile } from "./vaultModel";
import "./finvault.css";

export function RadarPage() {
  const [open, setOpen] = useState<string | null>(null);
  const lead = heroes();
  const rest = bench();

  return (
    <section className="vault-page">
      <PageHeader
        title="Radar"
        intro="Nur was diese Woche eine Entscheidung ist. Alles andere bleibt in der Watchlist."
      />
      <p className="vault-kicker">Beispiel. Die Stände sind noch nicht aus dem Vault gelesen.</p>
      <h2 className="radar-scream">
        <span className="stamp stamp-raus">NVO raus.</span>
        <span className="stamp stamp-rein">NVDA diese Woche rein.</span>
      </h2>
      <div className="decision-hero">
        {lead.map((file) => (
          <Hero key={file.symbol} file={file} open={open === file.symbol} onToggle={() => setOpen(open === file.symbol ? null : file.symbol)} />
        ))}
      </div>
      <div className="bench">
        <div className="bench-head">
          <span>Entscheidung</span>
          <span>Titel</span>
          <span>Was sich am Stand geändert hat</span>
          <span>Wann es zählt</span>
        </div>
        {rest.map((file) => {
          const expanded = open === file.symbol;
          return (
            <div key={file.symbol} className={`bench-item verdict-${stampKey(file.stamp)}`}>
              <button
                type="button"
                className="bench-row"
                aria-expanded={expanded}
                onClick={() => setOpen(expanded ? null : file.symbol)}
              >
                <strong className={`stamp stamp-${stampKey(file.stamp)}`}>{file.stamp}</strong>
                <span className="bench-name">
                  <b>{file.symbol}</b>
                  {file.name}
                </span>
                <span className="bench-delta">
                  <em className={`delta delta-${file.deltaKind}`}>{DELTA_LABEL[file.deltaKind]}</em>
                  {file.delta}
                </span>
                <span className="bench-when">{file.trigger}</span>
              </button>
              {expanded ? (
                <div className="bench-open">
                  <p className="decision-line">{file.decision}</p>
                  <p className="kill-line">Aufgabe: {file.kill}</p>
                  <FileSheet file={file} />
                  <Link className="text-link" to={`/waage?sicht=titel&symbol=${file.symbol}`}>
                    In der Waage gegen die Bücher lesen
                  </Link>
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
      <p className="quiet-line">
        {QUIET_COUNT} weitere Stände haben weder eine Zone in Reichweite noch eine Änderung.
        <Link to="/watchlist"> Ganze Watchlist</Link>
      </p>
    </section>
  );
}

function Hero({ file, open, onToggle }: { file: NameFile; open: boolean; onToggle: () => void }) {
  return (
    <article className={`hero verdict-${stampKey(file.stamp)}`}>
      <p className={`stamp stamp-${stampKey(file.stamp)}`}>{file.stamp}</p>
      <h3>
        {file.symbol} <span>{file.name}</span>
      </h3>
      <p className="decision-line">{file.decision}</p>
      <p className={`delta delta-${file.deltaKind}`}>
        <strong>{DELTA_LABEL[file.deltaKind]}.</strong> {file.delta}
      </p>
      <dl>
        <div>
          <dt>Zählt</dt>
          <dd>{file.trigger}</dd>
        </div>
        <div>
          <dt>Aufgabe</dt>
          <dd>{file.kill}</dd>
        </div>
      </dl>
      <div className="hero-actions">
        <button type="button" className="ui-btn ui-btn-ghost" aria-expanded={open} onClick={onToggle}>
          {open ? "Stand zuklappen" : "Stand und Historie"}
        </button>
        <Link className="ui-btn ui-btn-ghost" to={`/waage?sicht=titel&symbol=${file.symbol}`}>
          In der Waage
        </Link>
      </div>
      {open ? <FileSheet file={file} /> : null}
    </article>
  );
}
