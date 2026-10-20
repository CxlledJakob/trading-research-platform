"""Chronological 60/20/20 split of one daily series.

The train part is the first 60 % of the bars, counted and rounded down.
Validation runs up to 80 %, and the test part is everything after that, so
a remainder stays in the test. The split is not configurable. Train needs
two bars; validation and test need one each.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.research.experiment import TRAIN_FRACTION, VALIDATION_FRACTION


@dataclass(frozen=True, slots=True)
class Split:
    train: int
    validation: int
    test: int

    @property
    def validation_at(self) -> int:
        """Index of the first validation bar."""
        return self.train

    @property
    def test_at(self) -> int:
        """Index of the first test bar."""
        return self.train + self.validation


def split_counts(bars: int) -> Split:
    """Bar counts of the three parts. Raises when a part would be empty."""
    train = int(bars * TRAIN_FRACTION)
    covered = int(bars * (TRAIN_FRACTION + VALIDATION_FRACTION))
    validation = covered - train
    test = bars - covered
    if train < 2 or validation < 1 or test < 1:
        raise ValueError("train, validation, and test need at least 4 daily bars")
    return Split(train, validation, test)
