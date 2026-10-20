"""Strategy builder use cases: check a program and prepare a test run.

The browser sends the program as IR JSON and the parameter definitions as
text fields. Every rule lives here and in the IR package; the browser only
shows the problems with their paths. A test run uses the parameter defaults.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.application.errors import InvalidRequest
from app.domain.decimals import to_decimal
from app.domain.money import Currency, Money
from app.domain.portfolio.sizer import Sizer
from app.domain.portfolio.sizing import SizingMethod
from app.domain.quantity import Quantity
from app.domain.research.parameters import (
    Parameter,
    ParameterKind,
    ParameterSet,
    ParameterSpace,
    ParameterValue,
)
from app.domain.strategy.ir import (
    ArithOp,
    CompareOp,
    CrossDirection,
    IndicatorKind,
    IrFormatError,
    IrStrategy,
    PriceField,
    Problem,
    Program,
    dumps,
    loads,
    problems,
)

BUILDER = "builder"


@dataclass(frozen=True, slots=True)
class ParameterInput:
    """One parameter definition from the builder, still as text."""

    name: str
    kind: str
    default: str
    minimum: str | None
    maximum: str | None
    step: str | None
    optimizer_enabled: bool


@dataclass(frozen=True, slots=True)
class BuilderCheck:
    text: str | None
    problems: tuple[Problem, ...]

    @property
    def valid(self) -> bool:
        return not self.problems


@dataclass(frozen=True, slots=True)
class BuiltProgram:
    strategy: IrStrategy
    source: str


def check(program: Any, parameters: tuple[ParameterInput, ...]) -> BuilderCheck:
    """All problems of a program and its parameters, with paths."""
    parsed, found = _parse(program)
    built, space_problems = _space(parameters)
    found = found + space_problems
    if parsed is None:
        return BuilderCheck(None, found)
    if built is not None:
        found = found + problems(parsed, built)
    return BuilderCheck(dumps(parsed), found)


def build(
    program: Any,
    parameters: tuple[ParameterInput, ...],
    values: Mapping[str, Any] | None = None,
) -> BuiltProgram:
    """A runnable strategy, or the problems.

    Without values the parameter defaults apply. Given values must set every
    parameter to a value its definition allows.
    """
    checked = check(program, parameters)
    if not checked.valid:
        raise InvalidRequest(
            "; ".join(f"{p.path}: {p.message}" for p in checked.problems)
        )
    parsed = loads(checked.text or "")
    built = space(parameters)
    chosen = built.defaults() if values is None else parameter_set(built, values)
    strategy = IrStrategy(parsed, built, chosen)
    return BuiltProgram(strategy, source(parsed, chosen))


def parameter_set(built: ParameterSpace, values: Mapping[str, Any]) -> ParameterSet:
    """Typed values from JSON: integers, decimal text, and booleans."""
    if set(values) != set(built.names()):
        raise InvalidRequest("values must set exactly the strategy parameters")
    typed: dict[str, ParameterValue] = {}
    for name, raw in values.items():
        parameter = built.get(name)
        value = _typed_value(parameter.kind, raw)
        if value is None or not parameter.allows(value):
            raise InvalidRequest(f"{name} is outside its definition")
        typed[name] = value
    return ParameterSet.of(typed)


def values_json(values: ParameterSet) -> dict[str, Any]:
    return {name: _json_value(value) for name, value in values.items}


def space(parameters: tuple[ParameterInput, ...]) -> ParameterSpace:
    """The parameter space of valid definitions."""
    built, found = _space(parameters)
    if built is None:
        raise InvalidRequest("; ".join(f"{p.path}: {p.message}" for p in found))
    return built


def parameter_text(parameters: tuple[ParameterInput, ...]) -> str:
    """Canonical JSON of the definitions, in their given order."""
    return json.dumps(
        [
            {
                "default": p.default,
                "kind": p.kind,
                "maximum": p.maximum,
                "minimum": p.minimum,
                "name": p.name,
                "optimizer_enabled": p.optimizer_enabled,
                "step": p.step,
            }
            for p in parameters
        ],
        separators=(",", ":"),
        ensure_ascii=False,
    )


def parameter_inputs(text: str) -> tuple[ParameterInput, ...]:
    return tuple(
        ParameterInput(
            item["name"],
            item["kind"],
            item["default"],
            item["minimum"],
            item["maximum"],
            item["step"],
            item["optimizer_enabled"],
        )
        for item in json.loads(text)
    )


def source(program: Program, values: ParameterSet) -> str:
    """Canonical text of the program and the values it ran with."""
    text = json.dumps(
        {"parameters": values_json(values), "program": json.loads(dumps(program))},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return text


def builder_sizer(
    method: str,
    compounding: bool,
    units: str | None,
    amount: str | None,
    percent: str | None,
    stop: str | None,
    currency: Currency,
) -> Sizer:
    """The run sizer of a builder test run. A risk stop comes from the program."""
    if stop is not None:
        raise InvalidRequest("builder runs take the risk stop from the program")
    try:
        return Sizer(
            SizingMethod(method),
            compounding,
            units=None if units is None else Quantity.of(units),
            amount=None if amount is None else Money.of(amount, currency.code),
            percent=None if percent is None else to_decimal(percent),
        )
    except (TypeError, ValueError) as exc:
        raise InvalidRequest(str(exc)) from exc


def catalog() -> dict[str, Any]:
    """Node choices the builder offers, with the arguments each one takes."""
    return {
        "price_fields": [field.value for field in PriceField],
        "indicators": [
            {"kind": kind.value, "args": list(_ARGS[kind])} for kind in IndicatorKind
        ],
        "compare_ops": [op.value for op in CompareOp],
        "arith_ops": [op.value for op in ArithOp],
        "cross_directions": [direction.value for direction in CrossDirection],
        "parameter_kinds": ["integer", "decimal", "boolean"],
    }


_MACD_ARGS = (
    {"name": "fast", "default": 12},
    {"name": "slow", "default": 26},
    {"name": "signal", "default": 9},
)
_ARGS = {
    IndicatorKind.SMA: ({"name": "period", "default": 20},),
    IndicatorKind.EMA: ({"name": "period", "default": 20},),
    IndicatorKind.RSI: ({"name": "period", "default": 14},),
    IndicatorKind.MACD: _MACD_ARGS,
    IndicatorKind.MACD_SIGNAL: _MACD_ARGS,
    IndicatorKind.MACD_HISTOGRAM: _MACD_ARGS,
}


def _parse(program: Any) -> tuple[Program | None, tuple[Problem, ...]]:
    try:
        return loads(json.dumps(program)), ()
    except (IrFormatError, TypeError, ValueError) as exc:
        return None, (Problem("program", str(exc)),)


def _space(
    inputs: tuple[ParameterInput, ...],
) -> tuple[ParameterSpace | None, tuple[Problem, ...]]:
    found: list[Problem] = []
    parameters: list[Parameter] = []
    for index, item in enumerate(inputs):
        try:
            parameters.append(_parameter(item))
        except (TypeError, ValueError, ArithmeticError) as exc:
            found.append(Problem(f"parameters[{index}]", str(exc)))
    if found:
        return None, tuple(found)
    try:
        return ParameterSpace(tuple(parameters)), ()
    except ValueError as exc:
        return None, (Problem("parameters", str(exc)),)


def _parameter(item: ParameterInput) -> Parameter:
    enabled = item.optimizer_enabled
    if item.kind == "boolean":
        if item.default not in {"true", "false"}:
            raise ValueError("a boolean default is true or false")
        return Parameter.boolean(
            item.name, item.default == "true", optimizer_enabled=enabled
        )
    minimum, maximum, step = (
        (value or "").strip() for value in (item.minimum, item.maximum, item.step)
    )
    if not (minimum and maximum and step):
        raise ValueError("a numeric parameter needs minimum, maximum, and step")
    if item.kind == "integer":
        return Parameter.integer(
            item.name,
            _int(item.default),
            _int(minimum),
            _int(maximum),
            _int(step),
            optimizer_enabled=enabled,
        )
    if item.kind == "decimal":
        return Parameter.decimal(
            item.name, item.default, minimum, maximum, step, optimizer_enabled=enabled
        )
    raise ValueError("parameter kind is integer, decimal, or boolean")


def _int(text: str) -> int:
    try:
        return int(text.strip())
    except ValueError as exc:
        raise ValueError(f"not an integer: {text}") from exc


def _typed_value(kind: ParameterKind, raw: Any) -> ParameterValue | None:
    if kind is ParameterKind.CHOICE:
        return raw if isinstance(raw, bool | str) else None
    if isinstance(raw, bool):
        return None
    if kind is ParameterKind.INTEGER:
        return raw if isinstance(raw, int) else None
    if isinstance(raw, str):
        try:
            return to_decimal(raw)
        except (ArithmeticError, ValueError, TypeError):
            return None
    return None


def _json_value(value: ParameterValue) -> Any:
    if isinstance(value, bool | int | str):
        return value
    return format(value, "f")
