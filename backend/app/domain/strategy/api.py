"""Python strategy port.

A strategy sees the daily bars up to the current close and returns a
decision. The backtest fills that decision on the next daily open. Indicator
periods and order size are arguments of the strategy, not fixed by the engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from app.domain.assets.asset import Asset
from app.domain.decimals import to_decimal
from app.domain.market_data.bar import Bar
from app.domain.money import Money
from app.domain.portfolio.account import Account
from app.domain.portfolio.sizing import Sizing
from app.domain.quantity import Quantity


@dataclass(frozen=True, slots=True)
class Protection:
    """Stop, target, and trail active for later bars, not the bar just closed."""

    stop: Money | None = None
    target: Money | None = None
    target_quantity: Quantity | None = None
    trail: Decimal | None = None

    def __post_init__(self) -> None:
        if self.trail is not None:
            trail = to_decimal(self.trail)
            if trail <= 0:
                raise ValueError("trail must be positive")
            object.__setattr__(self, "trail", trail)
        if self.target_quantity is not None and self.target is None:
            raise ValueError("target quantity requires a target")
        if self.target_quantity is not None and self.target_quantity.amount <= 0:
            raise ValueError("target quantity must be positive")


@dataclass(frozen=True, slots=True)
class Decision:
    """Orders and protection to apply on the next daily open.

    ``buy`` asks for an entry sized by the run's sizer. An ``enter`` sizing
    takes precedence over it.
    """

    enter: Sizing | None = None
    exit_all: bool = False
    exit_quantity: Quantity | None = None
    protection: Protection | None = None
    buy: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.exit_all, bool):
            raise TypeError("exit_all must be a bool")
        if not isinstance(self.buy, bool):
            raise TypeError("buy must be a bool")
        if self.exit_all and self.exit_quantity is not None:
            raise ValueError("exit is either all or a quantity")
        if self.exit_quantity is not None and self.exit_quantity.amount <= 0:
            raise ValueError("exit quantity must be positive")


@dataclass(frozen=True, slots=True)
class StrategyContext:
    """State visible at a daily close. Later bars are not included."""

    asset: Asset
    timestamp: datetime
    daily: tuple[Bar, ...]
    account: Account
    protection: Protection


class Strategy(Protocol):
    """Decide from the current close. The engine owns fills and accounting."""

    def decide(self, context: StrategyContext) -> Decision:
        """Return the next action. An empty decision changes nothing."""
