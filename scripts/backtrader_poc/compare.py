"""Normalized fills and the comparison of two fill lists."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

TOLERANCE = 1e-6


@dataclass(frozen=True, slots=True)
class PocFill:
    """One fill reduced to what both engines can report."""

    timestamp: datetime
    side: str
    kind: str
    price: float
    quantity: float
    fee: float

    def label(self) -> str:
        stamp = self.timestamp.strftime("%m-%d %H:%M")
        return f"{self.kind} {self.price:g} @ {stamp}, Gebühr {self.fee:g}"


def same_fills(ours: tuple[PocFill, ...], theirs: tuple[PocFill, ...]) -> bool:
    if len(ours) != len(theirs):
        return False
    return all(_same(left, right) for left, right in zip(ours, theirs, strict=True))


def _same(left: PocFill, right: PocFill) -> bool:
    return (
        left.timestamp == right.timestamp
        and left.side == right.side
        and left.kind == right.kind
        and abs(left.price - right.price) < TOLERANCE
        and abs(left.quantity - right.quantity) < TOLERANCE
        and abs(left.fee - right.fee) < TOLERANCE
    )
