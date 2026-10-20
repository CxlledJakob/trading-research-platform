"""Grid search pieces: train part, narrowing, size limit, and ranking."""

from decimal import Decimal

import pytest

from app.domain.research.grid import (
    MAX_CANDIDATES,
    Range,
    check_size,
    narrow,
    rank,
    train_count,
)
from app.domain.research.objective import Direction
from app.domain.research.parameters import Parameter, ParameterSpace


def _space() -> ParameterSpace:
    return ParameterSpace(
        (
            Parameter.integer("period", 20, 10, 50, 5),
            Parameter.decimal("level", "95", "50", "150", "5"),
            Parameter.boolean("filter", True),
        )
    )


def test_train_part_is_sixty_percent_rounded_down() -> None:
    assert train_count(10) == 6
    assert train_count(11554) == 6932
    assert train_count(4) == 2
    with pytest.raises(ValueError, match="at least two"):
        train_count(3)


def test_no_ranges_keep_the_version_space() -> None:
    assert narrow(_space(), ()) == _space()


def test_ranges_narrow_on_the_version_grid() -> None:
    narrowed = narrow(
        _space(),
        (
            Range("period", minimum="30", maximum="40"),
            Range("level", minimum="90", maximum="120", step="10"),
            Range("filter", enabled=False),
        ),
    )

    period = narrowed.get("period")
    level = narrowed.get("level")
    assert period.all_values() == (30, 35, 40)
    assert period.default == 30
    assert level.all_values() == (
        Decimal("90"),
        Decimal("100"),
        Decimal("110"),
        Decimal("120"),
    )
    assert level.default == Decimal("90")
    assert narrowed.get("filter").search_values() == (True,)
    assert narrowed.size() == 12
    assert narrowed.is_within(_space())


def test_a_default_on_the_narrowed_grid_stays() -> None:
    narrowed = narrow(_space(), (Range("level", minimum="85", maximum="105"),))

    assert narrowed.get("level").default == Decimal("95")


def test_disabled_numeric_parameter_keeps_its_default() -> None:
    narrowed = narrow(_space(), (Range("period", enabled=False),))

    assert narrowed.get("period").search_values() == (20,)
    assert narrowed.get("period").all_values() == _space().get("period").all_values()


@pytest.mark.parametrize(
    ("item", "message"),
    [
        (Range("level", minimum="52", maximum="147"), "leave the grid"),
        (Range("level", step="2.5"), "leave the grid"),
        (Range("level", step="7"), "step grid"),
        (Range("level", minimum="40"), "leave the grid"),
        (Range("level", minimum="120", maximum="100"), "minimum must not exceed"),
        (Range("period", minimum="1.5"), "not an integer"),
        (Range("missing"), "unknown parameter"),
    ],
)
def test_ranges_outside_the_version_are_rejected(item: Range, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        narrow(_space(), (item,))


def test_a_parameter_may_appear_once() -> None:
    with pytest.raises(ValueError, match="twice"):
        narrow(_space(), (Range("level"), Range("level")))


def test_size_needs_two_candidates_and_respects_the_limit() -> None:
    single = ParameterSpace((Parameter.integer("period", 20, 20, 20),))
    wide = ParameterSpace((Parameter.integer("period", 1, 1, MAX_CANDIDATES + 1),))
    exact = ParameterSpace((Parameter.integer("period", 1, 1, MAX_CANDIDATES),))

    with pytest.raises(ValueError, match="at least two"):
        check_size(single)
    with pytest.raises(ValueError, match="exceed the limit of 5000"):
        check_size(wide)
    assert check_size(exact) == MAX_CANDIDATES


def test_rank_orders_by_direction_with_missing_values_last() -> None:
    scores = [
        (0, Decimal("1")),
        (1, None),
        (2, Decimal("3")),
        (3, Decimal("3")),
        (4, Decimal("-2")),
    ]

    assert rank(scores, Direction.MAXIMIZE) == (2, 3, 0, 4, 1)
    assert rank(scores, Direction.MINIMIZE) == (4, 0, 2, 3, 1)
