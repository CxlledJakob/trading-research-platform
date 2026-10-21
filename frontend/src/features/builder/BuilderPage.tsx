import { useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { ApiError } from "../../services/client";
import { createRun } from "../../services/backtests";
import {
  checkProgram,
  getCatalog,
  type ArithOp,
  type BuilderParameter,
  type Catalog,
  type CheckResult,
  type CompareOp,
  type ConditionNode,
  type IndicatorKind,
  type ParamRef,
  type PriceField,
  type Problem,
  type StatementNode,
  type ValueNode,
} from "../../services/builder";
import {
  addVersion,
  createStrategy,
  type LibraryStrategy,
  type SavedVersion,
} from "../../services/library";
import { listAssets, type AssetSummary } from "../../services/market";
import { LibraryPanel } from "./LibraryPanel";
import { OptimizerPanel } from "./OptimizerPanel";
import {
  booleanParameters,
  draftFromVersion,
  loadOrigin,
  originLabel,
  saveOrigin,
  type Origin,
  exportDraft,
  indicatorArgs,
  integerParameters,
  loadDraft,
  moveAt,
  newCondition,
  newParameter,
  newStatement,
  newValue,
  numericParameters,
  parseDraft,
  problemsAt,
  problemsWithin,
  removeAt,
  replaceAt,
  saveDraft,
  starterDraft,
  switchCondition,
  testRunBody,
  type ConditionKind,
  type Draft,
  type StatementKind,
  type TestRunForm,
  type ValueSource,
} from "./builderModel";
import "./builder.css";

type Ctx = {
  parameters: BuilderParameter[];
  catalog: Catalog | null;
  problems: Problem[];
};

const STATEMENTS: Array<[StatementKind, string]> = [
  ["if", "Wenn"],
  ["buy", "Kaufen"],
  ["sell", "Teilverkauf"],
  ["close", "Position schließen"],
  ["set_stop", "Stop-Loss"],
  ["set_target", "Take-Profit"],
];
const STATEMENT_LABELS = Object.fromEntries(STATEMENTS) as Record<StatementKind, string>;

const CONDITIONS: Array<[ConditionKind, string]> = [
  ["compare", "Vergleich"],
  ["cross", "Kreuzung"],
  ["and", "Alle (Und)"],
  ["or", "Eine (Oder)"],
  ["not", "Nicht"],
  ["in_position", "Position offen"],
  ["param", "Parameter (Ja/Nein)"],
  ["flag", "Fester Wert"],
];

const SOURCES: Array<[ValueSource, string]> = [
  ["price", "Preis"],
  ["volume", "Volumen"],
  ["indicator", "Indikator"],
  ["param", "Parameter"],
  ["const", "Zahl"],
  ["arith", "Rechnung"],
];

const PRICES: Array<[PriceField, string]> = [
  ["open", "Open"],
  ["high", "High"],
  ["low", "Low"],
  ["close", "Close"],
];

const INDICATORS: Record<IndicatorKind, string> = {
  sma: "SMA",
  ema: "EMA",
  rsi: "RSI",
  macd: "MACD-Linie",
  macd_signal: "MACD-Signal",
  macd_histogram: "MACD-Histogramm",
};

const ARG_LABELS: Record<string, string> = {
  period: "Periode",
  fast: "Schnell",
  slow: "Langsam",
  signal: "Signal",
};

const COMPARES: CompareOp[] = [">", ">=", "<", "<=", "==", "!="];
const ARITHS: ArithOp[] = ["+", "-", "*", "/"];

const SIZING: Array<[TestRunForm["sizingMethod"], string]> = [
  ["fixed_units", "Stückzahl"],
  ["fixed_amount", "Betrag"],
  ["account_percent", "Kontoprozent"],
  ["risk_percent", "Risiko"],
];

type Tab = "edit" | "optimize";

type Saving = { kind: "new" | "version"; name: string; notes: string };

type Asking = { text: string; confirm: () => void };

const TABS: Array<[Tab, string]> = [
  ["edit", "Bearbeiten"],
  ["optimize", "Optimierung"],
];

const emptyRun: TestRunForm = {
  assetId: "",
  sizingMethod: "fixed_units",
  sizingValue: "1",
  compounding: true,
  costPreset: "zero",
  start: "",
  end: "",
};

export function BuilderPage() {
  const navigate = useNavigate();
  const [draft, setDraft] = useState<Draft>(() => loadDraft(window.localStorage));
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [assets, setAssets] = useState<AssetSummary[]>([]);
  const [check, setCheck] = useState<CheckResult | null>(null);
  const [form, setForm] = useState<TestRunForm>(emptyRun);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [origin, setOrigin] = useState<Origin | null>(() => loadOrigin(window.localStorage));
  const [libraryOpen, setLibraryOpen] = useState(true);
  const [libraryRefresh, setLibraryRefresh] = useState(0);
  const [tab, setTab] = useState<Tab>("edit");
  const [saving, setSaving] = useState<Saving | null>(null);
  const [asking, setAsking] = useState<Asking | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    saveDraft(window.localStorage, draft);
  }, [draft]);

  useEffect(() => {
    saveOrigin(window.localStorage, origin);
  }, [origin]);

  useEffect(() => {
    let active = true;
    Promise.all([getCatalog(), listAssets(true)])
      .then(([loadedCatalog, loadedAssets]) => {
        if (!active) {
          return;
        }
        setCatalog(loadedCatalog);
        setAssets(loadedAssets);
        setForm((current) => ({
          ...current,
          assetId: current.assetId || loadedAssets[0]?.asset_id || "",
        }));
      })
      .catch(() => {
        if (active) {
          setMessage("Die API antwortet nicht.");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const ctx: Ctx = { parameters: draft.parameters, catalog, problems: check?.problems ?? [] };

  function changeDraft(next: Draft) {
    setDraft(next);
    setCheck(null);
    setOrigin((current) => (current === null ? null : { ...current, dirty: true }));
  }

  function replaceDraft(next: Draft, nextOrigin: Origin | null) {
    setDraft(next);
    setCheck(null);
    setOrigin(nextOrigin);
  }

  function openVersion(strategy: LibraryStrategy, version: SavedVersion) {
    const open = () => {
      replaceDraft(draftFromVersion(version), {
        strategyId: strategy.strategy_id,
        name: strategy.name,
        version: version.version,
        dirty: false,
      });
      setMessage(`${strategy.name} v${version.version} geöffnet.`);
    };
    if (origin?.dirty) {
      setAsking({ text: "Die Änderungen am Entwurf verwerfen?", confirm: open });
      return;
    }
    open();
  }

  async function submitSave(event: FormEvent) {
    event.preventDefault();
    if (saving === null) {
      return;
    }
    const { kind, name, notes } = saving;
    if (kind === "version" && origin !== null) {
      await save(() => addVersion(origin.strategyId, draft.program, draft.parameters, notes));
    } else {
      await save(() => createStrategy(name, draft.program, draft.parameters, notes));
    }
  }

  async function save(request: () => Promise<LibraryStrategy>) {
    const result = await runCheck();
    if (!result?.valid) {
      return;
    }
    setBusy(true);
    try {
      const saved = await request();
      setSaving(null);
      setOrigin({
        strategyId: saved.strategy_id,
        name: saved.name,
        version: saved.latest_version,
        dirty: false,
      });
      setLibraryRefresh((value) => value + 1);
      setMessage(`${saved.name} v${saved.latest_version} gespeichert.`);
    } catch (error) {
      setMessage(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  function changeBody(body: StatementNode[]) {
    changeDraft({ ...draft, program: { ...draft.program, body } });
  }

  function changeParameters(parameters: BuilderParameter[]) {
    changeDraft({ ...draft, parameters });
  }

  async function runCheck(): Promise<CheckResult | null> {
    setBusy(true);
    setMessage("Programm wird geprüft.");
    try {
      const result = await checkProgram(draft.program, draft.parameters);
      setCheck(result);
      setMessage(result.valid ? "Das Programm ist gültig." : "Das Programm hat Probleme.");
      return result;
    } catch (error) {
      setMessage(errorText(error));
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function runTest(event: FormEvent) {
    event.preventDefault();
    const result = await runCheck();
    if (!result?.valid) {
      return;
    }
    setBusy(true);
    setMessage("Testlauf läuft.");
    try {
      const created = await createRun(testRunBody(draft, form, origin));
      navigate(`/backtesting?run=${encodeURIComponent(created.run.run_id)}`);
    } catch (error) {
      setMessage(errorText(error));
      setBusy(false);
    }
  }

  function exportFile() {
    const blob = new Blob([exportDraft(draft)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "strategie-entwurf.json";
    link.click();
    URL.revokeObjectURL(url);
  }

  async function importFile(file: File | undefined) {
    if (!file) {
      return;
    }
    try {
      replaceDraft(parseDraft(await file.text()), null);
      setMessage("Entwurf importiert.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Import fehlgeschlagen.");
    } finally {
      if (fileInput.current) {
        fileInput.current.value = "";
      }
    }
  }

  function reset() {
    setAsking({
      text: "Den Entwurf durch die Vorlage ersetzen?",
      confirm: () => {
        replaceDraft(starterDraft(), null);
        setMessage("");
      },
    });
  }

  const general = (check?.problems ?? []).filter(
    (problem) => problem.path === "program" || problem.path === "body",
  );

  return (
    <section className="page builder-page">
      <h1>Strategie-Builder</h1>
      <p className={`builder-origin${origin?.dirty ? " dirty" : ""}`}>{originLabel(origin)}</p>
      <div className="builder-tabs" role="tablist">
        {TABS.map(([value, label]) => (
          <button
            key={value}
            type="button"
            role="tab"
            aria-selected={tab === value}
            className={tab === value ? "active" : ""}
            onClick={() => setTab(value)}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === "optimize" ? (
        <OptimizerPanel origin={origin?.dirty ? null : origin} assets={assets} />
      ) : (
        <>
          <div className="builder-toolbar">
            <button
              type="button"
              aria-expanded={libraryOpen}
              onClick={() => setLibraryOpen((open) => !open)}
            >
              {libraryOpen ? "◂ Bibliothek" : "▸ Bibliothek"}
            </button>
            <button type="button" onClick={() => void runCheck()} disabled={busy}>
              Prüfen
            </button>
            <button
              type="button"
              onClick={() => setSaving({ kind: "new", name: origin?.name ?? "", notes: "" })}
              disabled={busy}
            >
              Als neue Strategie speichern
            </button>
            <button
              type="button"
              onClick={() => setSaving({ kind: "version", name: origin?.name ?? "", notes: "" })}
              disabled={busy || origin === null || !origin.dirty}
              title={origin === null ? "Erst als Strategie speichern" : undefined}
            >
              {origin === null ? "Neue Version speichern" : `Als v${origin.version + 1} speichern`}
            </button>
            <button type="button" onClick={exportFile}>
              Exportieren
            </button>
            <button type="button" onClick={() => fileInput.current?.click()}>
              Importieren
            </button>
            <input
              ref={fileInput}
              type="file"
              accept="application/json,.json"
              hidden
              onChange={(event) => void importFile(event.target.files?.[0])}
            />
            <button type="button" onClick={reset}>
              Vorlage laden
            </button>
            <span className="builder-note">Der Entwurf wird im Browser gespeichert.</span>
          </div>
          {saving ? (
            <form className="builder-dialog" onSubmit={(event) => void submitSave(event)}>
              <strong>
                {saving.kind === "new" || origin === null
                  ? "Als neue Strategie speichern"
                  : `${origin.name} als v${origin.version + 1} speichern`}
              </strong>
              {saving.kind === "new" ? (
                <label>
                  Name
                  <input
                    autoFocus
                    value={saving.name}
                    placeholder="z. B. SMA-Kreuz 20/50"
                    onChange={(event) => setSaving({ ...saving, name: event.target.value })}
                  />
                </label>
              ) : null}
              <label>
                Notiz zur Version (optional)
                <input
                  autoFocus={saving.kind === "version"}
                  value={saving.notes}
                  onChange={(event) => setSaving({ ...saving, notes: event.target.value })}
                />
              </label>
              <button
                type="submit"
                disabled={busy || (saving.kind === "new" && !saving.name.trim())}
              >
                Speichern
              </button>
              <button type="button" onClick={() => setSaving(null)}>
                Abbrechen
              </button>
            </form>
          ) : null}
          {asking ? (
            <div className="builder-dialog">
              <strong>{asking.text}</strong>
              <button
                type="button"
                onClick={() => {
                  asking.confirm();
                  setAsking(null);
                }}
              >
                Ja
              </button>
              <button type="button" onClick={() => setAsking(null)}>
                Abbrechen
              </button>
            </div>
          ) : null}
          {message ? <p className="builder-message">{message}</p> : null}
          <ProblemList problems={general} />

          <div className={`builder-layout${libraryOpen ? " with-library" : ""}`}>
            {libraryOpen ? (
              <LibraryPanel
                origin={origin}
                refresh={libraryRefresh}
                onOpen={openVersion}
                onMessage={setMessage}
              />
            ) : null}
            <div className="builder-flow">
              <h2>Ablauf je Tagesschluss</h2>
              <StatementList items={draft.program.body} path="body" ctx={ctx} onChange={changeBody} />
            </div>

            <aside className="builder-side">
              <h2>Parameter</h2>
              <ParameterTable
                parameters={draft.parameters}
                problems={ctx.problems}
                onChange={changeParameters}
              />

              <h2>Prüfung</h2>
              {check === null ? (
                <p className="builder-note">Noch nicht geprüft.</p>
              ) : check.problems.length === 0 ? (
                <p className="builder-ok">Keine Probleme.</p>
              ) : (
                <ul className="builder-problems">
                  {check.problems.map((problem, index) => (
                    <li key={`${problem.path}-${index}`}>
                      <code>{problem.path}</code> {problem.message}
                    </li>
                  ))}
                </ul>
              )}
              {check?.text ? (
                <details className="builder-text">
                  <summary>Kanonischer Text</summary>
                  <pre>{check.text}</pre>
                </details>
              ) : null}

              <h2>Testlauf</h2>
              <form className="builder-run" onSubmit={(event) => void runTest(event)}>
                <label>
                  Asset
                  <select
                    value={form.assetId}
                    onChange={(event) => setForm({ ...form, assetId: event.target.value })}
                  >
                    {assets.map((asset) => (
                      <option key={asset.asset_id} value={asset.asset_id}>
                        {asset.symbol} · {asset.name}
                      </option>
                    ))}
                  </select>
                </label>
                <p className="builder-note">
                  Recherche-Universum. Watchlist und Chart zeigen weiterhin alle Titel.
                </p>
                <label>
                  Größe
                  <select
                    value={form.sizingMethod}
                    onChange={(event) =>
                      setForm({
                        ...form,
                        sizingMethod: event.target.value as TestRunForm["sizingMethod"],
                      })
                    }
                  >
                    {SIZING.map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {form.sizingMethod === "fixed_units"
                    ? "Stück"
                    : form.sizingMethod === "fixed_amount"
                      ? "Betrag"
                      : "Prozent"}
                  <input
                    value={form.sizingValue}
                    onChange={(event) => setForm({ ...form, sizingValue: event.target.value })}
                  />
                </label>
                <label className="check">
                  <input
                    type="checkbox"
                    checked={form.compounding}
                    onChange={(event) => setForm({ ...form, compounding: event.target.checked })}
                  />
                  Compounding
                </label>
                <label>
                  Kosten
                  <select
                    value={form.costPreset}
                    onChange={(event) =>
                      setForm({ ...form, costPreset: event.target.value as TestRunForm["costPreset"] })
                    }
                  >
                    <option value="zero">Keine Kosten</option>
                    <option value="trade_republic">Trade Republic</option>
                    <option value="ing">ING</option>
                  </select>
                </label>
                <label>
                  Von
                  <input
                    type="date"
                    value={form.start}
                    onChange={(event) => setForm({ ...form, start: event.target.value })}
                  />
                </label>
                <label>
                  Bis
                  <input
                    type="date"
                    value={form.end}
                    onChange={(event) => setForm({ ...form, end: event.target.value })}
                  />
                </label>
                <p className="builder-note">
                  Der Testlauf nutzt die Standardwerte der Parameter. Bei „Risiko“ kommt der Stop aus
                  dem Stop-Loss des Programms.{" "}
                  {origin !== null && !origin.dirty
                    ? `Der Lauf wird mit ${origin.name} v${origin.version} verknüpft.`
                    : "Ein ungespeicherter Entwurf läuft ohne Versionsbezug."}
                </p>
                <button type="submit" disabled={busy || !form.assetId}>
                  Testlauf starten
                </button>
              </form>
            </aside>
          </div>
        </>
      )}
    </section>
  );
}

function StatementList({
  items,
  path,
  ctx,
  onChange,
}: {
  items: StatementNode[];
  path: string;
  ctx: Ctx;
  onChange: (items: StatementNode[]) => void;
}) {
  return (
    <div className="flow-list">
      {items.map((item, index) => (
        <StatementCard
          key={index}
          node={item}
          path={`${path}[${index}]`}
          ctx={ctx}
          first={index === 0}
          last={index === items.length - 1}
          onChange={(next) => onChange(replaceAt(items, index, next))}
          onMove={(delta) => onChange(moveAt(items, index, delta))}
          onRemove={() => onChange(removeAt(items, index))}
        />
      ))}
      <div className="flow-add">
        {STATEMENTS.map(([kind, label]) => (
          <button key={kind} type="button" onClick={() => onChange([...items, newStatement(kind)])}>
            + {label}
          </button>
        ))}
      </div>
    </div>
  );
}

function StatementCard({
  node,
  path,
  ctx,
  first,
  last,
  onChange,
  onMove,
  onRemove,
}: {
  node: StatementNode;
  path: string;
  ctx: Ctx;
  first: boolean;
  last: boolean;
  onChange: (node: StatementNode) => void;
  onMove: (delta: number) => void;
  onRemove: () => void;
}) {
  const flagged = problemsWithin(ctx.problems, path);
  return (
    <div className={`flow-card kind-${node.type}${flagged ? " has-problem" : ""}`}>
      <header>
        <span className="flow-title">{STATEMENT_LABELS[node.type]}</span>
        <span className="flow-tools">
          <button type="button" title="Nach oben" disabled={first} onClick={() => onMove(-1)}>
            ↑
          </button>
          <button type="button" title="Nach unten" disabled={last} onClick={() => onMove(1)}>
            ↓
          </button>
          <button type="button" title="Entfernen" onClick={onRemove}>
            ✕
          </button>
        </span>
      </header>
      <ProblemList problems={problemsAt(ctx.problems, path)} />
      <StatementBody node={node} path={path} ctx={ctx} onChange={onChange} />
    </div>
  );
}

function StatementBody({
  node,
  path,
  ctx,
  onChange,
}: {
  node: StatementNode;
  path: string;
  ctx: Ctx;
  onChange: (node: StatementNode) => void;
}) {
  switch (node.type) {
    case "if":
      return (
        <>
          <div className="flow-field">
            <span className="flow-label">Bedingung</span>
            <ConditionEditor
              node={node.condition}
              path={`${path}.condition`}
              ctx={ctx}
              onChange={(condition) => onChange({ ...node, condition })}
            />
          </div>
          <div className="flow-branch branch-then">
            <span className="flow-label">Dann</span>
            <StatementList
              items={node.then}
              path={`${path}.then`}
              ctx={ctx}
              onChange={(then) => onChange({ ...node, then })}
            />
          </div>
          <div className="flow-branch branch-else">
            <span className="flow-label">Sonst</span>
            <StatementList
              items={node.else}
              path={`${path}.else`}
              ctx={ctx}
              onChange={(otherwise) => onChange({ ...node, else: otherwise })}
            />
          </div>
        </>
      );
    case "buy":
      return (
        <p className="flow-hint">
          Kauft zum nächsten Open. Die Größe kommt aus dem Testlauf, der Risiko-Stop aus dem
          Stop-Loss.
        </p>
      );
    case "close":
      return <p className="flow-hint">Schließt die ganze Position zum nächsten Open.</p>;
    case "sell": {
      const byUnits = node.units !== null;
      return (
        <div className="flow-field">
          <select
            value={byUnits ? "units" : "fraction"}
            onChange={(event) =>
              onChange(
                event.target.value === "units"
                  ? { type: "sell", fraction: null, units: { type: "const", value: "1" } }
                  : { type: "sell", fraction: { type: "const", value: "0.5" }, units: null },
              )
            }
          >
            <option value="fraction">Anteil der Position</option>
            <option value="units">Stück</option>
          </select>
          {byUnits && node.units ? (
            <ValueEditor
              node={node.units}
              path={`${path}.units`}
              ctx={ctx}
              onChange={(units) => onChange({ ...node, units })}
            />
          ) : node.fraction ? (
            <ValueEditor
              node={node.fraction}
              path={`${path}.fraction`}
              ctx={ctx}
              onChange={(fraction) => onChange({ ...node, fraction })}
            />
          ) : null}
        </div>
      );
    }
    case "set_stop":
      return (
        <>
          <OptionalValue
            label="Stop-Preis"
            node={node.price}
            path={`${path}.price`}
            ctx={ctx}
            onChange={(price) => onChange({ ...node, price })}
          />
          <OptionalValue
            label="Trail (Abstand)"
            node={node.trail}
            path={`${path}.trail`}
            ctx={ctx}
            onChange={(trail) => onChange({ ...node, trail })}
          />
          {node.price === null ? (
            <p className="flow-hint">Ohne Preis bleibt der aktuelle Stop bestehen.</p>
          ) : null}
        </>
      );
    case "set_target":
      return (
        <div className="flow-field">
          <span className="flow-label">Ziel-Preis</span>
          <ValueEditor
            node={node.price}
            path={`${path}.price`}
            ctx={ctx}
            onChange={(price) => onChange({ ...node, price })}
          />
        </div>
      );
  }
}

function OptionalValue({
  label,
  node,
  path,
  ctx,
  onChange,
}: {
  label: string;
  node: ValueNode | null;
  path: string;
  ctx: Ctx;
  onChange: (node: ValueNode | null) => void;
}) {
  return (
    <div className="flow-field">
      <label className="flow-label check">
        <input
          type="checkbox"
          checked={node !== null}
          onChange={(event) =>
            onChange(event.target.checked ? newValue("const", ctx.parameters, ctx.catalog) : null)
          }
        />
        {label}
      </label>
      {node ? <ValueEditor node={node} path={path} ctx={ctx} onChange={onChange} /> : null}
    </div>
  );
}

function ConditionEditor({
  node,
  path,
  ctx,
  onChange,
}: {
  node: ConditionNode;
  path: string;
  ctx: Ctx;
  onChange: (node: ConditionNode) => void;
}) {
  const flagged = problemsWithin(ctx.problems, path);
  return (
    <div className={`cond cond-${node.type}${flagged ? " has-problem" : ""}`}>
      <div className="cond-row">
        <select
          value={node.type}
          onChange={(event) =>
            onChange(switchCondition(node, event.target.value as ConditionKind, ctx.parameters))
          }
        >
          {CONDITIONS.map(([kind, label]) => (
            <option key={kind} value={kind}>
              {label}
            </option>
          ))}
        </select>
        <ConditionBody node={node} path={path} ctx={ctx} onChange={onChange} />
      </div>
      <ProblemList problems={problemsAt(ctx.problems, path)} />
    </div>
  );
}

function ConditionBody({
  node,
  path,
  ctx,
  onChange,
}: {
  node: ConditionNode;
  path: string;
  ctx: Ctx;
  onChange: (node: ConditionNode) => void;
}) {
  switch (node.type) {
    case "compare":
      return (
        <>
          <ValueEditor
            node={node.left}
            path={`${path}.left`}
            ctx={ctx}
            onChange={(left) => onChange({ ...node, left })}
          />
          <select
            className="op"
            value={node.op}
            onChange={(event) => onChange({ ...node, op: event.target.value as CompareOp })}
          >
            {COMPARES.map((op) => (
              <option key={op} value={op}>
                {op}
              </option>
            ))}
          </select>
          <ValueEditor
            node={node.right}
            path={`${path}.right`}
            ctx={ctx}
            onChange={(right) => onChange({ ...node, right })}
          />
        </>
      );
    case "cross":
      return (
        <>
          <ValueEditor
            node={node.left}
            path={`${path}.left`}
            ctx={ctx}
            onChange={(left) => onChange({ ...node, left })}
          />
          <select
            value={node.direction}
            onChange={(event) =>
              onChange({ ...node, direction: event.target.value === "below" ? "below" : "above" })
            }
          >
            <option value="above">kreuzt nach oben</option>
            <option value="below">kreuzt nach unten</option>
          </select>
          <ValueEditor
            node={node.right}
            path={`${path}.right`}
            ctx={ctx}
            onChange={(right) => onChange({ ...node, right })}
          />
        </>
      );
    case "and":
    case "or":
      return (
        <div className="cond-items">
          {node.items.map((item, index) => (
            <div key={index} className="cond-item">
              <ConditionEditor
                node={item}
                path={`${path}.items[${index}]`}
                ctx={ctx}
                onChange={(next) => onChange({ ...node, items: replaceAt(node.items, index, next) })}
              />
              {node.items.length > 2 ? (
                <button
                  type="button"
                  title="Bedingung entfernen"
                  onClick={() => onChange({ ...node, items: removeAt(node.items, index) })}
                >
                  ✕
                </button>
              ) : null}
            </div>
          ))}
          <button
            type="button"
            className="cond-add"
            onClick={() =>
              onChange({ ...node, items: [...node.items, newCondition("compare", ctx.parameters)] })
            }
          >
            + Bedingung
          </button>
        </div>
      );
    case "not":
      return (
        <ConditionEditor
          node={node.item}
          path={`${path}.item`}
          ctx={ctx}
          onChange={(item) => onChange({ ...node, item })}
        />
      );
    case "flag":
      return (
        <select
          value={node.value ? "true" : "false"}
          onChange={(event) => onChange({ type: "flag", value: event.target.value === "true" })}
        >
          <option value="true">immer wahr</option>
          <option value="false">nie wahr</option>
        </select>
      );
    case "param":
      return (
        <ParamSelect
          names={booleanParameters(ctx.parameters)}
          value={node.name}
          onChange={(name) => onChange({ type: "param", name })}
        />
      );
    case "in_position":
      return null;
  }
}

function ValueEditor({
  node,
  path,
  ctx,
  onChange,
}: {
  node: ValueNode;
  path: string;
  ctx: Ctx;
  onChange: (node: ValueNode) => void;
}) {
  const flagged = problemsWithin(ctx.problems, path);
  return (
    <span className={`value value-${node.type}${flagged ? " has-problem" : ""}`}>
      <select
        className="value-source"
        value={node.type}
        onChange={(event) =>
          onChange(newValue(event.target.value as ValueSource, ctx.parameters, ctx.catalog))
        }
      >
        {SOURCES.map(([source, label]) => (
          <option key={source} value={source}>
            {label}
          </option>
        ))}
      </select>
      <ValueBody node={node} path={path} ctx={ctx} onChange={onChange} />
      <ProblemList problems={problemsAt(ctx.problems, path)} />
    </span>
  );
}

function ValueBody({
  node,
  path,
  ctx,
  onChange,
}: {
  node: ValueNode;
  path: string;
  ctx: Ctx;
  onChange: (node: ValueNode) => void;
}) {
  switch (node.type) {
    case "price":
      return (
        <>
          <select
            value={node.field}
            onChange={(event) => onChange({ ...node, field: event.target.value as PriceField })}
          >
            {PRICES.map(([field, label]) => (
              <option key={field} value={field}>
                {label}
              </option>
            ))}
          </select>
          <OffsetInput value={node.offset} onChange={(offset) => onChange({ ...node, offset })} />
        </>
      );
    case "volume":
      return <OffsetInput value={node.offset} onChange={(offset) => onChange({ ...node, offset })} />;
    case "indicator": {
      const names =
        ctx.catalog?.indicators.find((item) => item.kind === node.kind)?.args.map((arg) => arg.name) ??
        [];
      return (
        <>
          <select
            value={node.kind}
            onChange={(event) => {
              const kind = event.target.value as IndicatorKind;
              onChange({ ...node, kind, args: indicatorArgs(kind, ctx.catalog) });
            }}
          >
            {(Object.keys(INDICATORS) as IndicatorKind[]).map((kind) => (
              <option key={kind} value={kind}>
                {INDICATORS[kind]}
              </option>
            ))}
          </select>
          {node.args.map((arg, index) => (
            <ArgEditor
              key={index}
              label={ARG_LABELS[names[index] ?? ""] ?? `Argument ${index + 1}`}
              value={arg}
              ctx={ctx}
              onChange={(next) => onChange({ ...node, args: replaceAt(node.args, index, next) })}
            />
          ))}
          <OffsetInput value={node.offset} onChange={(offset) => onChange({ ...node, offset })} />
        </>
      );
    }
    case "param":
      return (
        <ParamSelect
          names={numericParameters(ctx.parameters)}
          value={node.name}
          onChange={(name) => onChange({ type: "param", name })}
        />
      );
    case "const":
      return (
        <input
          className="const"
          value={node.value}
          onChange={(event) => onChange({ type: "const", value: event.target.value })}
        />
      );
    case "arith":
      return (
        <span className="arith">
          <span className="paren">(</span>
          <ValueEditor
            node={node.left}
            path={`${path}.left`}
            ctx={ctx}
            onChange={(left) => onChange({ ...node, left })}
          />
          <select
            className="op"
            value={node.op}
            onChange={(event) => onChange({ ...node, op: event.target.value as ArithOp })}
          >
            {ARITHS.map((op) => (
              <option key={op} value={op}>
                {op}
              </option>
            ))}
          </select>
          <ValueEditor
            node={node.right}
            path={`${path}.right`}
            ctx={ctx}
            onChange={(right) => onChange({ ...node, right })}
          />
          <span className="paren">)</span>
        </span>
      );
  }
}

function ArgEditor({
  label,
  value,
  ctx,
  onChange,
}: {
  label: string;
  value: number | ParamRef;
  ctx: Ctx;
  onChange: (value: number | ParamRef) => void;
}) {
  const names = integerParameters(ctx.parameters);
  const choice = typeof value === "number" ? "#" : value.name;
  return (
    <label className="arg">
      {label}
      <select
        value={choice}
        onChange={(event) =>
          onChange(event.target.value === "#" ? 20 : { type: "param", name: event.target.value })
        }
      >
        <option value="#">Zahl</option>
        {names.map((name) => (
          <option key={name} value={name}>
            {name}
          </option>
        ))}
        {typeof value !== "number" && !names.includes(value.name) ? (
          <option value={value.name}>{value.name || "kein Parameter"}</option>
        ) : null}
      </select>
      {typeof value === "number" ? (
        <input
          type="number"
          className="int"
          value={value}
          onChange={(event) => onChange(toInt(event.target.value))}
        />
      ) : null}
    </label>
  );
}

function ParamSelect({
  names,
  value,
  onChange,
}: {
  names: string[];
  value: string;
  onChange: (name: string) => void;
}) {
  return (
    <select value={value} onChange={(event) => onChange(event.target.value)}>
      {names.includes(value) ? null : <option value={value}>{value || "kein Parameter"}</option>}
      {names.map((name) => (
        <option key={name} value={name}>
          {name}
        </option>
      ))}
    </select>
  );
}

function OffsetInput({ value, onChange }: { value: number; onChange: (value: number) => void }) {
  return (
    <label className="offset" title="0 ist der aktuelle Tag">
      vor
      <input
        type="number"
        min={0}
        className="int"
        value={value}
        onChange={(event) => onChange(toInt(event.target.value))}
      />
      Bars
    </label>
  );
}

function ParameterTable({
  parameters,
  problems,
  onChange,
}: {
  parameters: BuilderParameter[];
  problems: Problem[];
  onChange: (parameters: BuilderParameter[]) => void;
}) {
  function update(index: number, patch: Partial<BuilderParameter>) {
    onChange(replaceAt(parameters, index, { ...parameters[index], ...patch }));
  }

  return (
    <div className="param-table">
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Typ</th>
            <th>Standard</th>
            <th>Min</th>
            <th>Max</th>
            <th>Schritt</th>
            <th title="Für die Optimierung freigegeben">Opt.</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {parameters.map((parameter, index) => {
            const numeric = parameter.kind !== "boolean";
            const rowProblems = problemsAt(problems, `parameters[${index}]`);
            return (
              <tr key={index} className={rowProblems.length > 0 ? "has-problem" : ""}>
                <td>
                  <input
                    value={parameter.name}
                    onChange={(event) => update(index, { name: event.target.value })}
                  />
                  <ProblemList problems={rowProblems} />
                </td>
                <td>
                  <select
                    value={parameter.kind}
                    onChange={(event) => {
                      const kind = event.target.value as BuilderParameter["kind"];
                      update(index, kind === "boolean" ? { kind, default: "true" } : { kind });
                    }}
                  >
                    <option value="integer">Ganzzahl</option>
                    <option value="decimal">Dezimal</option>
                    <option value="boolean">Ja/Nein</option>
                  </select>
                </td>
                <td>
                  {numeric ? (
                    <input
                      value={parameter.default}
                      onChange={(event) => update(index, { default: event.target.value })}
                    />
                  ) : (
                    <select
                      value={parameter.default}
                      onChange={(event) => update(index, { default: event.target.value })}
                    >
                      <option value="true">Ja</option>
                      <option value="false">Nein</option>
                    </select>
                  )}
                </td>
                {(["minimum", "maximum", "step"] as const).map((field) => (
                  <td key={field}>
                    <input
                      value={numeric ? parameter[field] : ""}
                      disabled={!numeric}
                      onChange={(event) => update(index, { [field]: event.target.value })}
                    />
                  </td>
                ))}
                <td>
                  <input
                    type="checkbox"
                    checked={parameter.optimizer_enabled}
                    onChange={(event) => update(index, { optimizer_enabled: event.target.checked })}
                  />
                </td>
                <td>
                  <button
                    type="button"
                    title="Parameter entfernen"
                    onClick={() => onChange(removeAt(parameters, index))}
                  >
                    ✕
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <ProblemList problems={problemsAt(problems, "parameters")} />
      <button type="button" onClick={() => onChange([...parameters, newParameter(parameters)])}>
        + Parameter
      </button>
    </div>
  );
}

function ProblemList({ problems }: { problems: Problem[] }) {
  if (problems.length === 0) {
    return null;
  }
  return (
    <ul className="node-problems">
      {problems.map((problem, index) => (
        <li key={index}>{problem.message}</li>
      ))}
    </ul>
  );
}

function toInt(text: string): number {
  const value = Number.parseInt(text, 10);
  return Number.isNaN(value) ? 0 : value;
}

function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Die API antwortet nicht.";
  }
  try {
    const body = JSON.parse(error.message) as { detail?: unknown };
    if (typeof body.detail === "string") {
      return body.detail;
    }
  } catch {
    return error.message || "Die Anfrage wurde abgelehnt.";
  }
  return error.message || "Die Anfrage wurde abgelehnt.";
}
