"""Run one case through Backtrader.

The strategy decides at the last bar of each day. On daily data that is the
daily bar. On 4H data it is the 20:00 bar, so a market order fills at the
next day's first 4H open, which is the daily open. Protection is a bracket
(stop and limit, one cancels the other). A trail is a StopTrail order sent
when the entry has filled. Backtrader has no spread, so spread and slippage
are one slippage fraction.
"""

from __future__ import annotations

from datetime import timedelta, timezone

import backtrader as bt

from scripts.backtrader_poc.cases import (
    UNITS,
    Case,
    Costs,
    daily_bar,
    day_start,
    four_hour_start,
)
from scripts.backtrader_poc.compare import PocFill

STARTING_CASH = 10000.0


class _ListFeed(bt.feed.DataBase):
    params = (("rows", ()),)

    def start(self) -> None:
        super().start()
        self._index = 0

    def _load(self) -> bool:
        if self._index >= len(self.p.rows):
            return False
        stamp, open_, high, low, close = self.p.rows[self._index]
        self._index += 1
        self.lines.datetime[0] = bt.date2num(stamp)
        self.lines.open[0] = open_
        self.lines.high[0] = high
        self.lines.low[0] = low
        self.lines.close[0] = close
        self.lines.volume[0] = 1.0
        self.lines.openinterest[0] = 0.0
        return True


class _Commission(bt.CommInfoBase):
    """V1 commission: max(minimum, fixed + rate × notional), capped."""

    params = (
        ("stocklike", True),
        ("commtype", bt.CommInfoBase.COMM_FIXED),
        ("fixed", 0.0),
        ("rate", 0.0),
        ("minimum", 0.0),
        ("maximum", None),
    )

    def _getcommission(self, size, price, pseudoexec):
        raw = self.p.fixed + abs(size) * price * self.p.rate
        fee = max(raw, self.p.minimum)
        if self.p.maximum is not None:
            fee = min(fee, self.p.maximum)
        return fee


class _Scripted(bt.Strategy):
    params = (("steps", None), ("fills", None))

    def __init__(self) -> None:
        self._children: list[bt.Order] = []
        self._trail: float | None = None

    def next(self) -> None:
        step = self.p.steps.get(len(self) - 1)
        if step is None:
            return
        if step.exit:
            for order in self._children:
                if order.alive():
                    self.cancel(order)
            self._children = []
            self.close()
        if not step.enter:
            return
        if step.trail is not None:
            self._trail = float(step.trail)
            self.buy(size=UNITS)
        elif step.stop or step.target:
            orders = self.buy_bracket(
                size=UNITS,
                exectype=bt.Order.Market,
                stopprice=None if step.stop is None else float(step.stop),
                stopexec=bt.Order.Stop if step.stop else None,
                limitprice=None if step.target is None else float(step.target),
                limitexec=bt.Order.Limit if step.target else None,
            )
            self._children = [order for order in orders[1:] if order is not None]
        else:
            self.buy(size=UNITS)

    def notify_order(self, order: bt.Order) -> None:
        if order.status != order.Completed:
            return
        stamp = bt.num2date(order.executed.dt) + timedelta(milliseconds=500)
        stamp = stamp.replace(microsecond=0, tzinfo=timezone.utc)
        self.p.fills.append(
            PocFill(
                timestamp=stamp,
                side="buy" if order.isbuy() else "sell",
                kind=_kind(order),
                price=order.executed.price,
                quantity=abs(order.executed.size),
                fee=order.executed.comm,
            )
        )
        if order.isbuy() and self._trail is not None:
            trail, self._trail = self._trail, None
            self._children = [
                self.sell(size=UNITS, exectype=bt.Order.StopTrail, trailamount=trail)
            ]


def _kind(order: bt.Order) -> str:
    if order.exectype in (bt.Order.Stop, bt.Order.StopTrail):
        return "stop"
    if order.exectype == bt.Order.Limit:
        return "target"
    return "entry" if order.isbuy() else "exit"


def run_theirs(case: Case) -> tuple[PocFill, ...]:
    if case.use_4h:
        rows = [
            (four_hour_start(index, slot).replace(tzinfo=None), *map(float, ohlc))
            for index, day in enumerate(case.days)
            for slot, ohlc in enumerate(day)
        ]
        feed = _ListFeed(rows=rows, timeframe=bt.TimeFrame.Minutes, compression=240)
        bars_per_day = 6
    else:
        rows = [
            (day_start(index).replace(tzinfo=None), *map(float, daily_bar(day)))
            for index, day in enumerate(case.days)
        ]
        feed = _ListFeed(rows=rows, timeframe=bt.TimeFrame.Days)
        bars_per_day = 1
    steps = {(day + 1) * bars_per_day - 1: step for day, step in case.steps.items()}
    fills: list[PocFill] = []
    cerebro = bt.Cerebro(stdstats=False)
    cerebro.adddata(feed)
    cerebro.broker.setcash(STARTING_CASH)
    if case.costs is not None:
        _apply_costs(cerebro, case.costs, case.backtrader_slippage_defaults)
    cerebro.addstrategy(_Scripted, steps=steps, fills=fills)
    cerebro.run()
    return tuple(fills)


def _apply_costs(cerebro: bt.Cerebro, costs: Costs, defaults: bool) -> None:
    cerebro.broker.addcommissioninfo(
        _Commission(
            fixed=float(costs.fixed),
            rate=float(costs.percent),
            minimum=float(costs.minimum),
            maximum=None if costs.maximum is None else float(costs.maximum),
        )
    )
    adverse = float(costs.spread) + float(costs.slippage)
    if defaults:
        cerebro.broker.set_slippage_perc(adverse)
    else:
        cerebro.broker.set_slippage_perc(
            adverse, slip_open=True, slip_match=True, slip_out=True
        )
