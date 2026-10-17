"""The local demo series is long enough for the chart indicators."""

from app.domain.market_data.bar import Timeframe
from scripts.seed_demo_chart import build_demo_series


def test_demo_series_is_inactive_and_long_enough_for_sma_200() -> None:
    asset, daily, intraday = build_demo_series()

    assert asset.active is False
    assert asset.symbol == "DEMO"
    assert len(daily) == 260
    assert len(intraday) == 80
    assert daily[0].timestamp < daily[-1].timestamp
    assert {bar.timeframe for bar in daily} == {Timeframe.DAILY}
    assert {bar.timeframe for bar in intraday} == {Timeframe.H4}
    assert all(bar.adjustment.value == "split" for bar in (*daily, *intraday))
    assert all(bar.source == "demo" for bar in (*daily, *intraday))
