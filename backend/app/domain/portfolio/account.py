"""Cash, FIFO lots, and profit in one currency.

Each buy is its own lot. A sell closes the oldest lot of that asset first.
The realized result is the sell price minus that lot price, times the closed
quantity. Fees reduce cash and are not folded into the lot price. V1 does
not convert currencies and does not open a short position.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal

from app.domain.ids import AssetId
from app.domain.market_data.time import to_utc
from app.domain.money import Currency, Money, starting_capital
from app.domain.orders.model import Fill, Side
from app.domain.quantity import Quantity


@dataclass(frozen=True, slots=True)
class Lot:
    """One open buy that has not been fully sold."""

    asset_id: AssetId
    quantity: Quantity
    price: Money
    opened_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.asset_id, AssetId):
            raise TypeError("asset_id must be an AssetId")
        if not isinstance(self.quantity, Quantity) or self.quantity.amount <= 0:
            raise ValueError("lot quantity must be positive")
        if not isinstance(self.price, Money) or self.price.amount <= 0:
            raise ValueError("lot price must be positive")
        object.__setattr__(self, "opened_at", to_utc(self.opened_at))


@dataclass(frozen=True, slots=True)
class CashEntry:
    """One cash movement and the balance after it."""

    timestamp: datetime
    amount: Money
    balance: Money
    label: str

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Money) or not isinstance(self.balance, Money):
            raise TypeError("cash amounts must be Money")
        if self.amount.currency != self.balance.currency:
            raise ValueError("cash amounts must share one currency")
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("cash label must not be blank")
        object.__setattr__(self, "timestamp", to_utc(self.timestamp))
        object.__setattr__(self, "label", self.label.strip())


@dataclass(frozen=True, slots=True)
class Account:
    """One currency, open lots, and the cash ledger."""

    currency: Currency
    starting: Money
    cash: Money
    lots: tuple[Lot, ...]
    ledger: tuple[CashEntry, ...]
    realized: Money
    fees: Money

    def __post_init__(self) -> None:
        if not isinstance(self.currency, Currency):
            raise TypeError("currency must be a Currency")
        for label, amount in (
            ("starting capital", self.starting),
            ("cash", self.cash),
            ("realized result", self.realized),
            ("fees", self.fees),
        ):
            if not isinstance(amount, Money):
                raise TypeError(f"{label} must be Money")
            if amount.currency != self.currency:
                raise ValueError("account amounts must share one currency")
        if self.starting.amount <= 0:
            raise ValueError("starting capital must be positive")
        if self.fees.amount < 0:
            raise ValueError("fees cannot be negative")


def open_account(
    currency: Currency | str,
    *,
    timestamp: datetime,
    capital: Money | None = None,
) -> Account:
    """Open an account at 10000 in its currency, or at a given capital."""
    parsed = currency if isinstance(currency, Currency) else Currency.parse(currency)
    starting = starting_capital(parsed) if capital is None else capital
    if starting.currency != parsed:
        raise ValueError("capital currency differs from the account")
    if starting.amount <= 0:
        raise ValueError("starting capital must be positive")
    zero = Money(Decimal(0), parsed)
    entry = CashEntry(timestamp, starting, starting, "opening")
    return Account(parsed, starting, starting, (), (entry,), zero, zero)


def apply_fill(account: Account, fill: Fill) -> Account:
    """Apply one fill. A buy adds a lot. A sell closes oldest lots first."""
    _require_fill_currency(account, fill)
    if fill.order.intent.side is Side.BUY:
        return _buy(account, fill)
    return _sell(account, fill)


def position_quantity(account: Account, asset_id: AssetId) -> Quantity:
    """Return the open quantity of one asset."""
    total = Decimal(0)
    for lot in account.lots:
        if lot.asset_id == asset_id:
            total += lot.quantity.amount
    return Quantity(total)


def equity(account: Account, marks: Mapping[AssetId, Money]) -> Money:
    """Cash plus the marked value of every open lot."""
    value = account.cash
    for lot in account.lots:
        value = value.add(_mark(account, marks, lot).multiply(lot.quantity.amount))
    return value


def unrealized(account: Account, marks: Mapping[AssetId, Money]) -> Money:
    """Open profit against lot prices at the given marks."""
    result = Money(Decimal(0), account.currency)
    for lot in account.lots:
        mark = _mark(account, marks, lot)
        result = result.add(
            Money(
                (mark.amount - lot.price.amount) * lot.quantity.amount,
                account.currency,
            )
        )
    return result


def _buy(account: Account, fill: Fill) -> Account:
    delta = fill.cash_delta()
    cash = account.cash.add(delta)
    if cash.amount < 0:
        raise ValueError("insufficient cash")
    lot = Lot(
        fill.order.intent.asset_id,
        fill.order.intent.quantity,
        fill.price,
        fill.order.timestamp,
    )
    return _record(account, fill, cash, account.lots + (lot,), account.realized)


def _sell(account: Account, fill: Fill) -> Account:
    asset_id = fill.order.intent.asset_id
    remaining = fill.order.intent.quantity.amount
    exit_price = fill.price.amount
    realized = Decimal(0)
    kept: list[Lot] = []
    for lot in account.lots:
        if lot.asset_id != asset_id or remaining == 0:
            kept.append(lot)
            continue
        closing = lot.quantity.amount if lot.quantity.amount <= remaining else remaining
        realized += (exit_price - lot.price.amount) * closing
        leftover = lot.quantity.amount - closing
        if leftover > 0:
            kept.append(replace(lot, quantity=Quantity(leftover)))
        remaining -= closing
    if remaining > 0:
        raise ValueError("sell exceeds the open position")
    cash = account.cash.add(fill.cash_delta())
    if cash.amount < 0:
        raise ValueError("insufficient cash")
    return _record(
        account,
        fill,
        cash,
        tuple(kept),
        account.realized.add(Money(realized, account.currency)),
    )


def _record(
    account: Account,
    fill: Fill,
    cash: Money,
    lots: tuple[Lot, ...],
    realized: Money,
) -> Account:
    delta = fill.cash_delta()
    entry = CashEntry(
        fill.order.timestamp,
        delta,
        cash,
        fill.order.intent.role.value,
    )
    return replace(
        account,
        cash=cash,
        lots=lots,
        ledger=account.ledger + (entry,),
        realized=realized,
        fees=account.fees.add(fill.fee),
    )


def _require_fill_currency(account: Account, fill: Fill) -> None:
    if fill.price.currency != account.currency:
        raise ValueError("fill currency differs from the account")


def _mark(account: Account, marks: Mapping[AssetId, Money], lot: Lot) -> Money:
    try:
        mark = marks[lot.asset_id]
    except KeyError as exc:
        raise ValueError("mark price is missing") from exc
    if not isinstance(mark, Money) or mark.currency != account.currency:
        raise ValueError("mark price currency differs from the account")
    if mark.amount <= 0:
        raise ValueError("mark price must be positive")
    return mark
