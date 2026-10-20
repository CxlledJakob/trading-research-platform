"""Objective score, constraint status, and recommendation of candidates.

Each objective term ranks the candidates of one job by its metric: the worst
candidate gets 0, the best 1, ties share the mean of their places, and a
candidate without a value counts as the worst. The score is the weighted
mean of these ranks, so it lies between 0 and 1 for every metric scale. It
depends on the other candidates of the job and compares candidates within
one job only.

A candidate is valid when it satisfies every constraint; an undefined
constraint counts as not satisfied. The ranking puts the valid candidates
first, each part by score, ties by candidate number.

The recommended candidate is one of the valid candidates among the top five:
the one whose neighbourhood on the grid scores best. The neighbourhood is
the candidate and every tested candidate that differs in one parameter by
one grid step; an invalid neighbour counts with score 0. A stable plateau
wins over a single peak.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.domain.research.objective import (
    Constraint,
    ConstraintStatus,
    Direction,
    Metric,
    Objective,
    check_constraints,
)
from app.domain.research.parameters import ParameterSet, ParameterSpace

Metrics = Mapping[Metric, Decimal | None]


@dataclass(frozen=True, slots=True)
class Scored:
    candidate: int
    score: Decimal
    statuses: tuple[ConstraintStatus, ...]

    @property
    def valid(self) -> bool:
        return all(status is ConstraintStatus.SATISFIED for status in self.statuses)


@dataclass(frozen=True, slots=True)
class Recommendation:
    """``basis`` is ``plateau`` for a full-period run and ``validation`` when
    the middle 20 % selected the candidate."""

    candidate: int
    stability: Decimal | None = None
    neighbours: int | None = None
    basis: str = "plateau"
    validation_score: Decimal | None = None


def percentile_ranks(
    values: Sequence[Decimal | None], direction: Direction
) -> list[Decimal]:
    """0 for the worst value, 1 for the best; a missing value is the worst."""
    count = len(values)
    present = sorted(value for value in values if value is not None)
    missing = count - len(present)
    if count == 1:
        return [Decimal(0) if values[0] is None else Decimal(1)]
    ranks: list[Decimal] = []
    for value in values:
        if value is None:
            ranks.append(Decimal(0))
            continue
        below = bisect_left(present, value)
        above = len(present) - bisect_right(present, value)
        equal = len(present) - below - above
        worse = below if direction is Direction.MAXIMIZE else above
        place = missing + worse + Decimal(equal - 1) / 2
        ranks.append(place / (count - 1))
    return ranks


def score(
    objective: Objective,
    constraints: tuple[Constraint, ...],
    rows: Sequence[tuple[int, Metrics]],
) -> tuple[Scored, ...]:
    """Score and constraint status of each candidate, in the given order."""
    total_weight = sum((term.weight for term in objective.terms), Decimal(0))
    sums = [Decimal(0)] * len(rows)
    for term in objective.terms:
        ranks = percentile_ranks(
            [metrics.get(term.metric) for _, metrics in rows], term.direction
        )
        for index, rank in enumerate(ranks):
            sums[index] += term.weight * rank
    return tuple(
        Scored(
            candidate,
            sums[index] / total_weight,
            check_constraints(constraints, metrics),
        )
        for index, (candidate, metrics) in enumerate(rows)
    )


def ranked(scored: Sequence[Scored]) -> tuple[Scored, ...]:
    """Valid candidates first, each part by score, ties by candidate number."""
    return tuple(
        sorted(scored, key=lambda item: (not item.valid, -item.score, item.candidate))
    )


def loss(item: Scored) -> float:
    """Loss for the search: every valid candidate ranks before every invalid one."""
    return (0.0 if item.valid else 2.0) - float(item.score)


def recommend(
    top: Sequence[Scored],
    scored: Sequence[Scored],
    values: Mapping[int, ParameterSet],
    grid: ParameterSpace,
) -> Recommendation | None:
    """The valid candidate of ``top`` with the best neighbourhood score."""
    by_candidate = {item.candidate: item for item in scored}
    tested = {candidate_values: number for number, candidate_values in values.items()}
    best: Recommendation | None = None
    for item in top:
        if not item.valid or item.candidate not in values:
            continue
        found = [
            by_candidate[tested[neighbour]]
            for neighbour in neighbours(grid, values[item.candidate])
            if neighbour in tested and tested[neighbour] in by_candidate
        ]
        scores = [item.score] + [
            near.score if near.valid else Decimal(0) for near in found
        ]
        stability = sum(scores, Decimal(0)) / len(scores)
        if best is None or stability > best.stability:
            best = Recommendation(item.candidate, stability, len(found))
    return best


def recommend_validation(
    top: Sequence[Scored], validation: Mapping[int, Scored]
) -> Recommendation | None:
    """The train-valid candidate of ``top`` with the best validation score.

    ``top`` is in train rank order. A candidate without a validation result,
    or one that breaks a constraint there, is skipped. A tie keeps the better
    train rank.
    """
    best: Recommendation | None = None
    for item in top:
        checked = validation.get(item.candidate)
        if not item.valid or checked is None or not checked.valid:
            continue
        if best is None or (
            best.validation_score is not None and checked.score > best.validation_score
        ):
            best = Recommendation(
                item.candidate, basis="validation", validation_score=checked.score
            )
    return best


def neighbours(grid: ParameterSpace, values: ParameterSet) -> Iterator[ParameterSet]:
    """Candidates that differ in one parameter by one step of the grid."""
    current = values.as_dict()
    for parameter in grid.parameters:
        options = parameter.search_values()
        if len(options) < 2 or parameter.name not in current:
            continue
        position = _position(options, current[parameter.name])
        if position is None:
            continue
        for near in (position - 1, position + 1):
            if 0 <= near < len(options):
                yield ParameterSet.of({**current, parameter.name: options[near]})


def _position(options: Sequence[object], value: object) -> int | None:
    for index, option in enumerate(options):
        if type(option) is type(value) and option == value:
            return index
    return None
