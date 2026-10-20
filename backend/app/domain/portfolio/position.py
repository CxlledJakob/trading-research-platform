"""Open position of one asset, derived from the account.

The account stays the source of truth: lots, cash, and the realized result.
The position adds the average entry price and, given a mark, the open
profit. A backtest or replay account holds one asset, so its realized result
is the asset's realized result.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.domain.ids import AssetId
from app.domain.money import Money
from app.domain.portfolio.account import Account
from app.domain.quantity import Quantity


@dataclass(frozen=True, slots=True)
class Position:
    asset_id: AssetId
    quantity: Quantity
    average_price: Money | None
    cost: Money
    realized: Money
    unrealized: Money | None

    @property
    def is_open(self) -> bool:
        return self.quantity.amount > 0


def position(
    account: Account, asset_id: AssetId, mark: Money | None = None
) -> Position:
    """Quantity-weighted entry price of the open lots, and the open profit."""
    lots = [lot for lot in account.lots if lot.asset_id == asset_id]
    quantity = sum((lot.quantity.amount for lot in lots), Decimal(0))
    cost = sum((lot.price.amount * lot.quantity.amount for lot in lots), Decimal(0))
    average = None if quantity == 0 else Money(cost / quantity, account.currency)
    unrealized = None
    if mark is not None:
        if mark.currency != account.currency:
            raise ValueError("mark price currency differs from the account")
        unrealized = Money(mark.amount * quantity - cost, account.currency)
    return Position(
        asset_id,
        Quantity(quantity),
        average,
        Money(cost, account.currency),
        account.realized,
        unrealized,
    )
