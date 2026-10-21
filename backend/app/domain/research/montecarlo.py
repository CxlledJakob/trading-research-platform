"""Bootstrap of one closed-trade sequence.

Each simulation draws as many trades as the original sequence, with
replacement, and adds their stored net results to the starting capital.
The stored amount already contains costs. The order is the only thing
that changes the drawdown; the draw is what changes the ending capital.
An open position is not a trade here. This is a distribution, not a
significance test.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

SIMULATIONS = 5000
BINS = 10
MIN_TRADES = 2


@dataclass(frozen=True, slots=True)
class Quantiles:
    """Minimum, 5 %, median, 95 %, and maximum of one sample."""

    minimum: Decimal
    p05: Decimal
    p50: Decimal
    p95: Decimal
    maximum: Decimal


@dataclass(frozen=True, slots=True)
class Bin:
    low: Decimal
    high: Decimal
    count: int


@dataclass(frozen=True, slots=True)
class MonteCarlo:
    seed: int
    simulations: int
    trades: int
    starting: Decimal
    loss_probability: Decimal
    ending: Quantiles
    max_drawdown: Quantiles
    bins: tuple[Bin, ...]


def bootstrap(pnls: Sequence[Decimal], starting: Decimal, seed: int) -> MonteCarlo:
    """5,000 resamples. ``seed`` makes the same sequence repeat."""
    if len(pnls) < MIN_TRADES:
        raise ValueError("monte carlo needs at least 2 closed trades")
    if starting <= 0:
        raise ValueError("starting capital must be positive")
    rng = random.Random(seed)
    count = len(pnls)
    endings: list[Decimal] = []
    drawdowns: list[Decimal] = []
    losses = 0
    for _ in range(SIMULATIONS):
        equity = starting
        peak = starting
        worst = Decimal(0)
        for _ in range(count):
            equity += pnls[rng.randrange(count)]
            if equity > peak:
                peak = equity
            fraction = (peak - equity) / peak
            if fraction > worst:
                worst = fraction
        endings.append(equity)
        drawdowns.append(worst)
        if equity < starting:
            losses += 1
    ordered = sorted(endings)
    return MonteCarlo(
        seed,
        SIMULATIONS,
        count,
        starting,
        Decimal(losses) / Decimal(SIMULATIONS),
        _quantiles(ordered),
        _quantiles(sorted(drawdowns)),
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
    """Ten equal-width bins of the ending capital. The last bin holds the maximum."""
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
