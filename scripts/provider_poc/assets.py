"""Starter assets for the WP1 provider probe.

This is research input, not the domain asset master. Ambiguous listings were
removed before the probe. Index ETF names are candidates, not canonical mappings.
"""

from __future__ import annotations

from dataclasses import dataclass

_STOCKS = (
    "AAPL",
    "ADBE",
    "AMD",
    "AMZN",
    "ARM",
    "ASML",
    "AVGO",
    "BABA",
    "BAYN",
    "BIDU",
    "CAT",
    "CBK",
    "COIN",
    "COST",
    "CRWD",
    "DUOL",
    "EVD",
    "GE",
    "GOOG",
    "GS",
    "INTC",
    "ISRG",
    "JD",
    "JNJ",
    "KO",
    "LLY",
    "LMT",
    "MA",
    "MCD",
    "META",
    "MSFT",
    "MU",
    "NETFLIX",
    "NIO",
    "NKE",
    "NVO",
    "NVDA",
    "ORCL",
    "PANW",
    "PEP",
    "PLTR",
    "PYPL",
    "QCOM",
    "RENK",
    "RTX",
    "SBUX",
    "SE",
    "SHOP",
    "SIE",
    "SNOW",
    "SNPS",
    "SPOT",
    "TSLA",
    "TSM",
    "UNH",
    "UPS",
    "V",
    "WMT",
    "XOM",
)
_XETRA = frozenset({"BAYN", "CBK", "EVD", "RENK", "SIE"})
_XETRA_YAHOO = {"RENK": "R3NK.DE"}
_ETFS = ("SCHD", "SMH")
_CRYPTOS = ("BTC", "ETH", "SOL", "XRP", "DOGE", "ADA", "BNB")
_INDEX_PROXIES = {
    "SPX": ("US", "^GSPC", "SPY"),
    "DJI": ("US", "^DJI", "DIA"),
    "NDX": ("US", "^NDX", "QQQ"),
    "RUT": ("US", "^RUT", "IWM"),
    "DAX": ("DE", "^GDAXI", "EXS1.DE"),
    "CAC40": ("EU", "^FCHI", "CAC.PA"),
    "STOXX50": ("EU", "^STOXX50E", "EXW1.DE"),
    "FTSE100": ("EU", "^FTSE", "ISF.L"),
    "HSI": ("HK", "^HSI", "2800.HK"),
    "NIKKEI225": ("JP", "^N225", "1321.T"),
}
_REMOVED = frozenset(
    {
        "FERRARI",
        "LVMH",
        "SMHN",
        "VANGUARD-NA",
        "SPYI",
        "CNDX",
        "CSPX",
        "FWRA",
        "IUIT",
        "VHYL",
        "VUSA",
        "VWCE",
        "WTAI",
        "XDWT",
    }
)


@dataclass(frozen=True, slots=True)
class StarterAsset:
    """One row of the starter universe."""

    symbol: str
    asset_type: str
    listing_region: str
    yfinance_symbol: str
    index_proxy_candidate: str | None = None


def starter_assets() -> tuple[StarterAsset, ...]:
    """Return the starter universe in stable order."""
    assets: list[StarterAsset] = []
    for symbol in _INDEX_PROXIES:
        region, yfinance_symbol, proxy = _INDEX_PROXIES[symbol]
        assets.append(
            StarterAsset(
                symbol=symbol,
                asset_type="INDEX",
                listing_region=region,
                yfinance_symbol=yfinance_symbol,
                index_proxy_candidate=proxy,
            )
        )
    for symbol in _STOCKS:
        region = "DE" if symbol in _XETRA else "US"
        if symbol == "NETFLIX":
            yfinance_symbol = "NFLX"
        elif symbol in _XETRA_YAHOO:
            yfinance_symbol = _XETRA_YAHOO[symbol]
        elif region == "DE":
            yfinance_symbol = f"{symbol}.DE"
        else:
            yfinance_symbol = symbol
        assets.append(
            StarterAsset(
                symbol=symbol,
                asset_type="STOCK",
                listing_region=region,
                yfinance_symbol=yfinance_symbol,
            )
        )
    for symbol in _ETFS:
        assets.append(
            StarterAsset(
                symbol=symbol,
                asset_type="ETF",
                listing_region="US",
                yfinance_symbol=symbol,
            )
        )
    for symbol in _CRYPTOS:
        assets.append(
            StarterAsset(
                symbol=symbol,
                asset_type="CRYPTO",
                listing_region="CRYPTO",
                yfinance_symbol=f"{symbol}-USD",
            )
        )
    return tuple(assets)


def removed_symbols() -> frozenset[str]:
    """Symbols dropped because the listing was not unambiguous."""
    return _REMOVED
