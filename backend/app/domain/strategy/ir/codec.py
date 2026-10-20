"""Canonical JSON text of a program.

Keys are sorted, there is no whitespace, and numbers are decimal text, so one
program always has one text. That text is what a builder strategy version
stores. Reading is strict: unknown node types and unknown or missing fields
are errors.
"""

from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from typing import Any

from app.domain.strategy.ir.nodes import (
    IR_VERSION,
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
    PriceField,
    Program,
    Sell,
    SetStop,
    SetTarget,
    Statement,
    Value,
    Volume,
)


class IrFormatError(ValueError):
    """The text is not a valid program."""


def dumps(program: Program) -> str:
    data = {
        "ir_version": program.version,
        "body": [_statement(s) for s in program.body],
    }
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def loads(text: str) -> Program:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise IrFormatError("program text is not JSON") from exc
    try:
        _keys(data, {"ir_version", "body"}, "program")
        if data["ir_version"] != IR_VERSION:
            raise IrFormatError("unknown IR version")
        return Program(_list(data["body"], _read_statement, "body"))
    except IrFormatError:
        raise
    except (TypeError, ValueError, KeyError) as exc:
        raise IrFormatError(str(exc)) from exc


def _value(node: Value) -> dict[str, Any]:
    if isinstance(node, Const):
        return {"type": "const", "value": _number(node.value)}
    if isinstance(node, Param):
        return {"type": "param", "name": node.name}
    if isinstance(node, Price):
        return {"type": "price", "field": node.field.value, "offset": node.offset}
    if isinstance(node, Volume):
        return {"type": "volume", "offset": node.offset}
    if isinstance(node, Indicator):
        return {
            "type": "indicator",
            "kind": node.kind.value,
            "args": [_value(a) if isinstance(a, Param) else a for a in node.args],
            "offset": node.offset,
        }
    return {
        "type": "arith",
        "op": node.op.value,
        "left": _value(node.left),
        "right": _value(node.right),
    }


def _condition(node: Condition) -> dict[str, Any]:
    if isinstance(node, Compare):
        return {
            "type": "compare",
            "op": node.op.value,
            "left": _value(node.left),
            "right": _value(node.right),
        }
    if isinstance(node, Cross):
        return {
            "type": "cross",
            "direction": node.direction.value,
            "left": _value(node.left),
            "right": _value(node.right),
        }
    if isinstance(node, And | Or):
        kind = "and" if isinstance(node, And) else "or"
        return {"type": kind, "items": [_condition(item) for item in node.items]}
    if isinstance(node, Not):
        return {"type": "not", "item": _condition(node.item)}
    if isinstance(node, Flag):
        return {"type": "flag", "value": node.value}
    if isinstance(node, InPosition):
        return {"type": "in_position"}
    return {"type": "param", "name": node.name}


def _statement(node: Statement) -> dict[str, Any]:
    if isinstance(node, If):
        return {
            "type": "if",
            "condition": _condition(node.condition),
            "then": [_statement(s) for s in node.then],
            "else": [_statement(s) for s in node.otherwise],
        }
    if isinstance(node, Buy):
        return {"type": "buy"}
    if isinstance(node, Close):
        return {"type": "close"}
    if isinstance(node, Sell):
        return {
            "type": "sell",
            "fraction": _optional(node.fraction),
            "units": _optional(node.units),
        }
    if isinstance(node, SetStop):
        return {
            "type": "set_stop",
            "price": _optional(node.price),
            "trail": _optional(node.trail),
        }
    return {"type": "set_target", "price": _value(node.price)}


def _optional(node: Value | None) -> dict[str, Any] | None:
    return None if node is None else _value(node)


def _number(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text


_VALUE_FIELDS = {
    "const": {"value"},
    "param": {"name"},
    "price": {"field", "offset"},
    "volume": {"offset"},
    "indicator": {"kind", "args", "offset"},
    "arith": {"op", "left", "right"},
}
_CONDITION_FIELDS = {
    "compare": {"op", "left", "right"},
    "cross": {"direction", "left", "right"},
    "and": {"items"},
    "or": {"items"},
    "not": {"item"},
    "flag": {"value"},
    "in_position": set(),
    "param": {"name"},
}
_STATEMENT_FIELDS = {
    "if": {"condition", "then", "else"},
    "buy": set(),
    "close": set(),
    "sell": {"fraction", "units"},
    "set_stop": {"price", "trail"},
    "set_target": {"price"},
}


def _read_value(data: Any) -> Value:
    kind = _typed(data, _VALUE_FIELDS, "value")
    if kind == "const":
        return Const(_parse_number(data["value"]))
    if kind == "param":
        return Param(_text(data["name"]))
    if kind == "price":
        return Price(PriceField(data["field"]), _int(data["offset"]))
    if kind == "volume":
        return Volume(_int(data["offset"]))
    if kind == "indicator":
        args = tuple(
            Param(_text(a["name"])) if isinstance(a, dict) and _param(a) else _int(a)
            for a in _list(data["args"], lambda item: item, "args")
        )
        return Indicator(IndicatorKind(data["kind"]), args, _int(data["offset"]))
    return Arith(
        ArithOp(data["op"]), _read_value(data["left"]), _read_value(data["right"])
    )


def _read_condition(data: Any) -> Condition:
    kind = _typed(data, _CONDITION_FIELDS, "condition")
    if kind == "compare":
        return Compare(
            CompareOp(data["op"]), _read_value(data["left"]), _read_value(data["right"])
        )
    if kind == "cross":
        return Cross(
            CrossDirection(data["direction"]),
            _read_value(data["left"]),
            _read_value(data["right"]),
        )
    if kind in {"and", "or"}:
        items = _list(data["items"], _read_condition, "items")
        return And(items) if kind == "and" else Or(items)
    if kind == "not":
        return Not(_read_condition(data["item"]))
    if kind == "flag":
        if not isinstance(data["value"], bool):
            raise IrFormatError("a flag is true or false")
        return Flag(data["value"])
    if kind == "in_position":
        return InPosition()
    return Param(_text(data["name"]))


def _read_statement(data: Any) -> Statement:
    kind = _typed(data, _STATEMENT_FIELDS, "statement")
    if kind == "if":
        return If(
            _read_condition(data["condition"]),
            _list(data["then"], _read_statement, "then"),
            _list(data["else"], _read_statement, "else"),
        )
    if kind == "buy":
        return Buy()
    if kind == "close":
        return Close()
    if kind == "sell":
        return Sell(_read_optional(data["fraction"]), _read_optional(data["units"]))
    if kind == "set_stop":
        return SetStop(_read_optional(data["price"]), _read_optional(data["trail"]))
    return SetTarget(_read_value(data["price"]))


def _read_optional(data: Any) -> Value | None:
    return None if data is None else _read_value(data)


def _typed(data: Any, fields: dict[str, set[str]], label: str) -> str:
    if not isinstance(data, dict) or not isinstance(data.get("type"), str):
        raise IrFormatError(f"{label} needs a type")
    kind = data["type"]
    if kind not in fields:
        raise IrFormatError(f"unknown {label} type: {kind}")
    _keys(data, fields[kind] | {"type"}, kind)
    return kind


def _keys(data: Any, expected: set[str], label: str) -> None:
    if not isinstance(data, dict) or set(data) != expected:
        raise IrFormatError(f"{label} must have exactly the fields {sorted(expected)}")


def _param(data: dict[str, Any]) -> bool:
    _keys(data, {"type", "name"}, "param")
    if data["type"] != "param":
        raise IrFormatError("an indicator argument is an integer or a parameter")
    return True


def _list(data: Any, read: Any, label: str) -> tuple[Any, ...]:
    if not isinstance(data, list):
        raise IrFormatError(f"{label} must be a list")
    return tuple(read(item) for item in data)


def _text(data: Any) -> str:
    if not isinstance(data, str):
        raise IrFormatError("expected text")
    return data


def _int(data: Any) -> int:
    if isinstance(data, bool) or not isinstance(data, int):
        raise IrFormatError("expected an integer")
    return data


def _parse_number(data: Any) -> Decimal:
    if not isinstance(data, str):
        raise IrFormatError("numbers are decimal text")
    try:
        return Decimal(data)
    except InvalidOperation as exc:
        raise IrFormatError("numbers are decimal text") from exc
