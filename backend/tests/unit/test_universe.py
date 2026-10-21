"""The curated research universe."""

from app.domain.assets.universe import research_universe


def test_the_confirmed_universe_has_fifty_two_members() -> None:
    members = research_universe()
    symbols = [item.symbol for item in members]

    assert len(symbols) == 52
    assert symbols == sorted(set(symbols))
    assert {item.symbol for item in members if item.deep_intraday} == {
        "BTC",
        "NDX",
        "SPX",
    }
    by_symbol = {item.symbol: item for item in members}
    assert by_symbol["AAPL"].name == "Apple"
    assert by_symbol["AAPL"].country == "US"
    assert by_symbol["DAX"].country == "DE"
    assert by_symbol["BTC"].country is None
    assert by_symbol["ETH"].deep_intraday is False
