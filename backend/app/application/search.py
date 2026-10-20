"""Candidate sources for the optimizer runner.

A search hands out batches of numbered candidates and learns the results of
each batch before it hands out the next. The grid hands out the whole grid
at once. TPE hands out batches of eight, so its proposals depend on the
seed and the results only, never on the number of worker processes.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from decimal import Decimal

from app.domain.research.objective import Direction
from app.domain.research.parameters import ParameterSet, ParameterSpace
from app.domain.research.tpe import TpeSampler
from app.infrastructure.storage.optimizations import StoredCandidate

TPE_BATCH = 8

Batch = list[tuple[int, ParameterSet]]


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
        metric: str,
        direction: Direction,
    ) -> None:
        self._sampler = TpeSampler(grid, seed)
        self._budget = budget
        self._metric = metric
        self._direction = direction
        self._history: list[tuple[ParameterSet, float | None]] = []
        self._taken: list[ParameterSet] = []

    def batches(self) -> Iterator[Batch]:
        while len(self._taken) < self._budget:
            count = min(TPE_BATCH, self._budget - len(self._taken))
            first = len(self._taken)
            proposals = self._sampler.propose(self._history, self._taken, count)
            self._taken.extend(proposals)
            yield [(first + offset, values) for offset, values in enumerate(proposals)]

    def tell(self, rows: Sequence[StoredCandidate]) -> None:
        for row in sorted(rows, key=lambda item: item.candidate):
            self._history.append((self._taken[row.candidate], self._loss(row)))

    def _loss(self, row: StoredCandidate) -> float | None:
        if row.metrics is None:
            return None
        value = json.loads(row.metrics).get(self._metric)
        if value is None:
            return None
        number = float(Decimal(value))
        return -number if self._direction is Direction.MAXIMIZE else number
