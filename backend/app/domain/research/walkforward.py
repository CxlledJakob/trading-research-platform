"""Rolling walk-forward windows on one daily series.

Three out-of-sample windows tile the end of the series and do not overlap.
Each in-sample window is about twice as long; a remainder stays in the
in-sample window, so the lengths are not configurable. A series shorter
than ten bars is rejected, which keeps every out-of-sample window at two
bars or more.
"""

from __future__ import annotations

from dataclasses import dataclass

FOLDS = 3
MIN_BARS = 10


@dataclass(frozen=True, slots=True)
class FoldWindow:
    """Bar indexes of one fold. ``test_at`` is the first out-of-sample bar."""

    train_at: int
    train_bars: int
    test_at: int
    test_bars: int


def walk_forward_windows(bars: int) -> tuple[FoldWindow, ...]:
    """Three rolling folds. The out-of-sample windows cover the tail."""
    if bars < MIN_BARS:
        raise ValueError("the walk-forward section needs at least 10 daily bars")
    test_bars = bars // (FOLDS + 2)
    train_bars = bars - FOLDS * test_bars
    windows: list[FoldWindow] = []
    for index in range(FOLDS):
        train_at = index * test_bars
        windows.append(
            FoldWindow(train_at, train_bars, train_at + train_bars, test_bars)
        )
    return tuple(windows)
