"""Candidate sources for the optimizer runner.

A search hands out batches of numbered candidates and learns the results of
each batch before it hands out the next. The grid hands out the whole grid
at once. TPE hands out batches of eight, so its proposals depend on the
seed and the results only, never on the number of worker processes. TPE
learns from the objective score under the constraints; the score ranks
within the job, so every batch scores all finished candidates again.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from decimal import Decimal

from app.domain.research.objective import Constraint, Metric, Objective
from app.domain.research.parameters import ParameterSet, ParameterSpace
from app.domain.research.scoring import Metrics, loss, score
from app.domain.research.tpe import TpeSampler
from app.infrastructure.storage.optimizations import StoredCandidate

TPE_BATCH = 8

Batch = list[tuple[int, ParameterSet]]

_METRICS = {metric.value: metric for metric in Metric}


def parsed_metrics(text: str | None) -> Metrics:
    """Metrics from one stored JSON object. Missing text means no metrics."""
    if text is None:
        return {}
    return {
        _METRICS[name]: None if value is None else Decimal(value)
        for name, value in json.loads(text).items()
        if name in _METRICS
    }


def metric_values(row: StoredCandidate) -> Metrics:
    """Metrics of a stored candidate; a failed candidate has none."""
    return parsed_metrics(row.metrics)


class GridSearch:
    def __init__(self, grid: ParameterSpace) -> None:
        self._grid = grid

    def batches(self) -> Iterator[Batch]:
        yield list(enumerate(self._grid.candidates()))

    def tell(self, rows: Sequence[StoredCandidate]) -> None:
        return None


class TpeSearch:
    def __init__(
        self,
        grid: ParameterSpace,
        budget: int,
        seed: int,
        objective: Objective,
        constraints: tuple[Constraint, ...],
    ) -> None:
        self._sampler = TpeSampler(grid, seed)
        self._budget = budget
        self._objective = objective
        self._constraints = constraints
        self._results: list[tuple[int, Metrics]] = []
        self._taken: list[ParameterSet] = []

    def batches(self) -> Iterator[Batch]:
        while len(self._taken) < self._budget:
            count = min(TPE_BATCH, self._budget - len(self._taken))
            first = len(self._taken)
            proposals = self._sampler.propose(self._history(), self._taken, count)
            self._taken.extend(proposals)
            yield [(first + offset, values) for offset, values in enumerate(proposals)]

    def tell(self, rows: Sequence[StoredCandidate]) -> None:
        for row in sorted(rows, key=lambda item: item.candidate):
            self._results.append((row.candidate, metric_values(row)))

    def _history(self) -> list[tuple[ParameterSet, float | None]]:
        scored = score(self._objective, self._constraints, self._results)
        return [(self._taken[item.candidate], loss(item)) for item in scored]
