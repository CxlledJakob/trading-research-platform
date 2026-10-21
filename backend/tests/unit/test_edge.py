"""Sign randomization of a closed-trade list."""

from decimal import Decimal

import pytest

from app.domain.research.edge import randomize


def test_two_losses_are_matched_by_every_draw() -> None:
    result = randomize((Decimal(-10), Decimal(-10)), Decimal(10000), 1)
    again = randomize((Decimal(-10), Decimal(-10)), Decimal(10000), 1)

    assert result.observed == Decimal(9980)
    assert result.at_least_as_good == Decimal(1)
    assert result.null_ending.minimum == Decimal(9980)
    assert result.null_ending.maximum == Decimal(10020)
    assert result.null_ending.minimum <= result.null_ending.p50
    assert sum(item.count for item in result.bins) == 5000
    assert result == again


def test_two_wins_are_rare_under_the_null() -> None:
    result = randomize((Decimal(10), Decimal(10)), Decimal(10000), 1)

    assert result.observed == Decimal(10020)
    assert result.null_ending.maximum == result.observed
    assert result.null_ending.minimum == Decimal(9980)
    assert Decimal("0.20") <= result.at_least_as_good <= Decimal("0.30")


def test_fewer_than_two_trades_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least 2 closed trades"):
        randomize((Decimal(10),), Decimal(10000), 0)


def test_a_flat_sample_is_one_bin() -> None:
    result = randomize((Decimal(0), Decimal(0)), Decimal(10000), 0)

    assert result.observed == Decimal(10000)
    assert result.at_least_as_good == Decimal(1)
    assert result.bins == (result.bins[0],)
    assert result.bins[0].count == 5000
    assert result.null_ending.maximum == result.null_ending.minimum
