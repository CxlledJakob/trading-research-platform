"""Tree-structured Parzen estimator over a finite parameter grid.

The search follows the default independent TPE of Optuna. The first
candidates are drawn at random. After that the finished candidates are
split by loss: the best ``min(ceil(0.1 * n), 25)`` form the good group, the
rest the bad group. Candidates without a loss count as worst. For each
parameter one density is fitted to each group, 24 values are drawn from the
good density, and the value with the highest ratio of good to bad density
wins.

A numeric parameter is searched by its position on the grid. Each finished
value is a normal kernel, discretized to whole positions and truncated to
the grid; its width is the larger gap to its neighbours, clipped between
range / min(100, n + 1) and the range. A wide prior kernel in the middle of
the range keeps every position possible. A choice parameter uses counts
plus a uniform prior. A parameter the optimizer leaves fixed keeps its
value.

Every candidate is new: a proposal already taken is drawn again, then a
random new candidate is used. The random generator is seeded, so the same
seed and the same losses give the same proposals.
"""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Sequence
from statistics import NormalDist

from app.domain.research.parameters import (
    ParameterKind,
    ParameterSet,
    ParameterSpace,
    ParameterValue,
)

STARTUP = 10
EI_CANDIDATES = 24
PRIOR_WEIGHT = 1.0
_RETRIES = 32
_RANDOM_TRIES = 1000
_NORMAL = NormalDist()
_EDGE = 1e-12


def good_count(finished: int) -> int:
    return min(math.ceil(0.1 * finished), 25)


class TpeSampler:
    def __init__(
        self,
        space: ParameterSpace,
        seed: int,
        *,
        startup: int = STARTUP,
        ei_candidates: int = EI_CANDIDATES,
    ) -> None:
        self._space = space
        self._rng = random.Random(seed)
        self._startup = startup
        self._ei_candidates = ei_candidates
        self._grids = [parameter.search_values() for parameter in space.parameters]
        self._positions = [
            {_key(value): index for index, value in enumerate(grid)}
            for grid in self._grids
        ]
        self._choice = [
            parameter.kind is ParameterKind.CHOICE for parameter in space.parameters
        ]

    def propose(
        self,
        history: Sequence[tuple[ParameterSet, float | None]],
        taken: Iterable[ParameterSet],
        count: int,
    ) -> list[ParameterSet]:
        """``count`` new candidates. A lower loss is better.

        ``history`` holds the finished candidates in the order they were
        proposed; ``taken`` holds every candidate proposed so far.
        """
        seen = set(taken)
        proposals: list[ParameterSet] = []
        for _ in range(count):
            values = self._one(history, seen)
            seen.add(values)
            proposals.append(values)
        return proposals

    def _one(
        self,
        history: Sequence[tuple[ParameterSet, float | None]],
        seen: set[ParameterSet],
    ) -> ParameterSet:
        if len(history) >= self._startup:
            good, bad = self._split(history)
            for _ in range(_RETRIES):
                values = self._build(
                    [
                        self._sample(index, good, bad)
                        for index in range(len(self._grids))
                    ]
                )
                if values not in seen:
                    return values
        return self._random(seen)

    def _split(
        self, history: Sequence[tuple[ParameterSet, float | None]]
    ) -> tuple[list[list[int]], list[list[int]]]:
        order = sorted(
            range(len(history)),
            key=lambda at: (
                history[at][1] is None,
                0.0 if history[at][1] is None else history[at][1],
                at,
            ),
        )
        cut = good_count(len(history))
        good = [self._row(history[at][0]) for at in order[:cut]]
        bad = [self._row(history[at][0]) for at in order[cut:]]
        return _columns(good, len(self._grids)), _columns(bad, len(self._grids))

    def _row(self, values: ParameterSet) -> list[int]:
        assigned = values.as_dict()
        return [
            self._positions[index][_key(assigned[parameter.name])]
            for index, parameter in enumerate(self._space.parameters)
        ]

    def _sample(self, index: int, good: list[list[int]], bad: list[list[int]]) -> int:
        size = len(self._grids[index])
        if size == 1:
            return 0
        if self._choice[index]:
            good_density = _Counts(good[index], size)
            bad_density = _Counts(bad[index], size)
        else:
            good_density = _Parzen(good[index], size)
            bad_density = _Parzen(bad[index], size)
        best = -1
        best_score = -math.inf
        for _ in range(self._ei_candidates):
            position = good_density.sample(self._rng)
            score = good_density.log_pdf(position) - bad_density.log_pdf(position)
            if score > best_score:
                best, best_score = position, score
        return best

    def _random(self, seen: set[ParameterSet]) -> ParameterSet:
        for _ in range(_RANDOM_TRIES):
            values = self._build(
                [self._rng.randrange(len(grid)) for grid in self._grids]
            )
            if values not in seen:
                return values
        for values in self._space.candidates():
            if values not in seen:
                return values
        raise ValueError("every candidate of the space is taken")

    def _build(self, positions: list[int]) -> ParameterSet:
        return ParameterSet.of(
            {
                parameter.name: self._grids[index][positions[index]]
                for index, parameter in enumerate(self._space.parameters)
            }
        )


class _Parzen:
    """Discretized, truncated normal kernels on positions 0..size-1."""

    def __init__(self, observed: list[int], size: int) -> None:
        low, high = -0.5, size - 0.5
        width = high - low
        prior = (size - 1) / 2
        centers = sorted([float(value) for value in observed] + [prior])
        smallest = width / min(100.0, len(observed) + 1.0)
        sigmas = []
        for at, center in enumerate(centers):
            left = center - (centers[at - 1] if at > 0 else low)
            right = (centers[at + 1] if at + 1 < len(centers) else high) - center
            sigmas.append(min(max(left, right, smallest), width))
        prior_at = centers.index(prior)
        sigmas[prior_at] = width
        weights = [1.0] * len(centers)
        weights[prior_at] = PRIOR_WEIGHT
        total = sum(weights)
        self._low, self._high = low, high
        self._kernels = [
            (weight / total, center, sigma, _mass(center, sigma, low, high))
            for weight, center, sigma in zip(weights, centers, sigmas, strict=True)
        ]
        self._size = size

    def sample(self, rng: random.Random) -> int:
        _, center, sigma, _ = _pick(self._kernels, rng)
        lower = _NORMAL.cdf((self._low - center) / sigma)
        upper = _NORMAL.cdf((self._high - center) / sigma)
        share = lower + rng.random() * (upper - lower)
        share = min(max(share, _EDGE), 1 - _EDGE)
        value = center + sigma * _NORMAL.inv_cdf(share)
        return min(max(round(value), 0), self._size - 1)

    def log_pdf(self, position: int) -> float:
        total = 0.0
        for weight, center, sigma, mass in self._kernels:
            cell = _NORMAL.cdf((position + 0.5 - center) / sigma) - _NORMAL.cdf(
                (position - 0.5 - center) / sigma
            )
            total += weight * cell / mass
        return math.log(max(total, 1e-300))


class _Counts:
    """Choice frequencies with a uniform prior."""

    def __init__(self, observed: list[int], size: int) -> None:
        counts = [PRIOR_WEIGHT / size] * size
        for value in observed:
            counts[value] += 1.0
        total = sum(counts)
        self._probabilities = [count / total for count in counts]

    def sample(self, rng: random.Random) -> int:
        draw = rng.random()
        for position, probability in enumerate(self._probabilities):
            draw -= probability
            if draw < 0:
                return position
        return len(self._probabilities) - 1

    def log_pdf(self, position: int) -> float:
        return math.log(self._probabilities[position])


def _pick(
    kernels: list[tuple[float, float, float, float]], rng: random.Random
) -> tuple[float, float, float, float]:
    draw = rng.random()
    for kernel in kernels:
        draw -= kernel[0]
        if draw < 0:
            return kernel
    return kernels[-1]


def _mass(center: float, sigma: float, low: float, high: float) -> float:
    mass = _NORMAL.cdf((high - center) / sigma) - _NORMAL.cdf((low - center) / sigma)
    return max(mass, 1e-300)


def _columns(rows: list[list[int]], width: int) -> list[list[int]]:
    return [[row[index] for row in rows] for index in range(width)]


def _key(value: ParameterValue) -> tuple[str, ParameterValue]:
    return (type(value).__name__, value)
