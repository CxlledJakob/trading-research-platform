"""The fixed 60/20/20 bar split."""

import pytest

from app.domain.research.split import split_counts


def test_counts_floor_and_the_remainder_stays_in_the_test() -> None:
    ten = split_counts(10)
    eleven = split_counts(11)
    four = split_counts(4)

    assert (ten.train, ten.validation, ten.test) == (6, 2, 2)
    assert (eleven.train, eleven.validation, eleven.test) == (6, 2, 3)
    assert (four.train, four.validation, four.test) == (2, 1, 1)
    assert ten.validation_at == 6
    assert ten.test_at == 8


def test_a_short_series_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least 4 daily bars"):
        split_counts(3)
