"""Objective score by ranks, constraints, and the plateau recommendation."""

from decimal import Decimal

from app.domain.research.objective import (
    Bound,
    Constraint,
    ConstraintStatus,
    Direction,
    Metric,
    Objective,
    ObjectiveTerm,
)
from app.domain.research.parameters import Parameter, ParameterSet, ParameterSpace
from app.domain.research.scoring import (
    Scored,
    loss,
    neighbours,
    percentile_ranks,
    ranked,
    recommend,
    recommend_validation,
    score,
)

D = Decimal
OK = ConstraintStatus.SATISFIED


def test_ranks_run_from_worst_to_best_and_missing_is_worst() -> None:
    values = [D(1), D(3), D(2), None]

    assert percentile_ranks(values, Direction.MAXIMIZE) == [
        D(1) / 3,
        D(1),
        D(2) / 3,
        D(0),
    ]
    assert percentile_ranks(values, Direction.MINIMIZE)[:3] == [
        D(1),
        D(1) / 3,
        D(2) / 3,
    ]
    assert percentile_ranks([D(5), D(5), D(1)], Direction.MAXIMIZE) == [
        D("0.75"),
        D("0.75"),
        D(0),
    ]
    assert percentile_ranks([D(7)], Direction.MAXIMIZE) == [D(1)]
    assert percentile_ranks([None], Direction.MAXIMIZE) == [D(0)]


def test_score_is_the_weighted_mean_of_ranks() -> None:
    objective = Objective(
        (
            ObjectiveTerm(Metric.RETURN, Direction.MAXIMIZE, D(3)),
            ObjectiveTerm(Metric.MAX_DRAWDOWN, Direction.MINIMIZE, D(1)),
        )
    )
    rows = [
        (0, {Metric.RETURN: D("0.5"), Metric.MAX_DRAWDOWN: D("0.4")}),
        (1, {Metric.RETURN: D("0.1"), Metric.MAX_DRAWDOWN: D("0.1")}),
        (2, {}),
    ]

    scored = score(objective, (), rows)

    assert [item.score for item in scored] == [
        (3 * D(1) + D("0.5")) / 4,
        (3 * D("0.5") + D(1)) / 4,
        D(0),
    ]
    assert all(item.valid for item in scored)


def test_invalid_candidates_rank_after_valid_ones() -> None:
    objective = Objective((ObjectiveTerm(Metric.NET_PROFIT, Direction.MAXIMIZE),))
    limit = (Constraint(Metric.TRADE_COUNT, Bound.AT_LEAST, D(2)),)
    rows = [
        (0, {Metric.NET_PROFIT: D(50), Metric.TRADE_COUNT: D(1)}),
        (1, {Metric.NET_PROFIT: D(10), Metric.TRADE_COUNT: D(3)}),
        (2, {Metric.NET_PROFIT: D(90)}),
        (3, {Metric.NET_PROFIT: D(20), Metric.TRADE_COUNT: D(2)}),
    ]

    order = ranked(score(objective, limit, rows))

    assert [item.candidate for item in order] == [3, 1, 2, 0]
    assert order[2].statuses == (ConstraintStatus.UNDEFINED,)
    assert order[3].statuses == (ConstraintStatus.VIOLATED,)
    losses = [loss(item) for item in order]
    assert losses == sorted(losses)
    assert max(losses[:2]) < min(losses[2:])


def _line() -> tuple[ParameterSpace, dict[int, ParameterSet]]:
    grid = ParameterSpace((Parameter.integer("a", 1, 1, 7),))
    values = {index: candidate for index, candidate in enumerate(grid.candidates())}
    return grid, values


def test_a_plateau_wins_over_a_single_peak() -> None:
    grid, values = _line()
    scores = ["0.85", "0.9", "0.88", "0.1", "0.2", "1", "0.15"]
    scored = [Scored(index, D(text), (OK,)) for index, text in enumerate(scores)]
    top = ranked(scored)[:5]

    chosen = recommend(top, scored, values, grid)

    assert top[0].candidate == 5
    assert chosen is not None
    assert chosen.candidate == 1
    assert chosen.neighbours == 2
    assert chosen.stability == (D("0.85") + D("0.9") + D("0.88")) / 3


def test_invalid_neighbours_count_as_zero_and_invalid_top_is_skipped() -> None:
    grid, values = _line()
    bad = (ConstraintStatus.VIOLATED,)
    scored = [
        Scored(0, D("0.95"), bad),
        Scored(1, D("0.9"), (OK,)),
        Scored(2, D("0.95"), bad),
        Scored(4, D("0.5"), (OK,)),
    ]
    top = ranked(scored)[:5]

    chosen = recommend(top, scored, values, grid)

    assert chosen is not None
    assert chosen.candidate == 4
    assert chosen.neighbours == 0
    assert (
        recommend([item for item in top if not item.valid], scored, values, grid)
        is None
    )


def test_validation_selects_and_keeps_the_train_rank_on_a_tie() -> None:
    top = [
        Scored(1, D("0.9"), (OK,)),
        Scored(2, D("0.4"), (OK,)),
        Scored(3, D("0.8"), (ConstraintStatus.VIOLATED,)),
    ]
    validation = {
        1: Scored(1, D("0.2"), (OK,)),
        2: Scored(2, D("0.7"), (OK,)),
        3: Scored(3, D("1"), (OK,)),
    }

    chosen = recommend_validation(top, validation)
    tied = recommend_validation(
        top, {1: Scored(1, D("0.7"), (OK,)), 2: Scored(2, D("0.7"), (OK,))}
    )

    assert chosen is not None
    assert chosen.candidate == 2
    assert chosen.basis == "validation"
    assert chosen.validation_score == D("0.7")
    assert tied is not None and tied.candidate == 1
    assert (
        recommend_validation(
            top, {2: Scored(2, D("0.7"), (ConstraintStatus.VIOLATED,))}
        )
        is None
    )


def test_neighbours_step_once_in_one_parameter() -> None:
    grid = ParameterSpace(
        (
            Parameter.integer("a", 1, 1, 3),
            Parameter.boolean("b", True),
            Parameter.integer("c", 5, 1, 9, optimizer_enabled=False),
        )
    )
    found = neighbours(grid, ParameterSet.of({"a": 1, "b": True, "c": 5}))

    assert sorted((item["a"], item["b"]) for item in found) == [(1, False), (2, True)]
