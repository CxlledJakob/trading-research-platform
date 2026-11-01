"""Curated starter taxonomy for the stored catalog.

Country is the listing region, as in the research universe, so ASML and
TSMC stay US. Exchange is the venue of the stored series; an index or a
coin has none. Sector and industry use a short German form of GICS. An ETF
takes the sector of its focus, an index is the broad market.

A name is given only where the stored name is still the bare symbol.
"""

from __future__ import annotations

from dataclasses import dataclass

_IT = "Informationstechnologie"
_COMM = "Kommunikation"
_CYCLICAL = "Zyklischer Konsum"
_STAPLES = "Basiskonsum"
_HEALTH = "Gesundheit"
_FINANCE = "Finanzen"
_INDUSTRY = "Industrie"
_ENERGY = "Energie"
_MARKET = "Breiter Markt"
_CRYPTO = "Krypto"
_DEFENSE = "Luftfahrt und Verteidigung"

# symbol, name for a bare symbol, country, exchange, sector, industry
_ROWS: tuple[tuple[str, str | None, str | None, str | None, str, str], ...] = (
    ("AAPL", None, "US", "NASDAQ", _IT, "Technologie-Hardware"),
    ("ADBE", None, "US", "NASDAQ", _IT, "Software"),
    ("AMD", None, "US", "NASDAQ", _IT, "Halbleiter"),
    ("AMZN", None, "US", "NASDAQ", _CYCLICAL, "Onlinehandel"),
    ("ARM", "Arm Holdings", "US", "NASDAQ", _IT, "Halbleiter"),
    ("ASML", None, "US", "NASDAQ", _IT, "Halbleiterausrüstung"),
    ("AVGO", None, "US", "NASDAQ", _IT, "Halbleiter"),
    ("BABA", None, "US", "NYSE", _CYCLICAL, "Onlinehandel"),
    ("BAYN", "Bayer", "DE", "XETRA", _HEALTH, "Pharma"),
    ("BIDU", None, "US", "NASDAQ", _COMM, "Interaktive Medien"),
    ("CAT", None, "US", "NYSE", _INDUSTRY, "Maschinenbau"),
    ("CBK", "Commerzbank", "DE", "XETRA", _FINANCE, "Banken"),
    ("COIN", "Coinbase", "US", "NASDAQ", _FINANCE, "Kapitalmärkte"),
    ("COST", None, "US", "NASDAQ", _STAPLES, "Einzelhandel"),
    ("CRWD", "CrowdStrike", "US", "NASDAQ", _IT, "Software"),
    ("DUOL", "Duolingo", "US", "NASDAQ", _CYCLICAL, "Bildung"),
    ("EVD", "CTS Eventim", "DE", "XETRA", _COMM, "Unterhaltung"),
    ("GE", None, "US", "NYSE", _INDUSTRY, _DEFENSE),
    ("GOOG", None, "US", "NASDAQ", _COMM, "Interaktive Medien"),
    ("GS", None, "US", "NYSE", _FINANCE, "Kapitalmärkte"),
    ("INTC", None, "US", "NASDAQ", _IT, "Halbleiter"),
    ("ISRG", None, "US", "NASDAQ", _HEALTH, "Medizintechnik"),
    ("JD", None, "US", "NASDAQ", _CYCLICAL, "Onlinehandel"),
    ("JNJ", None, "US", "NYSE", _HEALTH, "Pharma"),
    ("KO", None, "US", "NYSE", _STAPLES, "Getränke"),
    ("LLY", None, "US", "NYSE", _HEALTH, "Pharma"),
    ("LMT", None, "US", "NYSE", _INDUSTRY, _DEFENSE),
    ("MA", None, "US", "NYSE", _FINANCE, "Zahlungsdienste"),
    ("MCD", None, "US", "NYSE", _CYCLICAL, "Restaurants"),
    ("META", None, "US", "NASDAQ", _COMM, "Interaktive Medien"),
    ("MSFT", None, "US", "NASDAQ", _IT, "Software"),
    ("MU", None, "US", "NASDAQ", _IT, "Halbleiter"),
    ("NETFLIX", None, "US", "NASDAQ", _COMM, "Unterhaltung"),
    ("NIO", None, "US", "NYSE", _CYCLICAL, "Automobile"),
    ("NKE", None, "US", "NYSE", _CYCLICAL, "Bekleidung"),
    ("NVDA", None, "US", "NASDAQ", _IT, "Halbleiter"),
    ("NVO", None, "US", "NYSE", _HEALTH, "Pharma"),
    ("ORCL", None, "US", "NYSE", _IT, "Software"),
    ("PANW", None, "US", "NASDAQ", _IT, "Software"),
    ("PEP", None, "US", "NASDAQ", _STAPLES, "Getränke"),
    ("PLTR", "Palantir", "US", "NASDAQ", _IT, "Software"),
    ("PYPL", None, "US", "NASDAQ", _FINANCE, "Zahlungsdienste"),
    ("QCOM", None, "US", "NASDAQ", _IT, "Halbleiter"),
    ("RENK", "Renk Group", "DE", "XETRA", _INDUSTRY, _DEFENSE),
    ("RTX", None, "US", "NYSE", _INDUSTRY, _DEFENSE),
    ("SBUX", None, "US", "NASDAQ", _CYCLICAL, "Restaurants"),
    ("SE", "Sea Limited", "US", "NYSE", _CYCLICAL, "Onlinehandel"),
    ("SHOP", None, "US", "NASDAQ", _IT, "Software"),
    ("SIE", "Siemens", "DE", "XETRA", _INDUSTRY, "Industriekonglomerat"),
    ("SNOW", "Snowflake", "US", "NYSE", _IT, "Software"),
    ("SNPS", None, "US", "NASDAQ", _IT, "Software"),
    ("SPOT", "Spotify", "US", "NYSE", _COMM, "Unterhaltung"),
    ("TSLA", None, "US", "NASDAQ", _CYCLICAL, "Automobile"),
    ("TSM", None, "US", "NYSE", _IT, "Halbleiter"),
    ("UNH", None, "US", "NYSE", _HEALTH, "Krankenversicherung"),
    ("UPS", None, "US", "NYSE", _INDUSTRY, "Logistik"),
    ("V", None, "US", "NYSE", _FINANCE, "Zahlungsdienste"),
    ("WMT", None, "US", "NASDAQ", _STAPLES, "Einzelhandel"),
    ("XOM", None, "US", "NYSE", _ENERGY, "Öl und Gas"),
    ("SCHD", None, "US", "NYSE Arca", _MARKET, "Dividendenwerte"),
    ("SMH", None, "US", "NASDAQ", _IT, "Halbleiter"),
    ("CAC40", "CAC 40", "FR", None, _MARKET, "Großwerte"),
    ("DAX", None, "DE", None, _MARKET, "Großwerte"),
    ("DJI", "Dow Jones Industrial Average", "US", None, _MARKET, "Großwerte"),
    ("FTSE100", "FTSE 100", "GB", None, _MARKET, "Großwerte"),
    ("HSI", "Hang Seng", "HK", None, _MARKET, "Großwerte"),
    ("NDX", None, "US", None, _MARKET, "Technologielastig"),
    ("NIKKEI225", "Nikkei 225", "JP", None, _MARKET, "Großwerte"),
    ("RUT", "Russell 2000", "US", None, _MARKET, "Nebenwerte"),
    ("SPX", None, "US", None, _MARKET, "Großwerte"),
    ("STOXX50", "Euro Stoxx 50", "EU", None, _MARKET, "Großwerte"),
    ("ADA", "Cardano", None, None, _CRYPTO, "Layer 1"),
    ("BNB", None, None, None, _CRYPTO, "Börsen-Token"),
    ("BTC", None, None, None, _CRYPTO, "Layer 1"),
    ("DOGE", "Dogecoin", None, None, _CRYPTO, "Meme-Coin"),
    ("ETH", None, None, None, _CRYPTO, "Layer 1"),
    ("SOL", "Solana", None, None, _CRYPTO, "Layer 1"),
    ("XRP", None, None, None, _CRYPTO, "Zahlungsnetzwerk"),
)


@dataclass(frozen=True, slots=True)
class StarterTaxonomy:
    """Starter values for one symbol."""

    symbol: str
    name: str | None
    country: str | None
    exchange: str | None
    sector: str
    industry: str


def starter_taxonomy() -> tuple[StarterTaxonomy, ...]:
    """Return the starter rows in list order."""
    return tuple(StarterTaxonomy(*row) for row in _ROWS)
