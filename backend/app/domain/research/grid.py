"""Grid search pieces: the train part, a narrowed space, and the ranking.

The train part is the first 60 % of the daily bars of the chosen period,
counted in bars and rounded down. A narrowed space keeps every parameter of
the strategy version; a range may switch a parameter off, which then keeps
the version default, or set a smaller grid. The narrowed grid must lie on
the grid of the version. When the version default is off the narrowed grid,
the narrowed minimum becomes the default. The ranking puts defined values
first in the chosen direction and breaks ties by candidate order; candidates
without a value come last.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.domain.decimals import to_decimal
from app.domain.research.experiment import TRAIN_FRACTION
from app.domain.research.objective import Direction
from app.domain.research.parameters import (
    Parameter,
    ParameterKind,
    ParameterSpace,
    ParameterValue,
)

MAX_CANDIDATES = 5000


@dataclass(frozen=True, slots=True)
class Range:
    """A narrower search for one parameter. Empty bounds keep the version's."""

    name: str
    enabled: bool = True
    minimum: str | None = None
    maximum: str | None = None
    step: str | None = None


def train_count(bars: int) -> int:
    """Number of leading daily bars in the train part."""
    count = int(bars * TRAIN_FRACTION)
    if count < 2:
        raise ValueError("the train part needs at least two daily bars")
    return count


def narrow(base: ParameterSpace, ranges: Sequence[Range]) -> ParameterSpace:
    names = set(base.names())
    seen: set[str] = set()
    for item in ranges:
        if item.name not in names:
            raise ValueError(f"unknown parameter: {item.name}")
        if item.name in seen:
            raise ValueError(f"parameter appears twice: {item.name}")
        seen.add(item.name)
    by_name = {item.name: item for item in ranges}
    narrowed = ParameterSpace(
        tuple(_narrow(p, by_name.get(p.name)) for p in base.parameters)
    )
    if not narrowed.is_within(base):
        raise ValueError("the ranges leave the grid of the strategy version")
    return narrowed


def check_size(space: ParameterSpace) -> int:
    size = space.size()
    if size < 2:
        raise ValueError("a grid search needs at least two candidates")
    if size > MAX_CANDIDATES:
        raise ValueError(f"{size} candidates exceed the limit of {MAX_CANDIDATES}")
    return size


def rank(
    scores: Sequence[tuple[int, Decimal | None]], direction: Direction
) -> tuple[int, ...]:
    """Candidate numbers from best to worst."""

    def key(item: tuple[int, Decimal | None]) -> tuple[bool, Decimal, int]:
        candidate, value = item
        if value is None:
            return (True, Decimal(0), candidate)
        signed = -value if direction is Direction.MAXIMIZE else value
        return (False, signed, candidate)

    return tuple(candidate for candidate, _ in sorted(scores, key=key))


def _narrow(parameter: Parameter, item: Range | None) -> Parameter:
    if item is None:
        return parameter
    if not item.enabled:
        return _rebuild(parameter, optimizer_enabled=False)
    if parameter.kind is ParameterKind.CHOICE:
        return _rebuild(parameter, optimizer_enabled=True)
    minimum = _bound(parameter, item.minimum, parameter.minimum)
    maximum = _bound(parameter, item.maximum, parameter.maximum)
    step = _bound(parameter, item.step, parameter.step)
    probe = _numeric(parameter, minimum, minimum, maximum, step)
    default = parameter.default if probe.allows(parameter.default) else minimum
    return _numeric(parameter, default, minimum, maximum, step)


def _bound(
    parameter: Parameter, text: str | None, fallback: int | Decimal | None
) -> int | Decimal:
    if text is None or not text.strip():
        if fallback is None:
            raise ValueError(f"{parameter.name} needs bounds")
        return fallback
    if parameter.kind is ParameterKind.INTEGER:
        try:
            return int(text.strip())
        except ValueError as exc:
            raise ValueError(f"{parameter.name}: not an integer: {text}") from exc
    return to_decimal(text.strip())


def _numeric(
    parameter: Parameter,
    default: ParameterValue,
    minimum: int | Decimal,
    maximum: int | Decimal,
    step: int | Decimal,
) -> Parameter:
    try:
        return Parameter(
            parameter.name,
            parameter.kind,
            default,
            minimum,
            maximum,
            step,
            optimizer_enabled=True,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{parameter.name}: {exc}") from exc


def _rebuild(parameter: Parameter, *, optimizer_enabled: bool) -> Parameter:
    return Parameter(
        parameter.name,
        parameter.kind,
        parameter.default,
        parameter.minimum,
        parameter.maximum,
        parameter.step,
        parameter.choices,
        optimizer_enabled=optimizer_enabled,
    )
