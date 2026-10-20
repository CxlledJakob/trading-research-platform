"""Rules a program must meet against its parameter space.

Every problem has a path into the tree, for example
``body[0].condition.left``, so a builder can mark the node. The checks:

- every parameter exists and fits its place: a number in a value, a
  positive integer as an indicator period, a boolean choice as a condition;
- every parameter of the space is used, so the optimizer searches no idle
  dimension;
- MACD fast stays below slow for every allowed value;
- a sell fraction lies in (0, 1]; sell units and trail distances are
  positive; a constant divisor is not zero;
- the program contains a BUY.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from app.domain.research.parameters import Parameter, ParameterKind, ParameterSpace
from app.domain.strategy.ir.nodes import (
    And,
    Arith,
    ArithOp,
    Buy,
    Compare,
    Condition,
    Const,
    Cross,
    If,
    Indicator,
    Not,
    Or,
    Param,
    Program,
    Sell,
    SetStop,
    SetTarget,
    Statement,
    Value,
)


@dataclass(frozen=True, slots=True)
class Problem:
    path: str
    message: str


class IrValidationError(ValueError):
    def __init__(self, problems: tuple[Problem, ...]) -> None:
        self.problems = problems
        super().__init__("; ".join(f"{p.path}: {p.message}" for p in problems))


def problems(program: Program, space: ParameterSpace) -> tuple[Problem, ...]:
    checker = _Checker(space)
    for index, statement in enumerate(program.body):
        checker.statement(statement, f"body[{index}]")
    if not checker.buys:
        checker.add("body", "the program never buys")
    for name in space.names():
        if name not in checker.used:
            checker.add("parameters", f"parameter is not used: {name}")
    return tuple(checker.found)


def validate(program: Program, space: ParameterSpace) -> None:
    found = problems(program, space)
    if found:
        raise IrValidationError(found)


class _Checker:
    def __init__(self, space: ParameterSpace) -> None:
        self.space = space
        self.found: list[Problem] = []
        self.used: set[str] = set()
        self.buys = False

    def add(self, path: str, message: str) -> None:
        self.found.append(Problem(path, message))

    def statement(self, node: Statement, path: str) -> None:
        if isinstance(node, If):
            self.condition(node.condition, f"{path}.condition")
            for index, item in enumerate(node.then):
                self.statement(item, f"{path}.then[{index}]")
            for index, item in enumerate(node.otherwise):
                self.statement(item, f"{path}.else[{index}]")
        elif isinstance(node, Buy):
            self.buys = True
        elif isinstance(node, Sell):
            if node.fraction is not None:
                self.value(node.fraction, f"{path}.fraction")
                self.bounded(node.fraction, f"{path}.fraction", fraction=True)
            if node.units is not None:
                self.value(node.units, f"{path}.units")
                self.bounded(node.units, f"{path}.units", fraction=False)
        elif isinstance(node, SetStop):
            if node.price is not None:
                self.value(node.price, f"{path}.price")
            if node.trail is not None:
                self.value(node.trail, f"{path}.trail")
                self.bounded(node.trail, f"{path}.trail", fraction=False)
        elif isinstance(node, SetTarget):
            self.value(node.price, f"{path}.price")

    def condition(self, node: Condition, path: str) -> None:
        if isinstance(node, Compare | Cross):
            self.value(node.left, f"{path}.left")
            self.value(node.right, f"{path}.right")
        elif isinstance(node, And | Or):
            for index, item in enumerate(node.items):
                self.condition(item, f"{path}.items[{index}]")
        elif isinstance(node, Not):
            self.condition(node.item, f"{path}.item")
        elif isinstance(node, Param):
            parameter = self.parameter(node, path)
            if parameter is not None and (
                parameter.kind is not ParameterKind.CHOICE
                or not all(isinstance(choice, bool) for choice in parameter.choices)
            ):
                self.add(path, f"parameter {node.name} is not a boolean choice")

    def value(self, node: Value, path: str) -> None:
        if isinstance(node, Param):
            parameter = self.parameter(node, path)
            if parameter is not None and parameter.kind is ParameterKind.CHOICE:
                self.add(path, f"parameter {node.name} is not a number")
        elif isinstance(node, Indicator):
            self.indicator(node, path)
        elif isinstance(node, Arith):
            self.value(node.left, f"{path}.left")
            self.value(node.right, f"{path}.right")
            if (
                node.op is ArithOp.DIV
                and isinstance(node.right, Const)
                and node.right.value == 0
            ):
                self.add(f"{path}.right", "division by zero")

    def indicator(self, node: Indicator, path: str) -> None:
        options: list[tuple[int, ...]] = []
        for index, arg in enumerate(node.args):
            arg_path = f"{path}.args[{index}]"
            if not isinstance(arg, Param):
                options.append((arg,))
                continue
            parameter = self.parameter(arg, arg_path)
            if parameter is None:
                options.append(())
                continue
            if parameter.kind is not ParameterKind.INTEGER:
                self.add(arg_path, f"parameter {arg.name} is not an integer")
                options.append(())
                continue
            values = tuple(int(value) for value in parameter.all_values())
            if min(values) < 1:
                self.add(arg_path, f"parameter {arg.name} allows periods below 1")
            options.append(values)
        if node.kind.arity == 3 and options[0] and options[1]:
            if max(options[0]) >= min(options[1]):
                self.add(path, "macd fast period must stay below the slow period")

    def bounded(self, node: Value, path: str, *, fraction: bool) -> None:
        values = self.numbers(node)
        if values is None:
            return
        if any(value <= 0 for value in values):
            self.add(path, "value must be positive")
        elif fraction and any(value > 1 for value in values):
            self.add(path, "fraction must not exceed 1")

    def numbers(self, node: Value) -> Iterable[Decimal] | None:
        if isinstance(node, Const):
            return (node.value,)
        if isinstance(node, Param) and node.name in self.space.names():
            parameter = self.space.get(node.name)
            if parameter.kind is ParameterKind.CHOICE:
                return None
            return tuple(Decimal(value) for value in parameter.all_values())
        return None

    def parameter(self, node: Param, path: str) -> Parameter | None:
        self.used.add(node.name)
        if node.name not in self.space.names():
            self.add(path, f"unknown parameter: {node.name}")
            return None
        return self.space.get(node.name)
