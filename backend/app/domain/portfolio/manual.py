"""Two manual euro books: portfolio and paper trading.

A book holds euro cash and lots priced in the asset currency. A trade
converts the notional with the euro rate that is current at that moment.
Later rate changes do not rewrite the cash that was already posted. Fees
are euro amounts and stay outside the lot price. Sells close the oldest
lot first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.ids import AssetId
from app.domain.market_data.time import to_utc
from app.domain.money import Money, starting_capital
from app.domain.orders.model import Side
from app.domain.portfolio.fx import EUR
from app.domain.quantity import Quantity

_NAMES = frozenset({"portfolio", "paper"})


@dataclass(frozen=True, slots=True)
class ManualLot:
    """One open buy, priced in the asset currency."""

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
class BookTrade:
    """One posted manual trade. Realized profit is already in euro."""

    trade_id: str
    asset_id: AssetId
    side: Side
    quantity: Quantity
    price: Money
    fee: Money
    rate: Decimal
    cash_after: Money
    realized: Money
    traded_at: datetime


@dataclass(frozen=True, slots=True)
class PositionMark:
    """Open quantity valued at one instrument price and one euro rate."""

    quantity: Quantity
    average: Money
    value: Money
    value_eur: Money
    unrealized_eur: Money


@dataclass(frozen=True, slots=True)
class Book:
    """Euro cash, open lots, and the trades that produced them."""

    name: str
    cash: Money
    lots: tuple[ManualLot, ...]
    trades: tuple[BookTrade, ...]

    def __post_init__(self) -> None:
        if self.name not in _NAMES:
            raise ValueError("unknown manual account")
        if not isinstance(self.cash, Money) or self.cash.currency != EUR:
            raise ValueError("manual cash must be euro")


def open_book(name: str) -> Book:
    """Open one empty book at 10000 euro."""
    return Book(name, starting_capital(EUR), (), ())


def apply_trade(
    book: Book,
    *,
    trade_id: str,
    asset_id: AssetId,
    side: Side,
    quantity: Quantity,
    price: Money,
    fee: Money,
    rate: Decimal,
    traded_at: datetime,
) -> Book:
    """Buy or sell. The rate converts one unit of the price currency into euro."""
    _check_trade(trade_id, asset_id, side, quantity, price, fee, rate, traded_at)
    if side is Side.BUY:
        return _buy(book, trade_id, asset_id, quantity, price, fee, rate, traded_at)
    return _sell(book, trade_id, asset_id, quantity, price, fee, rate, traded_at)


def mark_position(
    lots: tuple[ManualLot, ...],
    asset_id: AssetId,
    last: Money,
    rate: Decimal,
) -> PositionMark:
    """Value one asset. The rate is euro per one unit of the price currency."""
    held = tuple(lot for lot in lots if lot.asset_id == asset_id)
    if not held:
        raise ValueError("position is empty")
    if not isinstance(last, Money) or last.amount <= 0:
        raise ValueError("mark price must be positive")
    if not isinstance(rate, Decimal) or isinstance(rate, bool) or rate <= 0:
        raise ValueError("euro rate must be positive")
    currency = held[0].price.currency
    if last.currency != currency:
        raise ValueError("mark price currency differs from the lots")
    quantity = Decimal(0)
    cost = Decimal(0)
    unrealized = Decimal(0)
    for lot in held:
        if lot.price.currency != currency:
            raise ValueError("lots of one asset must share one currency")
        quantity += lot.quantity.amount
        cost += lot.price.amount * lot.quantity.amount
        unrealized += (last.amount - lot.price.amount) * lot.quantity.amount
    return PositionMark(
        Quantity(quantity),
        Money(_plain(cost / quantity), currency),
        Money(_plain(last.amount * quantity), currency),
        Money(_plain(last.amount * quantity * rate), EUR),
        Money(_plain(unrealized * rate), EUR),
    )


def _buy(
    book: Book,
    trade_id: str,
    asset_id: AssetId,
    quantity: Quantity,
    price: Money,
    fee: Money,
    rate: Decimal,
    traded_at: datetime,
) -> Book:
    cost = _eur(price.amount * quantity.amount, rate).add(fee)
    cash = _settled(book.cash.subtract(cost))
    if cash.amount < 0:
        raise ValueError("insufficient cash")
    lot = ManualLot(asset_id, quantity, price, traded_at)
    posted = _posted(
        trade_id,
        asset_id,
        Side.BUY,
        quantity,
        price,
        fee,
        rate,
        cash,
        _eur(Decimal(0), rate),
        traded_at,
    )
    return Book(book.name, cash, book.lots + (lot,), book.trades + (posted,))


def _sell(
    book: Book,
    trade_id: str,
    asset_id: AssetId,
    quantity: Quantity,
    price: Money,
    fee: Money,
    rate: Decimal,
    traded_at: datetime,
) -> Book:
    remaining = quantity.amount
    realized = Decimal(0)
    kept: list[ManualLot] = []
    for lot in book.lots:
        if lot.asset_id != asset_id or remaining == 0:
            kept.append(lot)
            continue
        if lot.price.currency != price.currency:
            raise ValueError("sell currency differs from the lot")
        closing = lot.quantity.amount if lot.quantity.amount <= remaining else remaining
        realized += (price.amount - lot.price.amount) * closing
        leftover = lot.quantity.amount - closing
        if leftover > 0:
            kept.append(
                ManualLot(lot.asset_id, Quantity(leftover), lot.price, lot.opened_at)
            )
        remaining -= closing
    if remaining > 0:
        raise ValueError("sell exceeds the open position")
    proceeds = _eur(price.amount * quantity.amount, rate).subtract(fee)
    cash = _settled(book.cash.add(proceeds))
    if cash.amount < 0:
        raise ValueError("insufficient cash")
    posted = _posted(
        trade_id,
        asset_id,
        Side.SELL,
        quantity,
        price,
        fee,
        rate,
        cash,
        _settled(_eur(realized, rate).subtract(fee)),
        traded_at,
    )
    return Book(book.name, cash, tuple(kept), book.trades + (posted,))


def _posted(
    trade_id: str,
    asset_id: AssetId,
    side: Side,
    quantity: Quantity,
    price: Money,
    fee: Money,
    rate: Decimal,
    cash: Money,
    realized: Money,
    traded_at: datetime,
) -> BookTrade:
    return BookTrade(
        trade_id,
        asset_id,
        side,
        quantity,
        price,
        fee,
        rate,
        cash,
        realized,
        to_utc(traded_at),
    )


def _eur(amount: Decimal, rate: Decimal) -> Money:
    return Money(_plain(amount * rate), EUR)


def _settled(amount: Money) -> Money:
    return Money(_plain(amount.amount), amount.currency)


def _plain(amount: Decimal) -> Decimal:
    return amount.normalize()


def _check_trade(
    trade_id: str,
    asset_id: AssetId,
    side: Side,
    quantity: Quantity,
    price: Money,
    fee: Money,
    rate: Decimal,
    traded_at: datetime,
) -> None:
    if not isinstance(trade_id, str) or not trade_id.strip():
        raise ValueError("trade id must not be blank")
    if not isinstance(asset_id, AssetId):
        raise TypeError("asset_id must be an AssetId")
    if not isinstance(side, Side):
        raise TypeError("side must be a Side")
    if not isinstance(quantity, Quantity) or quantity.amount <= 0:
        raise ValueError("quantity must be positive")
    if not isinstance(price, Money) or price.amount <= 0:
        raise ValueError("price must be positive")
    if not isinstance(fee, Money) or fee.currency != EUR or fee.amount < 0:
        raise ValueError("fee must be a non-negative euro amount")
    if price.currency.code == "EUR" and rate != Decimal(1):
        raise ValueError("euro price uses a rate of 1")
    if not isinstance(rate, Decimal) or isinstance(rate, bool) or rate <= 0:
        raise ValueError("euro rate must be positive")
    to_utc(traded_at)
