# Trading Research Platform – Asset Master, Market Data & Provider Specification

Version 2.0 · 12.10.2026

## 1. Asset Master

Die Ursprungsliste des Nutzers enthielt 145 Einträge. Für V1 wurden Main-Indizes, Aktien, ETFs und Crypto kuratiert; Hebel-/Turbo-/Faktorprodukte, inverse Produkte und spezielle Commodity-ETCs/ETPs wurden ausgeschlossen.

| Typ | Anzahl | V1 |
| --- | --- | --- |
| INDEX | 10 | SPX, DJI, NDX, DAX, CAC40, STOXX50, FTSE100, HSI, NIKKEI225, RUT |
| STOCK | 62 | AAPL, ADBE, AMD, AMZN, ARM, ASML, AVGO, BABA, BAYN, BIDU, CAT, CBK, COIN, COST, CRWD, DUOL, EVD, FERRARI, GE, GOOG, GS, INTC, ISRG, JD, JNJ, KO, LLY, LMT, LVMH, MA, META, MCD, MSFT, MU, NETFLIX, NIO, NKE, NVO, NVDA, ORCL, PANW, PEP, PLTR, PYPL, QCOM, RENK, RTX, SBUX, SE, SHOP, SIE, SMHN, SNOW, SNPS, SPOT, TSLA, TSM, UNH, UPS, V, WMT, XOM |
| ETF | 13 | CNDX, CSPX, FWRA, IUIT, SCHD, SMH, SPYI, VANGUARD-NA, VHYL, VUSA, VWCE, WTAI, XDWT |
| CRYPTO | 7 | BTC, ETH, SOL, XRP, DOGE, ADA, BNB |

## 2. Asset-Master-Schema

| Feld | Zweck |
| --- | --- |
| asset_id | immutable interne ID |
| symbol | kanonisches Symbol |
| name | Bezeichnung |
| asset_type | STOCK/INDEX/ETF/CRYPTO |
| isin | falls verfügbar |
| wkn | falls verfügbar |
| country | Markt/Herkunft |
| exchange | Börse |
| sector | Sektor |
| industry | Branche |
| currency | Währung |
| active | aktiv/inaktiv |

## 3. Symbol-Normalisierung

NETFLIX → kanonisches internes Asset, Provider kann NFLX verwenden.

NDQ/NDX → internes NDX.

DAX/GER30 → internes DAX; Provider-Mapping entscheidet.

FERRARI/RACE → ein Ferrari-Asset.

Provider-Symbole niemals in Domainlogik verstreuen.

## 4. Provider Mapping

asset_id, provider, provider_symbol, exchange/market, timeframe, priority; später optional valid_from/valid_to.

## 5. Market Data

OHLCV

UTC

asset_id

Timeframe

Adjustment Status

Provider/Quelle

sortiert

duplikatfrei

OHLC-konsistent

## 6. Capability Matrix

| Feld | Beispiel |
| --- | --- |
| availability | AVAILABLE/PARTIAL/UNAVAILABLE |
| history_start/end | tatsächliche Historie |
| adjustment | raw/split-adjusted/other |
| timezone | Provider-/Marktzeitzone |
| rate_limit | Limit |
| free_tier | yes/no/conditional |
| notes | Sonderfälle |

## 7. Provider-Recherche

| Provider | Stand |
| --- | --- |
| Alpaca | 1–59 Min, 1–23 Hour, 1Day u. a.; US/Crypto-Kandidat |
| Twelve Data | 1H/4H/1D; global; Free Basic 8 Credits/min, 800/day, 3 Märkte |
| yfinance | Daily stark; Intraday historisch begrenzt |
| Alpha Vantage | 25 Requests/day Free Standard |
| CoinGecko | Crypto breit, aber nicht alleinige 5-Jahres-Kernquelle |
| FMP | möglicher weiterer Adapter |

## 8. Verifizierungsstatus

Die bisherige Recherche war Capability-Recherche. Ein credential-basierter Smoke-Test aller 92 Assets wurde noch nicht durchgeführt. Die konkrete Provider-/Symbolmatrix bleibt deshalb bis WP1 offen.

## 9. Quellen

- https://docs.alpaca.markets/us/reference/stockbarsingle-1
- https://twelvedata.com/docs/volatility-indicators/supertrend
- https://support.twelvedata.com/en/articles/5656039-how-to-get-historical-prices
- https://twelvedata.com/pricing
- https://twelvedata.com/stocks
