"""Null distribution for one closed-trade sequence.

Each stored net keeps its amount. Every simulation gives each trade a fresh
sign, with both signs equally likely, and adds those amounts to the starting
capital. The real result is the starting capital plus the original nets.
The share is how often a random-sign result was at least that high.
An open position is not a trade here. The share is not a verdict of
significance.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.domain.research.montecarlo import BINS, Bin, Quantiles

SIMULATIONS = 5000
MIN_TRADES = 2


@dataclass(frozen=True, slots=True)
class Edge:
    seed: int
    simulations: int
    trades: int
    starting: Decimal
    observed: Decimal
    at_least_as_good: Decimal
    null_ending: Quantiles
    bins: tuple[Bin, ...]


def randomize(pnls: Sequence[Decimal], starting: Decimal, seed: int) -> Edge:
    """5,000 sign draws. ``seed`` makes the same sequence repeat."""
    if len(pnls) < MIN_TRADES:
        raise ValueError("the edge test needs at least 2 closed trades")
    if starting <= 0:
        raise ValueError("starting capital must be positive")
    amounts = tuple(abs(item) for item in pnls)
    observed = starting + sum(pnls, Decimal(0))
    rng = random.Random(seed)
    endings: list[Decimal] = []
    matched = 0
    for _ in range(SIMULATIONS):
        equity = starting
        for amount in amounts:
            sign = Decimal(1) if rng.getrandbits(1) else Decimal(-1)
            equity += amount * sign
        endings.append(equity)
        if equity >= observed:
            matched += 1
    ordered = sorted(endings)
    return Edge(
        seed,
        SIMULATIONS,
        len(pnls),
        starting,
        observed,
        Decimal(matched) / Decimal(SIMULATIONS),
        _quantiles(ordered),
        _bins(ordered),
    )


def _quantiles(ordered: Sequence[Decimal]) -> Quantiles:
    return Quantiles(
        ordered[0],
        _at(ordered, 1, 20),
        _at(ordered, 1, 2),
        _at(ordered, 19, 20),
        ordered[-1],
    )


def _at(ordered: Sequence[Decimal], numerator: int, denominator: int) -> Decimal:
    """Linear position between the first and the last value."""
    last = len(ordered) - 1
    if last == 0:
        return ordered[0]
    position = numerator * last
    lower = position // denominator
    remainder = position % denominator
    if remainder == 0:
        return ordered[lower]
    span = ordered[lower + 1] - ordered[lower]
    return ordered[lower] + span * Decimal(remainder) / Decimal(denominator)


def _bins(ordered: Sequence[Decimal]) -> tuple[Bin, ...]:
    """Ten equal-width bins. The last bin holds the maximum."""
    low = ordered[0]
    high = ordered[-1]
    if low == high:
        return (Bin(low, high, len(ordered)),)
    span = high - low
    counts = [0] * BINS
    for value in ordered:
        index = int((value - low) * BINS / span)
        counts[min(index, BINS - 1)] += 1
    bins: list[Bin] = []
    for index, count in enumerate(counts):
        bin_low = low + span * index / BINS
        bin_high = high if index == BINS - 1 else low + span * (index + 1) / BINS
        bins.append(Bin(bin_low, bin_high, count))
    return tuple(bins)
