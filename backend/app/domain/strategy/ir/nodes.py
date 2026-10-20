"""Strategy IR: a tree of values, conditions, and statements.

A program runs at every daily close. Values are numbers from prices,
volume, indicators, parameters, and arithmetic. Conditions compare values,
detect crosses, and combine with AND, OR, and NOT. Statements are IF/ELSE
and the actions BUY, SELL, CLOSE, SET_STOP, and SET_TARGET. There are no
loops.

An offset looks back that many bars; 0 is the bar that just closed. Later
bars are never visible. A parameter node names a parameter of the strategy
version and is replaced by its value before the program runs.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from decimal import Decimal

from app.domain.decimals import to_decimal

IR_VERSION = 1


class PriceField(enum.StrEnum):
    OPEN = "open"
    HIGH = "high"
    LOW = "low"
    CLOSE = "close"


class IndicatorKind(enum.StrEnum):
    SMA = "sma"
    EMA = "ema"
    RSI = "rsi"
    MACD = "macd"
    MACD_SIGNAL = "macd_signal"
    MACD_HISTOGRAM = "macd_histogram"

    @property
    def arity(self) -> int:
        """SMA, EMA, and RSI take a period; MACD takes fast, slow, signal."""
        return (
            1
            if self in {IndicatorKind.SMA, IndicatorKind.EMA, IndicatorKind.RSI}
            else 3
        )


class ArithOp(enum.StrEnum):
    ADD = "+"
    SUB = "-"
    MUL = "*"
    DIV = "/"


class CompareOp(enum.StrEnum):
    GT = ">"
    GTE = ">="
    LT = "<"
    LTE = "<="
    EQ = "=="
    NE = "!="


class CrossDirection(enum.StrEnum):
    ABOVE = "above"
    BELOW = "below"


@dataclass(frozen=True, slots=True)
class Param:
    name: str

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("parameter name must not be blank")


@dataclass(frozen=True, slots=True)
class Const:
    value: Decimal

    def __post_init__(self) -> None:
        if isinstance(self.value, bool):
            raise TypeError("a constant is a number")
        value = to_decimal(self.value)
        if not value.is_finite():
            raise ValueError("a constant must be finite")
        object.__setattr__(self, "value", value)


@dataclass(frozen=True, slots=True)
class Price:
    field: PriceField = PriceField.CLOSE
    offset: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.field, PriceField):
            raise TypeError("price field must be a PriceField")
        _offset(self.offset)


@dataclass(frozen=True, slots=True)
class Volume:
    offset: int = 0

    def __post_init__(self) -> None:
        _offset(self.offset)


@dataclass(frozen=True, slots=True)
class Indicator:
    kind: IndicatorKind
    args: tuple[int | Param, ...]
    offset: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.kind, IndicatorKind):
            raise TypeError("indicator kind must be an IndicatorKind")
        if not isinstance(self.args, tuple) or len(self.args) != self.kind.arity:
            raise ValueError(f"{self.kind.value} takes {self.kind.arity} arguments")
        for arg in self.args:
            if isinstance(arg, Param):
                continue
            if isinstance(arg, bool) or not isinstance(arg, int) or arg < 1:
                raise ValueError("indicator periods must be positive integers")
        _offset(self.offset)


@dataclass(frozen=True, slots=True)
class Arith:
    op: ArithOp
    left: Value
    right: Value

    def __post_init__(self) -> None:
        if not isinstance(self.op, ArithOp):
            raise TypeError("arithmetic operator must be an ArithOp")
        _value(self.left)
        _value(self.right)


Value = Const | Param | Price | Volume | Indicator | Arith


@dataclass(frozen=True, slots=True)
class Compare:
    op: CompareOp
    left: Value
    right: Value

    def __post_init__(self) -> None:
        if not isinstance(self.op, CompareOp):
            raise TypeError("comparison operator must be a CompareOp")
        _value(self.left)
        _value(self.right)


@dataclass(frozen=True, slots=True)
class Cross:
    """Left crosses right between the previous close and this close."""

    direction: CrossDirection
    left: Value
    right: Value

    def __post_init__(self) -> None:
        if not isinstance(self.direction, CrossDirection):
            raise TypeError("cross direction must be a CrossDirection")
        _value(self.left)
        _value(self.right)


@dataclass(frozen=True, slots=True)
class And:
    items: tuple[Condition, ...]

    def __post_init__(self) -> None:
        _conditions(self.items)


@dataclass(frozen=True, slots=True)
class Or:
    items: tuple[Condition, ...]

    def __post_init__(self) -> None:
        _conditions(self.items)


@dataclass(frozen=True, slots=True)
class Not:
    item: Condition

    def __post_init__(self) -> None:
        _condition(self.item)


@dataclass(frozen=True, slots=True)
class Flag:
    value: bool

    def __post_init__(self) -> None:
        if not isinstance(self.value, bool):
            raise TypeError("a flag is a bool")


@dataclass(frozen=True, slots=True)
class InPosition:
    """True while a position is open at this close."""


Condition = Compare | Cross | And | Or | Not | Flag | InPosition | Param


@dataclass(frozen=True, slots=True)
class Buy:
    """Enter with the run's sizer."""


@dataclass(frozen=True, slots=True)
class Sell:
    """Reduce the position by a fraction of it or by a number of units."""

    fraction: Value | None = None
    units: Value | None = None

    def __post_init__(self) -> None:
        if (self.fraction is None) == (self.units is None):
            raise ValueError("sell takes either a fraction or units")
        for value in (self.fraction, self.units):
            if value is not None:
                _value(value)


@dataclass(frozen=True, slots=True)
class Close:
    """Sell the whole position."""


@dataclass(frozen=True, slots=True)
class SetStop:
    """Stop price, trail distance, or both. Without a price the stop stays."""

    price: Value | None = None
    trail: Value | None = None

    def __post_init__(self) -> None:
        if self.price is None and self.trail is None:
            raise ValueError("set stop needs a price or a trail")
        for value in (self.price, self.trail):
            if value is not None:
                _value(value)


@dataclass(frozen=True, slots=True)
class SetTarget:
    price: Value

    def __post_init__(self) -> None:
        _value(self.price)


@dataclass(frozen=True, slots=True)
class If:
    condition: Condition
    then: tuple[Statement, ...]
    otherwise: tuple[Statement, ...] = ()

    def __post_init__(self) -> None:
        _condition(self.condition)
        _statements(self.then, allow_empty=False)
        _statements(self.otherwise, allow_empty=True)


Action = Buy | Sell | Close | SetStop | SetTarget
Statement = If | Buy | Sell | Close | SetStop | SetTarget


@dataclass(frozen=True, slots=True)
class Program:
    body: tuple[Statement, ...]
    version: int = IR_VERSION

    def __post_init__(self) -> None:
        if self.version != IR_VERSION:
            raise ValueError("unknown IR version")
        _statements(self.body, allow_empty=False)


_VALUES = (Const, Param, Price, Volume, Indicator, Arith)
_CONDITIONS = (Compare, Cross, And, Or, Not, Flag, InPosition, Param)
_STATEMENTS = (If, Buy, Sell, Close, SetStop, SetTarget)


def _offset(offset: object) -> None:
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("offset must be a non-negative integer")


def _value(node: object) -> None:
    if not isinstance(node, _VALUES):
        raise TypeError("expected a value node")


def _condition(node: object) -> None:
    if not isinstance(node, _CONDITIONS):
        raise TypeError("expected a condition node")


def _conditions(items: object) -> None:
    if not isinstance(items, tuple) or len(items) < 2:
        raise ValueError("AND and OR need at least two conditions")
    for item in items:
        _condition(item)


def _statements(items: object, *, allow_empty: bool) -> None:
    if not isinstance(items, tuple):
        raise TypeError("statements must be a tuple")
    if not items and not allow_empty:
        raise ValueError("a block needs at least one statement")
    for item in items:
        if not isinstance(item, _STATEMENTS):
            raise TypeError("expected a statement node")
