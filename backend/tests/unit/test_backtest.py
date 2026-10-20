"""Chronological backtests on synthetic daily and 4H bars."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.backtesting import Decision, Protection, run_backtest
from app.domain.execution.costs import CostProfile
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.orders import OrderRole
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.quantity import Quantity

_ASSET = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="Siemens",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)


def _bar(
    day: int,
    open_: str,
    high: str,
    low: str,
    close: str,
    *,
    hour: int = 0,
    timeframe: Timeframe = Timeframe.DAILY,
    source: str = "yfinance",
    adjustment: Adjustment = Adjustment.SPLIT,
) -> Bar:
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=timeframe,
        timestamp=datetime(2024, 1, day, hour, tzinfo=timezone.utc),
        open=Money.of(open_, "EUR"),
        high=Money.of(high, "EUR"),
        low=Money.of(low, "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=adjustment,
        source=source,
    )


def _units(quantity: str = "1", stop: str | None = None) -> Sizing:
    return Sizing(
        SizingMethod.FIXED_UNITS,
        units=Quantity.of(quantity),
        stop=None if stop is None else Money.of(stop, "EUR"),
    )


class _Script:
    def __init__(self, decisions: dict[int, Decision]) -> None:
        self._decisions = decisions
        self.lengths: list[int] = []

    def decide(self, context) -> Decision:
        self.lengths.append(len(context.daily))
        return self._decisions.get(len(context.daily), Decision())


def _run(daily, strategy, intraday=(), costs=None):
    return run_backtest(
        _ASSET,
        daily,
        strategy,
        costs if costs is not None else _zero(),
        intraday=intraday,
        strategy_version="test",
        run_id="run-test",
    )


def _zero() -> CostProfile:
    zero = Money.of(0, "EUR")
    return CostProfile(
        fixed=zero,
        percent=Decimal(0),
        minimum=zero,
        maximum=None,
        free_threshold=zero,
        spread=Decimal(0),
        slippage=Decimal(0),
    )


def test_close_signal_fills_at_the_next_open_and_not_on_the_same_bar() -> None:
    strategy = _Script({1: Decision(enter=_units())})
    result = _run(
        [
            _bar(1, "40", "50", "40", "50"),
            _bar(2, "60", "61", "59", "60"),
        ],
        strategy,
    )

    assert strategy.lengths == [1, 2]
    assert len(result.fills) == 2
    assert result.fills[0].order.timestamp == datetime(2024, 1, 2, tzinfo=timezone.utc)
    assert result.fills[0].price.amount == Decimal(60)
    assert result.fills[1].order.intent.role is OrderRole.END
    assert result.closed_at_end is True
    assert result.intrabar_resolution == "none"


def test_trade_from_reads_earlier_bars_without_trading_them() -> None:
    strategy = _Script({1: Decision(enter=_units()), 3: Decision(enter=_units())})
    bars = [_bar(day, "40", "50", "40", "50") for day in range(1, 5)]

    result = run_backtest(
        _ASSET,
        bars,
        strategy,
        _zero(),
        strategy_version="test",
        run_id="run-warmup",
        trade_from=bars[2].timestamp,
    )

    assert strategy.lengths == [1, 2, 3, 4]
    assert result.period_start == bars[2].timestamp
    assert result.fills[0].order.timestamp == bars[3].timestamp
    assert result.fills[0].price.amount == Decimal(40)


def test_a_single_bar_does_not_fill_the_signal() -> None:
    result = _run(
        [_bar(1, "40", "50", "40", "50")], _Script({1: Decision(enter=_units())})
    )

    assert result.fills == ()
    assert result.closed_at_end is False


def test_four_hour_bars_resolve_a_stop_the_daily_bar_would_miss() -> None:
    daily = [
        _bar(1, "100", "100", "100", "100"),
        _bar(2, "100", "101", "99", "100"),
        _bar(3, "100", "100", "100", "100"),
    ]
    intraday = [
        _bar(2, "100", "101", "89", "100", hour=8, timeframe=Timeframe.H4),
    ]
    entered = Decision(
        enter=_units(),
        protection=Protection(stop=Money.of("90", "EUR")),
    )
    result = _run(daily, _Script({1: entered}), intraday)

    assert result.intrabar_resolution == "4h"
    assert result.fills[1].order.intent.role is OrderRole.STOP
    assert result.fills[1].price.amount == Decimal(90)
    assert result.fills[1].order.timestamp.hour == 8


def test_missing_four_hour_bars_use_the_daily_range_and_record_it() -> None:
    result = _run(
        [
            _bar(1, "100", "100", "100", "100"),
            _bar(2, "100", "110", "89", "100"),
        ],
        _Script(
            {
                1: Decision(
                    enter=_units(),
                    protection=Protection(stop=Money.of("90", "EUR")),
                )
            }
        ),
    )

    assert result.intrabar_resolution == "daily"
    assert result.fills[1].price.amount == Decimal(90)
    assert result.execution_policy == "next_open_stop_price_v1"
    assert result.source == "yfinance"
    assert result.adjustment is Adjustment.SPLIT


def test_mixed_coverage_is_recorded() -> None:
    daily = [
        _bar(1, "100", "100", "100", "100"),
        _bar(2, "100", "101", "95", "100"),
        _bar(3, "100", "100", "80", "90"),
    ]
    intraday = [_bar(2, "100", "101", "95", "100", hour=8, timeframe=Timeframe.H4)]
    result = _run(
        daily,
        _Script(
            {
                1: Decision(
                    enter=_units(),
                    protection=Protection(stop=Money.of("90", "EUR")),
                )
            }
        ),
        intraday,
    )

    assert result.intrabar_resolution == "mixed"
    assert result.fills[-1].order.intent.role is OrderRole.STOP
    assert result.fills[-1].order.timestamp.day == 3


def test_stop_wins_when_the_same_bar_also_touches_the_target() -> None:
    intraday = [_bar(2, "100", "120", "80", "100", hour=8, timeframe=Timeframe.H4)]
    result = _run(
        [_bar(1, "100", "100", "100", "100"), _bar(2, "100", "120", "80", "100")],
        _Script(
            {
                1: Decision(
                    enter=_units(),
                    protection=Protection(
                        stop=Money.of("90", "EUR"),
                        target=Money.of("110", "EUR"),
                    ),
                )
            }
        ),
        intraday,
    )

    assert [fill.order.intent.role for fill in result.fills] == [
        OrderRole.ENTRY,
        OrderRole.STOP,
    ]


def test_an_earlier_four_hour_target_fills_before_a_later_stop() -> None:
    intraday = [
        _bar(2, "100", "115", "95", "112", hour=8, timeframe=Timeframe.H4),
        _bar(2, "112", "112", "80", "90", hour=16, timeframe=Timeframe.H4),
    ]
    result = _run(
        [_bar(1, "100", "100", "100", "100"), _bar(2, "100", "115", "80", "90")],
        _Script(
            {
                1: Decision(
                    enter=_units(),
                    protection=Protection(
                        stop=Money.of("90", "EUR"),
                        target=Money.of("110", "EUR"),
                    ),
                )
            }
        ),
        intraday,
    )

    assert [fill.order.intent.role for fill in result.fills] == [
        OrderRole.ENTRY,
        OrderRole.TARGET,
    ]
    assert result.fills[1].price.amount == Decimal(110)
    assert result.fills[1].order.timestamp.hour == 8


def test_trail_uses_the_high_only_after_the_bar() -> None:
    result = _run(
        [
            _bar(1, "100", "100", "100", "100"),
            _bar(2, "100", "120", "96", "110"),
            _bar(3, "115", "116", "108", "112"),
        ],
        _Script(
            {
                1: Decision(
                    enter=_units(),
                    protection=Protection(
                        stop=Money.of("90", "EUR"),
                        trail=Decimal(10),
                    ),
                )
            }
        ),
    )

    assert result.fills[0].order.timestamp.day == 2
    assert result.fills[1].order.timestamp.day == 3
    assert result.fills[1].order.intent.role is OrderRole.STOP
    assert result.fills[1].price.amount == Decimal(110)


def test_a_gap_through_the_stop_fills_at_the_stop_price() -> None:
    result = _run(
        [
            _bar(1, "100", "100", "100", "100"),
            _bar(2, "100", "100", "100", "100"),
            _bar(3, "80", "85", "70", "82"),
        ],
        _Script(
            {
                1: Decision(
                    enter=_units(),
                    protection=Protection(stop=Money.of("95", "EUR")),
                )
            }
        ),
    )

    assert result.fills[1].price.amount == Decimal(95)
    assert result.fills[1].order.reference_price.amount == Decimal(95)


def test_partial_exit_closes_the_oldest_lot() -> None:
    seen: list[Decimal] = []

    class _Watch(_Script):
        def decide(self, context) -> Decision:
            decision = super().decide(context)
            if len(context.daily) == 4 and context.account.lots:
                seen.append(context.account.lots[0].price.amount)
            return decision

    result = _run(
        [
            _bar(1, "100", "100", "100", "100"),
            _bar(2, "100", "100", "100", "100"),
            _bar(3, "120", "120", "120", "120"),
            _bar(4, "130", "130", "130", "130"),
            _bar(5, "140", "140", "140", "140"),
        ],
        _Watch(
            {
                1: Decision(enter=_units()),
                2: Decision(enter=_units()),
                3: Decision(exit_quantity=Quantity.of("1")),
            }
        ),
    )

    assert seen == [Decimal(120)]
    assert result.account.realized.amount == Decimal(50)
    assert result.closed_at_end is True


def test_fee_reduces_cash_on_the_entry_fill() -> None:
    one = Money.of("1", "EUR")
    zero = Money.of(0, "EUR")
    costs = CostProfile(
        fixed=one,
        percent=Decimal(0),
        minimum=one,
        maximum=None,
        free_threshold=zero,
        spread=Decimal(0),
        slippage=Decimal(0),
    )
    result = _run(
        [_bar(1, "100", "100", "100", "100"), _bar(2, "100", "100", "100", "100")],
        _Script({1: Decision(enter=_units())}),
        costs=costs,
    )

    assert result.fills[0].fee.amount == Decimal(1)
    assert result.account.fees.amount == Decimal(2)


def test_mixed_source_or_raw_stock_bars_are_rejected() -> None:
    daily = [_bar(1, "100", "100", "100", "100")]
    with pytest.raises(ValueError, match="one series"):
        _run(
            daily,
            _Script({}),
            [
                _bar(
                    1,
                    "100",
                    "100",
                    "100",
                    "100",
                    hour=8,
                    timeframe=Timeframe.H4,
                    source="alpaca",
                )
            ],
        )
    with pytest.raises(ValueError, match="one series"):
        _run(
            [_bar(1, "100", "100", "100", "100", adjustment=Adjustment.RAW)],
            _Script({}),
        )
