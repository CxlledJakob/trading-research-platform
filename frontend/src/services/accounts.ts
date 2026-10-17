import { apiGet, apiPost } from "./client";

export type AccountName = "portfolio" | "paper";

export type Rate = {
  currency: string;
  eur_per_unit: string;
};

export type Position = {
  asset_id: string;
  symbol: string;
  name: string;
  currency: string;
  quantity: string;
  average: string;
  last: string | null;
  value: string | null;
  value_eur: string | null;
  unrealized_eur: string | null;
};

export type ManualTrade = {
  trade_id: string;
  asset_id: string;
  side: "buy" | "sell";
  quantity: string;
  price: string;
  currency: string;
  fee: string;
  rate: string;
  cash_after: string;
  realized: string;
  traded_at: string;
};

export type AccountBook = {
  name: string;
  cash: string;
  total_eur: string | null;
  positions: Position[];
  trades: ManualTrade[];
  rates: Rate[];
};

export type TradeInput = {
  asset_id: string;
  side: "buy" | "sell";
  quantity: string;
  price: string;
  fee: string;
};

export function getAccount(name: AccountName): Promise<AccountBook> {
  return apiGet(`/accounts/${name}`);
}

export function createTrade(name: AccountName, body: TradeInput): Promise<AccountBook> {
  return apiPost(`/accounts/${name}/trades`, body);
}

export function saveRate(currency: string, eurPerUnit: string): Promise<Rate[]> {
  return apiPost("/fx-rates", { currency, eur_per_unit: eurPerUnit });
}
