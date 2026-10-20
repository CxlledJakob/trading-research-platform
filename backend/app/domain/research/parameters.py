"""Bounded, finite strategy parameters.

A numeric parameter is a grid from minimum to maximum in fixed steps. Both
bounds lie on the grid, so the search space is exactly what the definition
shows. A choice parameter is a fixed list; a boolean is the choice
``(False, True)``. A parameter the optimizer may not change keeps its
default. The space enumerates candidates in declaration order, so the same
definition always yields the same sequence.
"""

from __future__ import annotations

import enum
import itertools
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from decimal import Decimal

from app.domain.decimals import to_decimal

ParameterValue = int | Decimal | str | bool

_NAME = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class ParameterKind(enum.StrEnum):
    INTEGER = "integer"
    DECIMAL = "decimal"
    CHOICE = "choice"


@dataclass(frozen=True, slots=True)
class Parameter:
    """One parameter: type, default, bounds and step, or a fixed choice list."""

    name: str
    kind: ParameterKind
    default: ParameterValue
    minimum: int | Decimal | None = None
    maximum: int | Decimal | None = None
    step: int | Decimal | None = None
    choices: tuple[str | bool, ...] = ()
    optimizer_enabled: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or _NAME.fullmatch(self.name) is None:
            raise ValueError("parameter name must be lower snake case")
        if not isinstance(self.kind, ParameterKind):
            raise TypeError("parameter kind must be a ParameterKind")
        if not isinstance(self.optimizer_enabled, bool):
            raise TypeError("optimizer_enabled must be a bool")
        if self.kind is ParameterKind.CHOICE:
            self._check_choice()
        else:
            self._check_numeric()

    @classmethod
    def integer(
        cls,
        name: str,
        default: int,
        minimum: int,
        maximum: int,
        step: int = 1,
        *,
        optimizer_enabled: bool = True,
    ) -> Parameter:
        return cls(
            name,
            ParameterKind.INTEGER,
            default,
            minimum,
            maximum,
            step,
            optimizer_enabled=optimizer_enabled,
        )

    @classmethod
    def decimal(
        cls,
        name: str,
        default: Decimal | int | str,
        minimum: Decimal | int | str,
        maximum: Decimal | int | str,
        step: Decimal | int | str,
        *,
        optimizer_enabled: bool = True,
    ) -> Parameter:
        return cls(
            name,
            ParameterKind.DECIMAL,
            to_decimal(default),
            to_decimal(minimum),
            to_decimal(maximum),
            to_decimal(step),
            optimizer_enabled=optimizer_enabled,
        )

    @classmethod
    def choice(
        cls,
        name: str,
        default: str | bool,
        choices: tuple[str | bool, ...],
        *,
        optimizer_enabled: bool = True,
    ) -> Parameter:
        return cls(
            name,
            ParameterKind.CHOICE,
            default,
            choices=tuple(choices),
            optimizer_enabled=optimizer_enabled,
        )

    @classmethod
    def boolean(
        cls, name: str, default: bool, *, optimizer_enabled: bool = True
    ) -> Parameter:
        return cls.choice(
            name, default, (False, True), optimizer_enabled=optimizer_enabled
        )

    def all_values(self) -> tuple[ParameterValue, ...]:
        """Every value the definition allows, in ascending or listed order."""
        if self.kind is ParameterKind.CHOICE:
            return self.choices
        minimum, maximum, step = _grid(self)
        count = (maximum - minimum) // step + 1
        return tuple(minimum + index * step for index in range(int(count)))

    def search_values(self) -> tuple[ParameterValue, ...]:
        """The values the optimizer tries. A fixed parameter tries its default."""
        if not self.optimizer_enabled:
            return (self.default,)
        return self.all_values()

    def allows(self, value: object) -> bool:
        if self.kind is ParameterKind.CHOICE:
            return any(_same_choice(value, choice) for choice in self.choices)
        if not _numeric_type_ok(self.kind, value):
            return False
        minimum, maximum, step = _grid(self)
        number: int | Decimal = value  # checked by _numeric_type_ok
        return minimum <= number <= maximum and (number - minimum) % step == 0

    def _check_numeric(self) -> None:
        if self.choices:
            raise ValueError("a numeric parameter has no choice list")
        for label, value in (
            ("default", self.default),
            ("minimum", self.minimum),
            ("maximum", self.maximum),
            ("step", self.step),
        ):
            if not _numeric_type_ok(self.kind, value):
                raise TypeError(f"{label} does not match the parameter kind")
            if isinstance(value, Decimal) and not value.is_finite():
                raise ValueError("decimal parameters must be finite")
        minimum, maximum, step = _grid(self)
        if step <= 0:
            raise ValueError("step must be positive")
        if minimum > maximum:
            raise ValueError("minimum must not exceed maximum")
        if (maximum - minimum) % step != 0:
            raise ValueError("maximum must lie on the step grid")
        if not self.allows(self.default):
            raise ValueError("default must lie on the step grid within the bounds")

    def _check_choice(self) -> None:
        if any(v is not None for v in (self.minimum, self.maximum, self.step)):
            raise ValueError("a choice parameter has no bounds or step")
        if not self.choices:
            raise ValueError("a choice parameter needs at least one choice")
        for choice in self.choices:
            if isinstance(choice, bool):
                continue
            if not isinstance(choice, str) or not choice.strip():
                raise ValueError("choices must be non-blank text or booleans")
        if len({(type(choice), choice) for choice in self.choices}) != len(
            self.choices
        ):
            raise ValueError("choices must be unique")
        if not self.allows(self.default):
            raise ValueError("default must be one of the choices")


@dataclass(frozen=True, slots=True)
class ParameterSet:
    """One concrete assignment of every parameter, sorted by name."""

    items: tuple[tuple[str, ParameterValue], ...]

    def __post_init__(self) -> None:
        names = [name for name, _ in self.items]
        if names != sorted(names) or len(set(names)) != len(names):
            raise ValueError("parameter set names must be unique and sorted")

    @classmethod
    def of(cls, values: Mapping[str, ParameterValue]) -> ParameterSet:
        return cls(tuple(sorted(values.items())))

    def as_dict(self) -> dict[str, ParameterValue]:
        return dict(self.items)

    def __getitem__(self, name: str) -> ParameterValue:
        for key, value in self.items:
            if key == name:
                return value
        raise KeyError(name)


@dataclass(frozen=True, slots=True)
class ParameterSpace:
    """All parameters of one strategy version or one experiment."""

    parameters: tuple[Parameter, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.parameters, tuple):
            raise TypeError("parameters must be a tuple")
        for parameter in self.parameters:
            if not isinstance(parameter, Parameter):
                raise TypeError("parameters must be Parameter values")
        names = [parameter.name for parameter in self.parameters]
        if len(set(names)) != len(names):
            raise ValueError("parameter names must be unique")

    def names(self) -> tuple[str, ...]:
        return tuple(parameter.name for parameter in self.parameters)

    def get(self, name: str) -> Parameter:
        for parameter in self.parameters:
            if parameter.name == name:
                return parameter
        raise KeyError(name)

    def size(self) -> int:
        """Number of candidates the grid holds."""
        total = 1
        for parameter in self.parameters:
            total *= len(parameter.search_values())
        return total

    def defaults(self) -> ParameterSet:
        return ParameterSet.of(
            {parameter.name: parameter.default for parameter in self.parameters}
        )

    def candidates(self) -> Iterator[ParameterSet]:
        """Every candidate, the first parameter varying slowest."""
        names = self.names()
        grids = [parameter.search_values() for parameter in self.parameters]
        for values in itertools.product(*grids):
            yield ParameterSet.of(dict(zip(names, values, strict=True)))

    def validate(self, candidate: ParameterSet) -> None:
        """Reject a candidate with missing, extra, or out-of-space values."""
        given = {name for name, _ in candidate.items}
        if given != set(self.names()):
            raise ValueError("candidate must set exactly the space parameters")
        for name, value in candidate.items:
            parameter = self.get(name)
            if value not in parameter.search_values() or not parameter.allows(value):
                raise ValueError(f"{name} is outside the search space")

    def is_within(self, base: ParameterSpace) -> bool:
        """True when every value this space searches is allowed by ``base``."""
        if self.names() != base.names():
            return False
        for parameter in self.parameters:
            reference = base.get(parameter.name)
            if parameter.kind is not reference.kind:
                return False
            if not all(reference.allows(v) for v in parameter.search_values()):
                return False
        return True


def _grid(parameter: Parameter) -> tuple[int | Decimal, int | Decimal, int | Decimal]:
    minimum, maximum, step = parameter.minimum, parameter.maximum, parameter.step
    if minimum is None or maximum is None or step is None:
        raise ValueError("a numeric parameter needs minimum, maximum, and step")
    return minimum, maximum, step


def _numeric_type_ok(kind: ParameterKind, value: object) -> bool:
    if isinstance(value, bool):
        return False
    if kind is ParameterKind.INTEGER:
        return isinstance(value, int)
    return isinstance(value, Decimal)


def _same_choice(value: object, choice: str | bool) -> bool:
    return type(value) is type(choice) and value == choice
