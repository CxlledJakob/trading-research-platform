"""Sizing configured for a run, separate from the strategy.

A strategy may ask to buy without a size. The run's sizer then turns that
request into a V1 sizing instruction at the entry open. A size the strategy
gives itself takes precedence.

Risk percent needs the distance to a stop. The stop comes from the
protection of the buy decision, or the protection already waiting when the
decision has none. With only a trail on a flat entry, it is the trail stop
at the entry open. Without any stop the buy is rejected.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.domain.money import Money
from app.domain.portfolio.sizing import Sizing, SizingMethod, percent_value
from app.domain.quantity import Quantity


@dataclass(frozen=True, slots=True)
class Sizer:
    method: SizingMethod
    compounding: bool = True
    units: Quantity | None = None
    amount: Money | None = None
    percent: Decimal | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.method, SizingMethod):
            raise TypeError("sizing method must be a SizingMethod")
        if self.method is SizingMethod.RISK_PERCENT:
            if not isinstance(self.compounding, bool):
                raise TypeError("compounding must be a bool")
            object.__setattr__(
                self, "percent", percent_value(self.percent, capped=False)
            )
            return
        instruction = self.instruction(None)
        object.__setattr__(self, "percent", instruction.percent)

    def instruction(self, stop: Money | None) -> Sizing:
        """V1 sizing for one entry. Only risk percent uses the stop."""
        if self.method is SizingMethod.RISK_PERCENT:
            return Sizing(
                self.method, self.compounding, percent=self.percent, stop=stop
            )
        return Sizing(
            self.method,
            self.compounding,
            units=self.units,
            amount=self.amount,
            percent=self.percent,
        )
