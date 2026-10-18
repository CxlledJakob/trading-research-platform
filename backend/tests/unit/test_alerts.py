"""Combined price and indicator alerts on the last bar."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.alerts import AlertRule, Combiner, triggered_at
from app.domain.analysis.conditions import Condition, Operator
from app.domain.analysis.engine import analyze
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Money
from app.domain.quantity import Quantity

_ASSET = AssetId.parse("asset-demo")
_WHEN = datetime(2026, 10, 16, tzinfo=timezone.utc)


def _bar(day: int, close: str) -> Bar:
    return Bar(
        asset_id=_ASSET,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2026, 10, day, tzinfo=timezone.utc),
        open=Money.of(close, "EUR"),
        high=Money.of(close, "EUR"),
        low=Money.of(close, "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def _rule(*conditions: Condition, combiner: Combiner = Combiner.AND) -> AlertRule:
    return AlertRule("alert-1", "Test", _ASSET, combiner, conditions, True)


def test_and_needs_every_condition_on_the_last_bar() -> None:
    series = analyze((_bar(15, "90"), _bar(16, "110"))).series()
    both = _rule(
        Condition("above", "close", Operator.GT, Decimal("100")),
        Condition("below", "close", Operator.LT, Decimal("120")),
    )
    either = _rule(
        Condition("above", "close", Operator.GT, Decimal("100")),
        Condition("tiny", "close", Operator.LT, Decimal("1")),
        combiner=Combiner.OR,
    )
    blocked = _rule(
        Condition("above", "close", Operator.GT, Decimal("100")),
        Condition("tiny", "close", Operator.LT, Decimal("1")),
    )

    assert triggered_at(both, series) == _WHEN
    assert triggered_at(either, series) == _WHEN
    assert triggered_at(blocked, series) is None


def test_warmup_does_not_trigger() -> None:
    series = analyze((_bar(16, "110"),)).series()
    rule = _rule(Condition("trend", "close", Operator.GT, "sma_50"))

    assert triggered_at(rule, series) is None


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValueError, match="unknown alert field"):
        _rule(Condition("volume", "volume", Operator.GT, Decimal("1")))
