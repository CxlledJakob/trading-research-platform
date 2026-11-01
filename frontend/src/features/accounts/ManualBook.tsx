import { useEffect, useState, type FormEvent } from "react";

import { PageHeader } from "../../components/PageHeader";
import { Kpi, Panel } from "../../design/Panel";
import { ApiError } from "../../services/client";
import {
  createTrade,
  getAccount,
  saveRate,
  type AccountBook,
  type AccountName,
} from "../../services/accounts";
import { getBars, listAssets, type AssetSummary } from "../../services/market";
import { formatMoney } from "../watchlist/watchlistView";
import "./account.css";

type ManualBookProps = {
  account: AccountName;
  title: string;
  intro: string;
};

export function ManualBook({ account, title, intro }: ManualBookProps) {
  const [book, setBook] = useState<AccountBook | null>(null);
  const [assets, setAssets] = useState<AssetSummary[]>([]);
  const [assetId, setAssetId] = useState("");
  const [side, setSide] = useState<"buy" | "sell">("buy");
  const [quantity, setQuantity] = useState("1");
  const [price, setPrice] = useState("");
  const [fee, setFee] = useState("0");
  const [currency, setCurrency] = useState("USD");
  const [rate, setRate] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    setBook(null);
    setError("");
    Promise.all([getAccount(account), listAssets()])
      .then(([next, listed]) => {
        if (!active) {
          return;
        }
        setBook(next);
        setAssets(listed);
        setAssetId((current) => current || listed[0]?.asset_id || "");
      })
      .catch((cause: unknown) => {
        if (active) {
          setError(errorText(cause));
        }
      });
    return () => {
      active = false;
    };
  }, [account]);

  useEffect(() => {
    if (!assetId) {
      return;
    }
    let active = true;
    getBars(assetId, "1day", "", "")
      .then((series) => {
        const last = series.bars.at(-1);
        if (active && last) {
          setPrice(last.close);
        }
      })
      .catch(() => {
        if (active) {
          setPrice("");
        }
      });
    return () => {
      active = false;
    };
  }, [assetId]);

  async function onTrade(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      setBook(
        await createTrade(account, {
          asset_id: assetId,
          side,
          quantity,
          price,
          fee: fee || "0",
        }),
      );
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  async function onRate(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await saveRate(currency.trim(), rate.trim());
      setBook(await getAccount(account));
      setRate("");
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  const foreign = (book?.rates ?? []).filter((item) => item.currency !== "EUR");

  return (
    <section className="page">
      <PageHeader title={title} intro={intro} />
      {error ? <p className="account-error">{error}</p> : null}
      {book ? (
        <div className="ui-stack">
          <div className="ui-kpis">
            <Kpi
              feature
              label="Guthaben"
              value={formatMoney(book.cash, "EUR")}
              sub="Cash in Euro"
            />
            <Kpi
              label="Gesamtwert"
              value={book.total_eur ? formatMoney(book.total_eur, "EUR") : "—"}
              sub={
                book.total_eur
                  ? "Cash und Positionen in Euro"
                  : "Braucht für jede Position einen letzten Daily-Kurs und einen Euro-Kurs."
              }
              />
              <Kpi
              label="Positionen"
              value={book.positions.length}
              sub={`${book.trades.length} Trades`}
            />
            </div>

            <Panel title="Positionen">
            {book.positions.length === 0 ? (
              <p className="ui-empty">Noch keine Position.</p>
            ) : (
              <div className="ui-panel-flush">
                <table>
                  <thead>
                    <tr>
                      <th>Symbol</th>
                      <th className="num">Stück</th>
                      <th className="num">Einstand</th>
                      <th className="num">Kurs</th>
                      <th className="num">Wert</th>
                      <th className="num">Wert €</th>
                      <th className="num">Offen €</th>
                    </tr>
                  </thead>
                  <tbody>
                    {book.positions.map((position) => (
                      <tr key={position.asset_id}>
                        <td>
                          <strong>{position.symbol}</strong>
                          <div className="account-note">{position.name}</div>
                        </td>
                        <td className="num">{position.quantity}</td>
                        <td className="num">
                          {formatMoney(position.average, position.currency)}
                        </td>
                        <td className="num">
                          {formatMoney(position.last, position.currency)}
                        </td>
                        <td className="num">
                          {formatMoney(position.value, position.currency)}
                        </td>
                        <td className="num">{formatMoney(position.value_eur, "EUR")}</td>
                        <td className="num">
                          {formatMoney(position.unrealized_eur, "EUR")}
                        </td>
                      </tr>
                  ))}
                </tbody>
              </table>
              </div>
              )}
              </Panel>

              <div className="ui-grid">
              <Panel title="Trade">
              <form className="ui-form account-form" onSubmit={onTrade}>
                <label>
                  Wertpapier
                  <select value={assetId} onChange={(event) => setAssetId(event.target.value)}>
                    {assets.map((asset) => (
                      <option key={asset.asset_id} value={asset.asset_id}>
                        {asset.symbol}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Seite
                  <select
                    value={side}
                    onChange={(event) => setSide(event.target.value as "buy" | "sell")}
                  >
                    <option value="buy">Kauf</option>
                    <option value="sell">Verkauf</option>
                  </select>
                </label>
                <label>
                  Stück
                  <input value={quantity} onChange={(event) => setQuantity(event.target.value)} />
                </label>
                <label>
                  Kurs
                  <input value={price} onChange={(event) => setPrice(event.target.value)} />
                </label>
                <label>
                  Gebühr €
                  <input value={fee} onChange={(event) => setFee(event.target.value)} />
              </label>
              <button type="submit" disabled={busy || !assetId}>
                  Buchen
                </button>
              </form>
              </Panel>
              <Panel title="Euro-Kurse">
              <p className="account-note">
                Ein Kurs gilt für beide Konten und bleibt stehen, bis du ihn änderst. Euro ist 1.
              </p>
              {foreign.length === 0 ? (
                <p className="account-note">Außer Euro ist noch kein Kurs gespeichert.</p>
              ) : (
                <ul className="account-rates">
                  {foreign.map((item) => (
                    <li key={item.currency}>
                      1 {item.currency} = {formatMoney(item.eur_per_unit, "EUR", 4)}
                    </li>
                  ))}
                </ul>
              )}
              <form className="ui-form account-form" onSubmit={onRate}>
                <label>
                  Währung
                  <input
                    value={currency}
                    maxLength={3}
                    onChange={(event) => setCurrency(event.target.value.toUpperCase())}
                  />
                </label>
                <label>
                  Euro je Einheit
                  <input value={rate} onChange={(event) => setRate(event.target.value)} />
              </label>
            <button type="submit" disabled={busy || !rate.trim()}>
              Kurs speichern
            </button>
            </form>
            </Panel>
            </div>

            <Panel title="Trades">
            {book.trades.length === 0 ? (
              <p className="ui-empty">Noch kein Trade.</p>
            ) : (
              <div className="ui-panel-flush">
                <table>
                  <thead>
                    <tr>
                      <th>Zeit</th>
                      <th>Seite</th>
                      <th className="num">Stück</th>
                      <th className="num">Kurs</th>
                      <th className="num">Gebühr</th>
                      <th className="num">Realisiert</th>
                      <th className="num">Guthaben</th>
                    </tr>
                  </thead>
                  <tbody>
                    {book.trades.map((trade) => (
                      <tr key={trade.trade_id}>
                        <td>{trade.traded_at.slice(0, 16).replace("T", " ")}</td>
                        <td>{trade.side === "buy" ? "Kauf" : "Verkauf"}</td>
                        <td className="num">{trade.quantity}</td>
                        <td className="num">{formatMoney(trade.price, trade.currency)}</td>
                        <td className="num">{formatMoney(trade.fee, "EUR")}</td>
                        <td className="num">{formatMoney(trade.realized, "EUR")}</td>
                        <td className="num">{formatMoney(trade.cash_after, "EUR")}</td>
                      </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          </Panel>
        </div>
      ) : (
        <p className="ui-empty">Lade das Konto.</p>
      )}
    </section>
  );
}

function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Die API antwortet nicht.";
  }
  try {
    const body = JSON.parse(error.message) as { detail?: string };
    if (body.detail) {
      return body.detail;
    }
  } catch {
    return error.message || "Die Anfrage wurde abgelehnt.";
  }
  return error.message || "Die Anfrage wurde abgelehnt.";
}
