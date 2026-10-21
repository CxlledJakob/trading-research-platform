"""The curated V2 research universe.

Membership is a fixed list. An asset outside it stays stored and keeps
``research_enabled`` false. Country is the listing region already used for
the starter data, not the company headquarters.
"""

from __future__ import annotations

from dataclasses import dataclass

# symbol, full name, listing country, deep intraday
_ROWS: tuple[tuple[str, str, str | None, bool], ...] = (
    ("AAPL", "Apple", "US", False),
    ("ADBE", "Adobe", "US", False),
    ("AMD", "Advanced Micro Devices", "US", False),
    ("AMZN", "Amazon", "US", False),
    ("ASML", "ASML", "US", False),
    ("AVGO", "Broadcom", "US", False),
    ("BABA", "Alibaba", "US", False),
    ("BIDU", "Baidu", "US", False),
    ("BTC", "Bitcoin", None, True),
    ("CAT", "Caterpillar", "US", False),
    ("COST", "Costco", "US", False),
    ("DAX", "DAX", "DE", False),
    ("ETH", "Ethereum", None, False),
    ("GE", "GE Aerospace", "US", False),
    ("GOOG", "Alphabet", "US", False),
    ("GS", "Goldman Sachs", "US", False),
    ("INTC", "Intel", "US", False),
    ("ISRG", "Intuitive Surgical", "US", False),
    ("JD", "JD.com", "US", False),
    ("JNJ", "Johnson & Johnson", "US", False),
    ("KO", "Coca-Cola", "US", False),
    ("LLY", "Eli Lilly", "US", False),
    ("LMT", "Lockheed Martin", "US", False),
    ("MA", "Mastercard", "US", False),
    ("MCD", "McDonald's", "US", False),
    ("META", "Meta Platforms", "US", False),
    ("MSFT", "Microsoft", "US", False),
    ("MU", "Micron", "US", False),
    ("NDX", "Nasdaq-100", "US", True),
    ("NETFLIX", "Netflix", "US", False),
    ("NKE", "Nike", "US", False),
    ("NVDA", "Nvidia", "US", False),
    ("NVO", "Novo Nordisk", "US", False),
    ("ORCL", "Oracle", "US", False),
    ("PANW", "Palo Alto Networks", "US", False),
    ("PEP", "PepsiCo", "US", False),
    ("PYPL", "PayPal", "US", False),
    ("QCOM", "Qualcomm", "US", False),
    ("RTX", "RTX", "US", False),
    ("SBUX", "Starbucks", "US", False),
    ("SCHD", "Schwab US Dividend Equity ETF", "US", False),
    ("SHOP", "Shopify", "US", False),
    ("SMH", "VanEck Semiconductor ETF", "US", False),
    ("SNPS", "Synopsys", "US", False),
    ("SPX", "S&P 500", "US", True),
    ("TSLA", "Tesla", "US", False),
    ("TSM", "TSMC", "US", False),
    ("UNH", "UnitedHealth", "US", False),
    ("UPS", "UPS", "US", False),
    ("V", "Visa", "US", False),
    ("WMT", "Walmart", "US", False),
    ("XOM", "Exxon Mobil", "US", False),
)


@dataclass(frozen=True, slots=True)
class UniverseMember:
    """One curated asset."""

    symbol: str
    name: str
    country: str | None
    deep_intraday: bool


def research_universe() -> tuple[UniverseMember, ...]:
    """Return the curated members in symbol order."""
    return tuple(
        UniverseMember(symbol, name, country, deep)
        for symbol, name, country, deep in _ROWS
    )
