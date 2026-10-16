"""Small strategies that show the V1 decision port.

They are examples with explicit parameters, not a claim about which rule
makes money. ``SmaCross`` enters and exits on a close crossing its average.
``ProtectedEntry`` buys once and attaches a stop, an optional target, and an
optional trail.
"""

from __future__ import annotations

from decimal import Decimal

from app.domain.analysis.indicators import sma
from app.domain.money import Money
from app.domain.portfolio.account import position_quantity
from app.domain.portfolio.sizing import Sizing
from app.domain.quantity import Quantity
from app.domain.strategy.api import Decision, Protection, StrategyContext


class SmaCross:
    """Buy a cross above the simple average and sell a cross below it.

    A position is not increased. After a sale, a later cross up can enter
    again. The average uses only the bars in the context.
    """

    def __init__(self, sizing: Sizing, period: int = 50) -> None:
        if isinstance(period, bool) or not isinstance(period, int) or period < 1:
            raise ValueError("period must be a positive integer")
        self.sizing = sizing
        self.period = period

    @property
    def version(self) -> str:
        return f"sma-cross-{self.period}"

    def decide(self, context: StrategyContext) -> Decision:
        series = sma(context.daily, self.period)
        if len(series.points) < self.period + 1:
            return Decision()
        previous = series.points[-2].value
        current = series.points[-1].value
        if previous is None or current is None:
            return Decision()
        previous_close = context.daily[-2].close.amount
        close = context.daily[-1].close.amount
        held = position_quantity(context.account, context.asset.asset_id).amount > 0
        if held and previous_close >= previous and close < current:
            return Decision(exit_all=True)
        if not held and previous_close <= previous and close > current:
            return Decision(enter=self.sizing)
        return Decision()


class ProtectedEntry:
    """Buy on the first close and keep that protection until the position ends.

    A later flat account does not enter again. Passing a target quantity sells
    only that many shares at the target. The stop remains on the rest.
    """

    def __init__(
        self,
        sizing: Sizing,
        stop: Money,
        target: Money | None = None,
        trail: Decimal | None = None,
        target_quantity: Quantity | None = None,
    ) -> None:
        self._decision = Decision(
            enter=sizing,
            protection=Protection(
                stop=stop,
                target=target,
                target_quantity=target_quantity,
                trail=trail,
            ),
        )
        self._sent = False

    @property
    def version(self) -> str:
        return "protected-entry"

    def decide(self, context: StrategyContext) -> Decision:
        del context
        if self._sent:
            return Decision()
        self._sent = True
        return self._decision
