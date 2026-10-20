"""Three example builder strategies to try the builder and the optimizer.

They differ in indicators, exits, and parameter kinds: a moving-average
trend follower with a stop, an RSI rebound with target and stop, and a MACD
cross with an optional EMA trend filter and a trailing stop. They are
learning material, not recommendations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.application.builder import ParameterInput

_CLOSE: dict[str, Any] = {"type": "price", "field": "close", "offset": 0}
_IN_POSITION: dict[str, Any] = {"type": "in_position"}


@dataclass(frozen=True, slots=True)
class Example:
    name: str
    notes: str
    program: dict[str, Any]
    parameters: tuple[ParameterInput, ...]


def _param(name: str) -> dict[str, Any]:
    return {"type": "param", "name": name}


def _const(value: str) -> dict[str, Any]:
    return {"type": "const", "value": value}


def _indicator(kind: str, *args: str) -> dict[str, Any]:
    return {
        "type": "indicator",
        "kind": kind,
        "args": [_param(arg) for arg in args],
        "offset": 0,
    }


def _arith(op: str, left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    return {"type": "arith", "op": op, "left": left, "right": right}


def _compare(op: str, left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    return {"type": "compare", "op": op, "left": left, "right": right}


def _cross(
    direction: str, left: dict[str, Any], right: dict[str, Any]
) -> dict[str, Any]:
    return {"type": "cross", "direction": direction, "left": left, "right": right}


def _if(condition: dict[str, Any], *then: dict[str, Any]) -> dict[str, Any]:
    return {"type": "if", "condition": condition, "then": list(then), "else": []}


def _and(*items: dict[str, Any]) -> dict[str, Any]:
    return {"type": "and", "items": list(items)}


def _not(item: dict[str, Any]) -> dict[str, Any]:
    return {"type": "not", "item": item}


def _stop(price: dict[str, Any] | None, trail: dict[str, Any] | None = None) -> dict:
    return {"type": "set_stop", "price": price, "trail": trail}


def _program(*body: dict[str, Any]) -> dict[str, Any]:
    return {"ir_version": 1, "body": list(body)}


def _integer(
    name: str, default: int, low: int, high: int, step: int, enabled: bool = True
) -> ParameterInput:
    return ParameterInput(
        name, "integer", str(default), str(low), str(high), str(step), enabled
    )


def _decimal(
    name: str, default: str, low: str, high: str, step: str, enabled: bool = True
) -> ParameterInput:
    return ParameterInput(name, "decimal", default, low, high, step, enabled)


def _boolean(name: str, default: bool) -> ParameterInput:
    return ParameterInput(
        name, "boolean", "true" if default else "false", None, None, None, True
    )


def _sma_trend() -> Example:
    fast = _indicator("sma", "schnell")
    slow = _indicator("sma", "langsam")
    stop = _arith("*", _CLOSE, _arith("-", _const("1"), _param("stop_abstand")))
    return Example(
        name="Beispiel: SMA-Trendfolge",
        notes=(
            "Kauft, wenn die schnelle SMA die langsame nach oben kreuzt, mit "
            "Stop unter dem Schlusskurs; schließt beim Kreuz nach unten. "
            "140 Kandidaten."
        ),
        program=_program(
            _if(
                _and(_cross("above", fast, slow), _not(_IN_POSITION)),
                _stop(stop),
                {"type": "buy"},
            ),
            _if(_cross("below", fast, slow), {"type": "close"}),
        ),
        parameters=(
            _integer("schnell", 20, 10, 50, 10),
            _integer("langsam", 100, 50, 200, 25),
            _decimal("stop_abstand", "0.1", "0.05", "0.2", "0.05"),
        ),
    )


def _rsi_rebound() -> Example:
    rsi = _indicator("rsi", "periode")
    return Example(
        name="Beispiel: RSI-Rebound",
        notes=(
            "Kauft bei überverkauftem RSI mit Kursziel und festem Stop 10 % "
            "unter dem Einstieg; schließt, wenn der RSI die Ausstiegsschwelle "
            "überschreitet. Das Kursziel ist für die Optimierung abgeschaltet. "
            "75 Kandidaten."
        ),
        program=_program(
            _if(
                _and(_not(_IN_POSITION), _compare("<", rsi, _param("einstieg"))),
                {
                    "type": "set_target",
                    "price": _arith("*", _CLOSE, _param("ziel")),
                },
                _stop(_arith("*", _CLOSE, _const("0.9"))),
                {"type": "buy"},
            ),
            _if(
                _and(_IN_POSITION, _compare(">", rsi, _param("ausstieg"))),
                {"type": "close"},
            ),
        ),
        parameters=(
            _integer("periode", 14, 7, 21, 7),
            _decimal("einstieg", "30", "20", "40", "5"),
            _decimal("ausstieg", "65", "55", "75", "5"),
            _decimal("ziel", "1.1", "1.05", "1.2", "0.05", enabled=False),
        ),
    )


def _macd_filter() -> Example:
    args = ("schnell", "langsam", "signal")
    macd = _indicator("macd", *args)
    signal = _indicator("macd_signal", *args)
    trend = _compare(">", _CLOSE, _indicator("ema", "trend"))
    filtered = {"type": "or", "items": [_not(_param("trendfilter")), trend]}
    return Example(
        name="Beispiel: MACD mit Trendfilter",
        notes=(
            "Kauft beim MACD-Kreuz über die Signallinie, wahlweise nur über "
            "der EMA (Ja/Nein-Parameter), mit Trailing-Stop als Anteil vom "
            "Kurs; schließt beim Kreuz nach unten. Signal ist fest. "
            "162 Kandidaten."
        ),
        program=_program(
            _if(
                _and(_cross("above", macd, signal), _not(_IN_POSITION), filtered),
                _stop(None, _arith("*", _CLOSE, _param("trail"))),
                {"type": "buy"},
            ),
            _if(_cross("below", macd, signal), {"type": "close"}),
        ),
        parameters=(
            _integer("schnell", 12, 8, 16, 4),
            _integer("langsam", 26, 20, 32, 6),
            _integer("signal", 9, 5, 13, 4, enabled=False),
            _integer("trend", 200, 100, 200, 50),
            _boolean("trendfilter", True),
            _decimal("trail", "0.08", "0.04", "0.12", "0.04"),
        ),
    )


def examples() -> tuple[Example, ...]:
    return (_sma_trend(), _rsi_rebound(), _macd_filter())
