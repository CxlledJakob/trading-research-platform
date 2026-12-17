import { useMemo, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { PageHeader } from "../../components/PageHeader";
import { FileSheet } from "./FileSheet";
import {
  CHANGES,
  CLAIMS,
  DELTA_LABEL,
  isClaim,
  isSicht,
  isSymbol,
  nameBy,
  NAMES,
  SICHTEN,
  stampKey,
  type NameFile,
  type Sicht,
  type Voice,
} from "./vaultModel";
import "./finvault.css";

export function WaagePage() {
  const [params, setParams] = useSearchParams();
  const sichtParam = params.get("sicht");
  const symbolParam = params.get("symbol");
  const claimParam = params.get("claim");
  const sicht: Sicht = isSicht(sichtParam) ? sichtParam : "markt";
  const symbol = isSymbol(symbolParam) ? symbolParam : "NVDA";
  const claimId = isClaim(claimParam) ? claimParam : CLAIMS[0].id;
  const [draft, setDraft] = useState("");
  const [note, setNote] = useState("");
  const file = useMemo(() => nameBy(symbol), [symbol]);

  function go(next: Sicht, extra?: Record<string, string>) {
    setParams({ sicht: next, ...extra });
    setNote("");
  }

  function send(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (text.length === 0) {
      return;
    }
    setDraft("");
    setNote(text);
  }

  return (
    <section className="vault-page">
      <PageHeader
        title="Waage"
        intro="Der lebende Stand gegen seine eigene Historie und gegen die Bücher. Weitere Analysten kommen als zweite Stimme dazu."
      />
      <p className="vault-kicker">Beispiel. Claude liest diese Pfade noch nicht.</p>
      <div className="sicht-switch" role="group" aria-label="Was gewogen wird">
        {SICHTEN.map((item) => (
          <button
            key={item.id}
            type="button"
            className={item.id === sicht ? "is-on" : undefined}
            onClick={() => go(item.id, item.id === "titel" ? { symbol } : item.id === "abwaegen" ? { claim: claimId } : undefined)}
          >
            <strong>{item.title}</strong>
            <span>{item.hint}</span>
          </button>
        ))}
      </div>

      {sicht === "markt" ? <Market onOpen={(next) => go("titel", { symbol: next })} /> : null}
      {sicht === "titel" ? <Titel file={file} onPick={(next) => go("titel", { symbol: next })} /> : null}
      {sicht === "abwaegen" ? (
        <Abwaegen
          claimId={claimId}
          onPick={(next) => go("abwaegen", { claim: next })}
        />
      ) : null}
      {sicht === "aenderung" ? <Aenderung onOpen={(next) => go("titel", { symbol: next })} /> : null}

      {note.length > 0 ? (
        <p className="vault-reply">
          <strong>{note}</strong>
          Die Waage würde dafür nur den offenen Stand, seine Historie und die Buchstellen neu lesen.
          In der Vorschau bleibt die Richtung, die oben steht.
        </p>
      ) : null}
      <form className="ui-card ui-panel vault-composer" onSubmit={send}>
        <label htmlFor="waage-draft">Eigene Frage an den Vault</label>
        <div>
          <input
            id="waage-draft"
            value={draft}
            placeholder="Zum Beispiel: Was müsste passieren, damit NVO wieder eine These ist?"
            onChange={(event) => setDraft(event.target.value)}
          />
          <button type="submit" className="ui-btn ui-btn-primary">
            Wiegen
          </button>
        </div>
      </form>
    </section>
  );
}

function Market({ onOpen }: { onOpen: (symbol: string) => void }) {
  const calls = ["NVO", "NVDA", "AMZN"].map((symbol) => nameBy(symbol));
  return (
    <div className="market-view">
      <section className="direction-banner">
        <p className="vault-kicker">Richtung</p>
        <h2>Nicht den Index. Nur die Zone, und nur wo der Stand einen Preis nennt.</h2>
        <Scale lean={12} left="Index kaufen" right="Einzelne Zone" />
        <p>Stand und Bücher zeigen dieselbe Seite. Der Index kommt in keiner aktuellen Datei als Kauf vor.</p>
      </section>
      <div className="call-row">
        {calls.map((file) => (
          <button key={file.symbol} type="button" className={`call verdict-${stampKey(file.stamp)}`} onClick={() => onOpen(file.symbol)}>
            <strong className={`stamp stamp-${stampKey(file.stamp)}`}>{file.stamp}</strong>
            <b>
              {file.symbol} <span>{file.name}</span>
            </b>
            <em>{file.decision}</em>
          </button>
        ))}
      </div>
      <section className="conflict">
        <h3>Die eine Stelle, an der Stand und Buch sich nicht einig sind</h3>
        <p>
          ASML. Der Stand vom 2. Nov sagt Welle 2. Das Elliott-Buch sagt: bricht die Zone, war es keine
          Welle 2. Die Richtung bleibt am Dienstagsschluss hängen, die Zählung trägt das Gewicht nicht.
        </p>
        <Link to="/waage?sicht=abwaegen&claim=asml-welle">Diese Behauptung auf die Waage</Link>
      </section>
    </div>
  );
}

function Titel({ file, onPick }: { file: NameFile; onPick: (symbol: string) => void }) {
  return (
    <div className="titel-layout">
      <ul className="symbol-index">
        {NAMES.map((item) => (
          <li key={item.symbol}>
            <button
              type="button"
              className={item.symbol === file.symbol ? "is-on" : undefined}
              onClick={() => onPick(item.symbol)}
            >
              <strong className={`stamp stamp-${stampKey(item.stamp)}`}>{item.stamp}</strong>
              <span>
                <b>{item.symbol}</b>
                {item.name}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <article className={`titel-main verdict-${stampKey(file.stamp)}`}>
        <p className={`stamp stamp-${stampKey(file.stamp)}`}>{file.stamp}</p>
        <h2>
          {file.symbol} <span>{file.name}</span>
        </h2>
        <p className="decision-line">{file.decision}</p>
        <dl className="fact-row">
          <div>
            <dt>Zählt</dt>
            <dd>{file.trigger}</dd>
          </div>
          <div>
            <dt>Aufgabe</dt>
            <dd>{file.kill}</dd>
          </div>
        </dl>
        <FileSheet file={file} />
        <Link className="text-link" to="/radar">
          Zurück ins Radar
        </Link>
      </article>
    </div>
  );
}

function Abwaegen({ claimId, onPick }: { claimId: string; onPick: (id: string) => void }) {
  const claim = CLAIMS.find((item) => item.id === claimId) ?? CLAIMS[0];
  return (
    <div className="claim-view">
      <div className="claim-switch" role="group" aria-label="Behauptung">
        {CLAIMS.map((item) => (
          <button key={item.id} type="button" className={item.id === claim.id ? "is-on" : undefined} onClick={() => onPick(item.id)}>
            {item.title}
          </button>
        ))}
      </div>
      <section className="claim-sheet">
        <h2>{claim.title}</h2>
        <Scale lean={claim.lean} left="Eher nicht" right="Eher so" />
        <p className="decision-line">{claim.direction}</p>
        <ul className="voices">
          {claim.voices.map((voice) => (
            <li key={voice.source} className={`voice ${roleClass(voice.role)}`}>
              <span>{voice.role}</span>
              <strong>{voice.source}</strong>
              <p>{voice.text}</p>
              <em>{voice.weight}</em>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Aenderung({ onOpen }: { onOpen: (symbol: string) => void }) {
  return (
    <ol className="change-list">
      {CHANGES.map((row) => (
        <li key={row.symbol} className={`change-row delta-${row.kind}`}>
          <button type="button" onClick={() => onOpen(row.symbol)}>
            <span className={`stamp stamp-${stampKey(nameBy(row.symbol).stamp)}`}>{nameBy(row.symbol).stamp}</span>
            <span className="change-copy">
              <strong>
                {row.symbol} · {DELTA_LABEL[row.kind]}
              </strong>
              <b>{row.title}</b>
              {row.before ? (
                <s>{row.before}</s>
              ) : null}
              <em>{row.now}</em>
              <span>{row.consequence}</span>
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}

function roleClass(role: Voice["role"]): string {
  if (role === "Stand") return "role-stand";
  if (role === "Früher") return "role-then";
  if (role === "Buch") return "role-book";
  return "role-open";
}

function Scale({ lean, left, right }: { lean: number; left: string; right: string }) {
  return (
    <div className="scale">
      <span>{left}</span>
      <div className="scale-track" aria-hidden="true">
        <i style={{ left: `${lean}%` }} />
      </div>
      <span>{right}</span>
    </div>
  );
}
