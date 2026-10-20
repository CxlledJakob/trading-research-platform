"""Strategy IR: canonical text, validation, indicators, and the runtime."""

import math
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.domain.analysis.indicators import macd, rsi, sma
from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import run_backtest
from app.domain.execution.costs import zero_costs
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.orders import OrderRole
from app.domain.portfolio.sizer import Sizer
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.quantity import Quantity
from app.domain.research.parameters import Parameter, ParameterSet, ParameterSpace
from app.domain.strategy.examples import SmaCross
from app.domain.strategy.ir import (
    And,
    Arith,
    ArithOp,
    Buy,
    Close,
    Compare,
    CompareOp,
    Const,
    Cross,
    CrossDirection,
    Flag,
    If,
    Indicator,
    IndicatorKind,
    InPosition,
    IrFormatError,
    IrStrategy,
    IrValidationError,
    Not,
    Or,
    Param,
    Price,
    PriceField,
    Program,
    Sell,
    SetStop,
    SetTarget,
    Volume,
    dumps,
    loads,
    problems,
)
from app.domain.strategy.ir.runtime import _Ema, _Macd, _Rsi, _Sma

_ASSET = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="Siemens",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)
_EMPTY = ParameterSpace(())


def _bars(count: int = 150) -> list[Bar]:
    bars: list[Bar] = []
    previous = Decimal(100)
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    for index in range(count):
        close = Decimal(str(round(100 + 10 * math.sin(index / 6) + index * 0.05, 2)))
        bars.append(
            Bar(
                asset_id=_ASSET.asset_id,
                timeframe=Timeframe.DAILY,
                timestamp=start + timedelta(days=index),
                open=Money(previous, _ASSET.currency),
                high=Money(max(previous, close) + 1, _ASSET.currency),
                low=Money(min(previous, close) - 1, _ASSET.currency),
                close=Money(close, _ASSET.currency),
                volume=Quantity.of(1000 + index),
                adjustment=Adjustment.SPLIT,
                source="yfinance",
            )
        )
        previous = close
    return bars


def _sma(period: int | Param, offset: int = 0) -> Indicator:
    return Indicator(IndicatorKind.SMA, (period,), offset)


def _run(strategy, bars, sizer=None):
    return run_backtest(
        _ASSET,
        bars,
        strategy,
        zero_costs("EUR"),
        strategy_version=getattr(strategy, "version", "test"),
        run_id="run-test",
        sizer=sizer,
    )


def _units(quantity: str = "1") -> Sizer:
    return Sizer(SizingMethod.FIXED_UNITS, units=Quantity.of(quantity))


def _cross_program() -> Program:
    average = _sma(Param("period"))
    return Program(
        (
            If(
                Cross(CrossDirection.ABOVE, Price(), average),
                (If(Not(InPosition()), (Buy(),)),),
            ),
            If(Cross(CrossDirection.BELOW, Price(), average), (Close(),)),
        )
    )


_PERIOD = ParameterSpace((Parameter.integer("period", 20, 5, 50, 5),))


def test_canonical_text_round_trips_every_node() -> None:
    program = Program(
        (
            If(
                And(
                    (
                        Compare(
                            CompareOp.GTE, Price(PriceField.HIGH, 1), Const("1.50")
                        ),
                        Or((Flag(True), Param("enabled"))),
                        Not(InPosition()),
                        Compare(
                            CompareOp.NE,
                            Volume(2),
                            Indicator(IndicatorKind.MACD, (12, 26, 9)),
                        ),
                    )
                ),
                (
                    Buy(),
                    SetStop(Arith(ArithOp.MUL, Price(), Param("stop")), Const(3)),
                    SetTarget(Arith(ArithOp.ADD, Price(), Const(10))),
                ),
                (Sell(fraction=Const("0.5")), Sell(units=Const(2)), Close()),
            ),
        )
    )

    text = dumps(program)

    assert loads(text) == program
    assert dumps(loads(text)) == text
    assert '"value":"1.5"' in text
    assert text == dumps(loads(text.replace('"1.5"', '"1.500"')))


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('{"ir_version":2,"body":[{"type":"buy"}]}', "version"),
        ('{"ir_version":1,"body":[{"type":"jump"}]}', "unknown statement"),
        ('{"ir_version":1,"body":[{"type":"buy","size":1}]}', "exactly the fields"),
        ('{"ir_version":1,"body":[]}', "at least one statement"),
        ("not json", "not JSON"),
    ],
)
def test_reading_is_strict(text: str, message: str) -> None:
    with pytest.raises(IrFormatError, match=message):
        loads(text)


def test_validation_reports_every_problem_with_its_path() -> None:
    space = ParameterSpace(
        (
            Parameter.decimal("ratio", "0.5", "0.5", "1.5", "0.5"),
            Parameter.choice("mode", "a", ("a", "b")),
            Parameter.integer("fast", 10, 10, 30, 10),
            Parameter.integer("idle", 1, 1, 2),
        )
    )
    program = Program(
        (
            If(
                Param("mode"),
                (
                    Sell(fraction=Param("ratio")),
                    SetStop(trail=Const(0)),
                    SetTarget(Arith(ArithOp.DIV, Price(), Const(0))),
                ),
            ),
            If(
                Compare(
                    CompareOp.GT,
                    Indicator(IndicatorKind.MACD, (Param("fast"), 20, 9)),
                    Indicator(IndicatorKind.SMA, (Param("ratio"),)),
                ),
                (Close(),),
            ),
            If(Compare(CompareOp.GT, Param("missing"), Const(1)), (Close(),)),
        )
    )

    found = {(problem.path, problem.message) for problem in problems(program, space)}

    assert found == {
        ("body[0].condition", "parameter mode is not a boolean choice"),
        ("body[0].then[0].fraction", "fraction must not exceed 1"),
        ("body[0].then[1].trail", "value must be positive"),
        ("body[0].then[2].price.right", "division by zero"),
        ("body[1].condition.left", "macd fast period must stay below the slow period"),
        ("body[1].condition.right.args[0]", "parameter ratio is not an integer"),
        ("body[2].condition.left", "unknown parameter: missing"),
        ("body", "the program never buys"),
        ("parameters", "parameter is not used: idle"),
    }
    with pytest.raises(IrValidationError):
        IrStrategy(program, space)


def test_streaming_indicators_match_the_v1_functions() -> None:
    bars = _bars(120)
    streams = {
        "sma": _Sma(20),
        "ema": _Ema(15),
        "rsi": _Rsi(14),
        "macd": _Macd(12, 26, 9),
    }
    pushed = {
        name: [s.push(bar.close.amount) for bar in bars] for name, s in streams.items()
    }
    line, signal, histogram = macd(bars)

    assert [v[0] for v in pushed["sma"]] == [p.value for p in sma(bars, 20).points]
    assert [v[0] for v in pushed["rsi"]] == [p.value for p in rsi(bars, 14).points]
    assert [v[0] for v in pushed["macd"]] == [p.value for p in line.points]
    assert [v[1] for v in pushed["macd"]] == [p.value for p in signal.points]
    assert [v[2] for v in pushed["macd"]] == [p.value for p in histogram.points]
    assert pushed["ema"][13] == (None,)
    assert (
        pushed["ema"][14][0]
        == sum((b.close.amount for b in bars[:15]), Decimal(0)) / 15
    )


def test_an_ir_cross_reproduces_the_v1_sma_cross_fill_for_fill() -> None:
    bars = _bars()
    sizing = Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of("5"))

    v1 = _run(SmaCross(sizing, 20), bars)
    ir = _run(IrStrategy(_cross_program(), _PERIOD), bars, sizer=_units("5"))

    assert len(v1.fills) > 4
    assert [(f.order.timestamp, f.order.intent.role, f.price) for f in ir.fills] == [
        (f.order.timestamp, f.order.intent.role, f.price) for f in v1.fills
    ]


def test_parameters_bind_and_change_the_version() -> None:
    bars = _bars()
    default = IrStrategy(_cross_program(), _PERIOD)
    longer = IrStrategy(_cross_program(), _PERIOD, ParameterSet.of({"period": 40}))
    v1 = _run(
        SmaCross(Sizing(SizingMethod.FIXED_UNITS, units=Quantity.of("1")), 40), bars
    )

    assert default.version != longer.version
    assert default.version == IrStrategy(_cross_program(), _PERIOD).version
    assert [f.price for f in _run(longer, bars, _units()).fills] == [
        f.price for f in v1.fills
    ]
    with pytest.raises(ValueError, match="outside"):
        IrStrategy(_cross_program(), _PERIOD, ParameterSet.of({"period": 7}))


def test_unknown_conditions_run_neither_branch() -> None:
    program = Program(
        (If(Not(Compare(CompareOp.LT, Price(), _sma(5))), (Buy(),), (Buy(),)),)
    )

    result = _run(IrStrategy(program, _EMPTY), _bars(10), _units())

    assert result.fills[0].order.timestamp == _bars(10)[5].timestamp


def test_an_exit_beats_a_buy_at_the_same_close() -> None:
    program = Program((If(InPosition(), (Buy(), Close()), (Buy(),)),))

    result = _run(IrStrategy(program, _EMPTY), _bars(6), _units())

    assert [f.order.intent.role for f in result.fills] == [
        OrderRole.ENTRY,
        OrderRole.EXIT,
        OrderRole.ENTRY,
        OrderRole.EXIT,
        OrderRole.ENTRY,
        OrderRole.END,
    ]


def test_sell_takes_a_fraction_or_units_while_a_position_is_open() -> None:
    program = Program(
        (
            If(Not(InPosition()), (Buy(),)),
            If(InPosition(), (Sell(fraction=Const("0.5")), Sell(units=Const(9)))),
        )
    )

    result = _run(IrStrategy(program, _EMPTY), _bars(5), _units("8"))

    assert [f.order.intent.quantity for f in result.fills] == [
        Quantity.of(8),
        Quantity.of(4),
        Quantity.of(2),
        Quantity.of(1),
        Quantity.of(1),
    ]
    assert result.fills[-1].order.intent.role is OrderRole.END
    assert result.rejections == ()


def test_unknown_protection_blocks_the_buy_and_known_protection_applies() -> None:
    stop = Arith(ArithOp.MUL, _sma(5), Const("0.9"))
    program = Program(
        (
            If(
                Not(InPosition()),
                (
                    Buy(),
                    SetStop(stop, Const(4)),
                    SetTarget(Arith(ArithOp.ADD, Price(), Const(50))),
                ),
            ),
        )
    )
    bars = _bars(12)

    result = _run(IrStrategy(program, _EMPTY), bars, _units())

    assert result.fills[0].order.timestamp == bars[5].timestamp
    stop_ticket = next(t for t in result.orders if t.role is OrderRole.STOP)
    target_ticket = next(t for t in result.orders if t.role is OrderRole.TARGET)
    assert stop_ticket.price.amount >= sum(
        b.close.amount for b in bars[:5]
    ) / 5 * Decimal("0.9")
    assert target_ticket.price.amount == bars[4].close.amount + 50


def test_a_boolean_parameter_switches_a_branch() -> None:
    space = ParameterSpace((Parameter.boolean("enabled", False),))
    program = Program((If(Param("enabled"), (Buy(),)),))

    off = _run(IrStrategy(program, space), _bars(5), _units())
    on = _run(
        IrStrategy(program, space, ParameterSet.of({"enabled": True})),
        _bars(5),
        _units(),
    )

    assert off.fills == ()
    assert on.fills


def test_a_strategy_object_restarts_for_a_new_series() -> None:
    strategy = IrStrategy(_cross_program(), _PERIOD)
    bars = _bars()

    first = _run(strategy, bars, _units())
    shorter = _run(strategy, bars[:100], _units())
    again = _run(strategy, bars, _units())

    assert [f.price for f in again.fills] == [f.price for f in first.fills]
    assert len(shorter.fills) <= len(first.fills)
