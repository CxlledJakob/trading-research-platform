# Trading Research Platform – Asset Master, Market Data & Provider Specification V2

Datenuniversum, Deep Research und Data Health

Version 3.0 · 19.10.2026

> Textabschrift von `04_Asset_Master_MarketData_Provider_Specification_V2_0.docx`. Maßgeblich ist die Word-Datei.

## 1. V2 Universe

V1: 92 Assets (62 Stocks, 10 Indices, 13 ETFs, 7 Crypto). V2: ca. 30–50 datenstarke, liquide Assets. User-added Assets bleiben außerhalb V2.

## 2. Deep Research

| Asset | Rolle | Ziel |
|---|---|---|
| Nasdaq | Equity/Index Deep Research | Daily 10y+, 4H 3–5y+, 1H; Minute soweit free/belastbar |
| Bitcoin | Crypto Deep Research | Daily tief, 4H/1H; Minute soweit free/belastbar |
| S&P 500 | Benchmark/Research | Daily 10y+, 4H 3–5y+, 1H; Minute soweit free/belastbar |

## 3. Asset Master

| Feld | Regel |
|---|---|
| asset_id | immutable |
| symbol | canonical |
| name | full UI name |
| asset_type | STOCK/INDEX/ETF/CRYPTO |
| exchange/country | falls verfügbar |
| currency | Instrumentwährung |
| sector | falls verfügbar |
| ISIN/WKN | falls verfügbar |
| research_enabled | V2 flag |
| optimization_enabled | V2 flag |
| deep_intraday_enabled | V2 flag |

## 4. Historie

| Timeframe | Ziel |
|---|---|
| Daily | möglichst 10 Jahre |
| 4H | ca. 3–5 Jahre, wo belastbar |
| 1H | gezielt |
| Minute | nur Deep Assets |

## 5. Provider

- Mindestens ein Free-Pfad für relevante Crypto.
- Mindestens ein Free-Pfad für Indices/ETFs.
- Mindestens ein Free-Pfad für US Stocks.
- Adapter + Capability Matrix.
- Kein stiller Providerwechsel während Research Run.
- Nicht verfügbar → NOT_AVAILABLE.
- Lokaler Cache/Parquet.
- Adjustment Status dokumentieren.

## 6. Data Health

| Check | Inhalt |
|---|---|
| Coverage | Start/Ende, erwartete vs tatsächliche Bars |
| Freshness | letzter Bar/Update |
| Bar Count | Anzahl |
| OHLC | Konsistenz |
| Chronology | Sortierung |
| Duplicates | doppelte Timestamps |
| Gaps | fehlende Bars |
| Timeframe | native/derived |
| Timezone | UTC |
| Adjustment | Status |
| Mapping | Provider Symbol ↔ asset_id |
| Incremental | Update fortsetzbar |

## 7. Status

OK / WARNING / ERROR / NOT_AVAILABLE. Research-/Optimization-Eligibility wird aus Capability + Health abgeleitet.

## 8. Acceptance

- Symbol erreichbar?
- Asset-Typ korrekt?
- Name/Metadata korrekt?
- Daily ausreichend?
- 4H ausreichend?
- 1H ausreichend?
- Minute für Deep Asset?
- OHLC validiert?
- UTC korrekt?
- Adjustment dokumentiert?
- Incremental Update möglich?
- Capability Matrix dokumentiert?

## 9. V1 Regression Targets

- BAYN/CBK Daily OHLC Validation nicht abschwächen.
- 13 fehlende 4H Mappings als Capability Gap behandeln.
- ADA/BNB/XRP Provider-Rejection explizit behandeln.
- Globaler Request Lock nicht als Dauerlösung für lange Research Jobs.
