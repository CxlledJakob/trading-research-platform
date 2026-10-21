"""Bootstrap of a two-trade sequence."""

from decimal import Decimal

import pytest

from app.domain.research.montecarlo import SIMULATIONS, bootstrap


def test_two_trades_span_the_four_possible_endings() -> None:
    result = bootstrap((Decimal(10), Decimal(-10)), Decimal(10000), seed=1)
    again = bootstrap((Decimal(10), Decimal(-10)), Decimal(10000), seed=1)

    assert result == again
    assert result.simulations == SIMULATIONS
    assert result.trades == 2
    assert result.starting == Decimal(10000)
    assert result.ending.minimum == Decimal(9980)
    assert result.ending.maximum == Decimal(10020)
    assert result.ending.p05 <= result.ending.p50 <= result.ending.p95
    assert result.max_drawdown.minimum == Decimal(0)
    assert result.max_drawdown.maximum == Decimal("0.002")
    assert Decimal("0.20") < result.loss_probability < Decimal("0.30")
    assert sum(item.count for item in result.bins) == SIMULATIONS


def test_fewer_than_two_trades_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least 2"):
        bootstrap((Decimal(10),), Decimal(10000), seed=0)


def test_a_flat_sample_is_one_bin() -> None:
    result = bootstrap((Decimal(0), Decimal(0)), Decimal(10000), seed=0)

    assert result.ending.minimum == result.ending.maximum == Decimal(10000)
    assert result.loss_probability == Decimal(0)
    assert result.max_drawdown.maximum == Decimal(0)
    assert result.bins == (result.bins[0],)
    assert result.bins[0].count == SIMULATIONS
