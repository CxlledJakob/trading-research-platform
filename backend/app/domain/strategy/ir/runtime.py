"""Run a program as a strategy.

Parameters are bound once. Indicators advance one bar per close and match
the V1 functions in ``analysis.indicators`` value for value.

Logic has three values. A value that is still warming up, lies before the
first bar, or divides by zero is unknown. A comparison or cross with an
unknown side is unknown. NOT keeps unknown; AND is false when one item is
false, otherwise unknown when one item is unknown; OR is true when one item
is true, otherwise unknown when one item is unknown. An IF whose condition
is unknown runs neither branch.

Actions fire in tree order. For each kind the first one counts. CLOSE and
SELL count only while a position is open; CLOSE beats SELL, and an exit
beats BUY at the same close. SET_STOP and SET_TARGET change the current
protection; a SET_STOP without a price keeps the current stop, and its
trail is the given one. When a protection value is unknown or not
positive, that action does not apply and a BUY at the same close does not
fire either. A SELL fraction outside (0, 1] or non-positive units do not
fire. A fraction of 1 sells everything.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from decimal import Decimal

from app.domain.market_data.bar import Bar
from app.domain.money import Money
from app.domain.portfolio.account import position_quantity
from app.domain.quantity import Quantity
from app.domain.research.parameters import ParameterSet, ParameterSpace
from app.domain.strategy.api import Decision, Protection, StrategyContext
from app.domain.strategy.ir.codec import dumps
from app.domain.strategy.ir.nodes import (
    And,
    Arith,
    ArithOp,
    Buy,
    Close,
    Compare,
    CompareOp,
    Condition,
    Const,
    Cross,
    CrossDirection,
    Flag,
    If,
    Indicator,
    IndicatorKind,
    InPosition,
    Not,
    Or,
    Param,
    Price,
    Program,
    Sell,
    SetStop,
    SetTarget,
    Statement,
    Value,
    Volume,
)
from app.domain.strategy.ir.validation import validate

_Key = tuple[str | int, ...]
Action = Buy | Sell | Close | SetStop | SetTarget


class IrStrategy:
    """A validated program with one parameter assignment."""

    def __init__(
        self,
        program: Program,
        space: ParameterSpace,
        parameters: ParameterSet | None = None,
    ) -> None:
        validate(program, space)
        chosen = space.defaults() if parameters is None else parameters
        space.validate(chosen)
        self.program = bind(program, chosen)
        assigned = ";".join(f"{k}={type(v).__name__}:{v}" for k, v in chosen.items)
        digest = hashlib.sha256(f"{dumps(program)}|{assigned}".encode()).hexdigest()
        self.version = f"ir{program.version}-{digest[:12]}"
        self._keys = _collect(self.program)
        self._reset()

    def decide(self, context: StrategyContext) -> Decision:
        self._advance(context.daily)
        held = position_quantity(context.account, context.asset.asset_id).amount
        frame = _Frame(context.daily, self._values, held > 0)
        actions: list[Action] = []
        frame.run(self.program.body, actions)
        return _decision(actions, frame, held, context)

    def _reset(self) -> None:
        self._count = 0
        self._last: Bar | None = None
        self._streams = {key: _stream(key) for key in self._keys}
        self._values: dict[_Key, list[tuple[Decimal | None, ...]]] = {
            key: [] for key in self._keys
        }

    def _advance(self, bars: Sequence[Bar]) -> None:
        if self._count > len(bars) or (
            self._last is not None and bars[self._count - 1] != self._last
        ):
            self._reset()
        for bar in bars[self._count :]:
            close = bar.close.amount
            for key, stream in self._streams.items():
                self._values[key].append(stream.push(close))
        self._count = len(bars)
        self._last = bars[-1] if bars else None


def bind(program: Program, parameters: ParameterSet) -> Program:
    """Replace every parameter by its value."""
    values = parameters.as_dict()
    return Program(tuple(_bind_statement(s, values) for s in program.body))


def _bind_statement(node: Statement, values: dict) -> Statement:
    if isinstance(node, If):
        return If(
            _bind_condition(node.condition, values),
            tuple(_bind_statement(s, values) for s in node.then),
            tuple(_bind_statement(s, values) for s in node.otherwise),
        )
    if isinstance(node, Sell):
        return Sell(
            _bind_optional(node.fraction, values), _bind_optional(node.units, values)
        )
    if isinstance(node, SetStop):
        return SetStop(
            _bind_optional(node.price, values), _bind_optional(node.trail, values)
        )
    if isinstance(node, SetTarget):
        return SetTarget(_bind_value(node.price, values))
    return node


def _bind_condition(node: Condition, values: dict) -> Condition:
    if isinstance(node, Param):
        return Flag(values[node.name])
    if isinstance(node, Compare):
        return Compare(
            node.op, _bind_value(node.left, values), _bind_value(node.right, values)
        )
    if isinstance(node, Cross):
        return Cross(
            node.direction,
            _bind_value(node.left, values),
            _bind_value(node.right, values),
        )
    if isinstance(node, And):
        return And(tuple(_bind_condition(item, values) for item in node.items))
    if isinstance(node, Or):
        return Or(tuple(_bind_condition(item, values) for item in node.items))
    if isinstance(node, Not):
        return Not(_bind_condition(node.item, values))
    return node


def _bind_value(node: Value, values: dict) -> Value:
    if isinstance(node, Param):
        return Const(Decimal(values[node.name]))
    if isinstance(node, Indicator):
        args = tuple(
            values[arg.name] if isinstance(arg, Param) else arg for arg in node.args
        )
        return Indicator(node.kind, args, node.offset)
    if isinstance(node, Arith):
        return Arith(
            node.op, _bind_value(node.left, values), _bind_value(node.right, values)
        )
    return node


def _bind_optional(node: Value | None, values: dict) -> Value | None:
    return None if node is None else _bind_value(node, values)


def _key(node: Indicator) -> _Key:
    if node.kind.arity == 1:
        return (node.kind.value, int(node.args[0]))
    fast, slow, signal = (int(arg) for arg in node.args)
    return ("macd", fast, slow, signal)


def _collect(program: Program) -> tuple[_Key, ...]:
    found: dict[_Key, None] = {}

    def value(node: Value | None) -> None:
        if isinstance(node, Indicator):
            found[_key(node)] = None
        elif isinstance(node, Arith):
            value(node.left)
            value(node.right)

    def condition(node: Condition) -> None:
        if isinstance(node, Compare | Cross):
            value(node.left)
            value(node.right)
        elif isinstance(node, And | Or):
            for item in node.items:
                condition(item)
        elif isinstance(node, Not):
            condition(node.item)

    def statement(node: Statement) -> None:
        if isinstance(node, If):
            condition(node.condition)
            for item in node.then + node.otherwise:
                statement(item)
        elif isinstance(node, Sell):
            value(node.fraction)
            value(node.units)
        elif isinstance(node, SetStop):
            value(node.price)
            value(node.trail)
        elif isinstance(node, SetTarget):
            value(node.price)

    for item in program.body:
        statement(item)
    return tuple(found)


class _Frame:
    def __init__(
        self,
        bars: Sequence[Bar],
        values: dict[_Key, list[tuple[Decimal | None, ...]]],
        held: bool,
    ) -> None:
        self.bars = bars
        self.values = values
        self.held = held

    def run(self, body: tuple[Statement, ...], actions: list[Action]) -> None:
        for node in body:
            if isinstance(node, If):
                state = self.condition(node.condition)
                if state is True:
                    self.run(node.then, actions)
                elif state is False:
                    self.run(node.otherwise, actions)
            else:
                actions.append(node)

    def condition(self, node: Condition) -> bool | None:
        if isinstance(node, Flag):
            return node.value
        if isinstance(node, InPosition):
            return self.held
        if isinstance(node, Compare):
            left, right = self.value(node.left), self.value(node.right)
            if left is None or right is None:
                return None
            return _compare(node.op, left, right)
        if isinstance(node, Cross):
            return self.cross(node)
        if isinstance(node, Not):
            inner = self.condition(node.item)
            return None if inner is None else not inner
        if isinstance(node, And):
            states = [self.condition(item) for item in node.items]
            if False in states:
                return False
            return None if None in states else True
        if isinstance(node, Or):
            states = [self.condition(item) for item in node.items]
            if True in states:
                return True
            return None if None in states else False
        raise ValueError("program has an unbound parameter")

    def cross(self, node: Cross) -> bool | None:
        left, right = self.value(node.left), self.value(node.right)
        before_left, before_right = self.value(node.left, 1), self.value(node.right, 1)
        if None in (left, right, before_left, before_right):
            return None
        if node.direction is CrossDirection.ABOVE:
            return before_left <= before_right and left > right
        return before_left >= before_right and left < right

    def value(self, node: Value | None, shift: int = 0) -> Decimal | None:
        if node is None:
            return None
        if isinstance(node, Const):
            return node.value
        if isinstance(node, Price | Volume):
            index = len(self.bars) - 1 - node.offset - shift
            if index < 0:
                return None
            bar = self.bars[index]
            if isinstance(node, Volume):
                return bar.volume.amount
            return getattr(bar, node.field.value).amount
        if isinstance(node, Indicator):
            index = len(self.bars) - 1 - node.offset - shift
            if index < 0:
                return None
            return self.values[_key(node)][index][_part(node.kind)]
        if isinstance(node, Arith):
            left, right = self.value(node.left, shift), self.value(node.right, shift)
            if left is None or right is None:
                return None
            if node.op is ArithOp.ADD:
                return left + right
            if node.op is ArithOp.SUB:
                return left - right
            if node.op is ArithOp.MUL:
                return left * right
            return None if right == 0 else left / right
        raise ValueError("program has an unbound parameter")


def _compare(op: CompareOp, left: Decimal, right: Decimal) -> bool:
    if op is CompareOp.GT:
        return left > right
    if op is CompareOp.GTE:
        return left >= right
    if op is CompareOp.LT:
        return left < right
    if op is CompareOp.LTE:
        return left <= right
    if op is CompareOp.EQ:
        return left == right
    return left != right


def _part(kind: IndicatorKind) -> int:
    if kind is IndicatorKind.MACD_SIGNAL:
        return 1
    if kind is IndicatorKind.MACD_HISTOGRAM:
        return 2
    return 0


def _decision(
    actions: list[Action], frame: _Frame, held: Decimal, context: StrategyContext
) -> Decision:
    def first(kind: type) -> Action | None:
        return next((action for action in actions if isinstance(action, kind)), None)

    exit_all = False
    exit_quantity: Quantity | None = None
    close, sell = first(Close), first(Sell)
    if held > 0 and close is not None:
        exit_all = True
    elif held > 0 and isinstance(sell, Sell):
        if sell.fraction is not None:
            fraction = frame.value(sell.fraction)
            if fraction is not None and 0 < fraction <= 1:
                if fraction == 1:
                    exit_all = True
                else:
                    exit_quantity = Quantity(held * fraction)
        else:
            units = frame.value(sell.units)
            if units is not None and units > 0:
                exit_quantity = Quantity(units)
    protection, complete = _protection(first(SetStop), first(SetTarget), frame, context)
    exiting = exit_all or exit_quantity is not None
    return Decision(
        exit_all=exit_all,
        exit_quantity=exit_quantity,
        protection=protection,
        buy=first(Buy) is not None and not exiting and complete,
    )


def _protection(
    stop: Action | None,
    target: Action | None,
    frame: _Frame,
    context: StrategyContext,
) -> tuple[Protection | None, bool]:
    if stop is None and target is None:
        return None, True
    currency = context.asset.currency
    base = context.protection
    stop_price, trail = base.stop, base.trail
    target_price, target_quantity = base.target, base.target_quantity
    complete = True
    changed = False
    if isinstance(stop, SetStop):
        price = frame.value(stop.price)
        distance = frame.value(stop.trail)
        if _positive(stop.price, price) and _positive(stop.trail, distance):
            if price is not None:
                stop_price = Money(price, currency)
            trail = distance
            changed = True
        else:
            complete = False
    if isinstance(target, SetTarget):
        price = frame.value(target.price)
        if price is not None and price > 0:
            target_price, target_quantity = Money(price, currency), None
            changed = True
        else:
            complete = False
    if not changed:
        return None, complete
    return Protection(stop_price, target_price, target_quantity, trail), complete


def _positive(node: Value | None, value: Decimal | None) -> bool:
    return node is None or (value is not None and value > 0)


class _Sma:
    def __init__(self, period: int) -> None:
        self._period = period
        self._closes: list[Decimal] = []
        self._window = Decimal(0)

    def push(self, close: Decimal) -> tuple[Decimal | None, ...]:
        self._closes.append(close)
        count = len(self._closes)
        if count <= self._period:
            self._window += close
            if count < self._period:
                return (None,)
        else:
            self._window += close - self._closes[count - 1 - self._period]
        return (self._window / Decimal(self._period),)


class _Ema:
    def __init__(self, period: int) -> None:
        self._period = period
        self._weight = Decimal(2) / Decimal(period + 1)
        self._count = 0
        self._sum = Decimal(0)
        self._value: Decimal | None = None

    def update(self, value: Decimal) -> Decimal | None:
        self._count += 1
        if self._count <= self._period:
            self._sum += value
            if self._count == self._period:
                self._value = self._sum / Decimal(self._period)
            return self._value
        if self._value is None:
            return None
        self._value = (value - self._value) * self._weight + self._value
        return self._value

    def push(self, close: Decimal) -> tuple[Decimal | None, ...]:
        return (self.update(close),)


class _Rsi:
    def __init__(self, period: int) -> None:
        self._period = period
        self._previous: Decimal | None = None
        self._changes = 0
        self._gain = Decimal(0)
        self._loss = Decimal(0)

    def push(self, close: Decimal) -> tuple[Decimal | None, ...]:
        previous, self._previous = self._previous, close
        if previous is None:
            return (None,)
        delta = close - previous
        gain = delta if delta > 0 else Decimal(0)
        loss = -delta if delta < 0 else Decimal(0)
        self._changes += 1
        length = Decimal(self._period)
        if self._changes < self._period:
            self._gain += gain
            self._loss += loss
            return (None,)
        if self._changes == self._period:
            self._gain = (self._gain + gain) / length
            self._loss = (self._loss + loss) / length
        else:
            self._gain = (self._gain * Decimal(self._period - 1) + gain) / length
            self._loss = (self._loss * Decimal(self._period - 1) + loss) / length
        return (_rsi_value(self._gain, self._loss),)


class _Macd:
    def __init__(self, fast: int, slow: int, signal: int) -> None:
        self._fast = _Ema(fast)
        self._slow = _Ema(slow)
        self._signal = _Ema(signal)

    def push(self, close: Decimal) -> tuple[Decimal | None, ...]:
        fast = self._fast.update(close)
        slow = self._slow.update(close)
        if fast is None or slow is None:
            return (None, None, None)
        line = fast - slow
        signal = self._signal.update(line)
        return (line, signal, None if signal is None else line - signal)


def _stream(key: _Key) -> _Sma | _Ema | _Rsi | _Macd:
    if key[0] == "sma":
        return _Sma(int(key[1]))
    if key[0] == "ema":
        return _Ema(int(key[1]))
    if key[0] == "rsi":
        return _Rsi(int(key[1]))
    return _Macd(int(key[1]), int(key[2]), int(key[3]))


def _rsi_value(avg_gain: Decimal, avg_loss: Decimal) -> Decimal:
    if avg_loss == 0:
        return Decimal(50) if avg_gain == 0 else Decimal(100)
    return Decimal(100) - (Decimal(100) / (Decimal(1) + avg_gain / avg_loss))
