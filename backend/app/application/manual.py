"""Use cases for the two manual euro accounts.

Portfolio and paper trading do not share cash or lots. They share one
undated euro rate per currency. A missing rate or a missing last daily
close leaves that position's euro value empty.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from app.application.errors import InvalidRequest, NotFound
from app.domain.assets.asset import Asset
from app.domain.decimals import to_decimal
from app.domain.ids import AssetId
from app.domain.market_data.bar import Timeframe, series_adjustment
from app.domain.money import Currency, Money
from app.domain.orders.model import Side
from app.domain.portfolio.fx import euro_rate
from app.domain.portfolio.manual import (
    Book,
    BookTrade,
    PositionMark,
    apply_trade,
    mark_position,
)
from app.domain.quantity import Quantity
from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.store import Storage

_NAMES = frozenset({"portfolio", "paper"})


@dataclass(frozen=True, slots=True)
class RateView:
    currency: str
    eur_per_unit: Decimal


@dataclass(frozen=True, slots=True)
class PositionView:
    asset: Asset
    quantity: Quantity
    average: Money
    last: Money | None
    value: Money | None
    value_eur: Money | None
    unrealized_eur: Money | None


@dataclass(frozen=True, slots=True)
class BookView:
    name: str
    cash: Money
    total_eur: Money | None
    positions: tuple[PositionView, ...]
    trades: tuple[BookTrade, ...]
    rates: tuple[RateView, ...]


class ManualBooks:
    """Read and change one manual account."""

    def __init__(self, storage: Storage) -> None:
        self._storage = storage

    def rates(self) -> tuple[RateView, ...]:
        return _rate_views(self._storage.manual.rates())

    def set_rate(self, currency: str, eur_per_unit: str) -> tuple[RateView, ...]:
        try:
            code = Currency.parse(currency).code
            amount = to_decimal(eur_per_unit)
            self._storage.manual.set_rate(code, amount)
        except (StorageError, TypeError, ValueError) as exc:
            raise InvalidRequest(_message(exc)) from exc
        return self.rates()

    def view(self, name: str) -> BookView:
        return self._view(self._load(name))

    def trade(
        self,
        name: str,
        asset_id: str,
        side: str,
        quantity: str,
        price: str,
        fee: str,
    ) -> BookView:
        book = self._load(name)
        asset = self._asset(asset_id)
        rates = self._storage.manual.rates()
        try:
            rate = euro_rate(asset.currency, rates)
            updated = apply_trade(
                book,
                trade_id=f"trade-{uuid4()}",
                asset_id=asset.asset_id,
                side=Side(side),
                quantity=Quantity.of(quantity),
                price=Money.of(price, asset.currency.code),
                fee=Money.of(fee, "EUR"),
                rate=rate,
                traded_at=datetime.now(timezone.utc),
            )
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(_message(exc)) from exc
        self._storage.manual.save(updated)
        return self._view(updated)

    def _load(self, name: str) -> Book:
        if name not in _NAMES:
            raise InvalidRequest("Unbekanntes Konto.")
        try:
            return self._storage.manual.load(name)
        except StorageError as exc:
            raise InvalidRequest(_message(exc)) from exc

    def _asset(self, asset_id: str) -> Asset:
        try:
            parsed = AssetId.parse(asset_id)
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(str(exc)) from exc
        asset = self._storage.assets.get(parsed)
        if asset is None:
            raise NotFound(f"asset not found: {asset_id}")
        return asset

    def _view(self, book: Book) -> BookView:
        rates = self._storage.manual.rates()
        positions = tuple(
            self._position(book, asset_id, rates) for asset_id in _asset_ids(book)
        )
        total = book.cash
        complete = True
        for position in positions:
            if position.value_eur is None:
                complete = False
                continue
            total = total.add(position.value_eur)
        ordered = tuple(sorted(positions, key=lambda item: item.asset.symbol))
        return BookView(
            book.name,
            book.cash,
            Money(total.amount.normalize(), total.currency) if complete else None,
            ordered,
            tuple(reversed(book.trades)),
            _rate_views(rates),
        )

    def _position(
        self,
        book: Book,
        asset_id: AssetId,
        rates: dict[str, Decimal],
    ) -> PositionView:
        asset = self._storage.assets.get(asset_id)
        if asset is None:
            raise NotFound(f"asset not found: {asset_id.value}")
        last = self._last_close(asset)
        held = tuple(lot for lot in book.lots if lot.asset_id == asset_id)
        quantity_amount = sum((lot.quantity.amount for lot in held), Decimal(0))
        cost = sum(
            (lot.price.amount * lot.quantity.amount for lot in held),
            Decimal(0),
        )
        quantity = Quantity(quantity_amount)
        average = Money((cost / quantity_amount).normalize(), held[0].price.currency)
        mark: PositionMark | None
        try:
            rate = euro_rate(asset.currency, rates)
            mark = (
                None if last is None else mark_position(book.lots, asset_id, last, rate)
            )
        except (TypeError, ValueError):
            mark = None
        if mark is None:
            return PositionView(asset, quantity, average, last, None, None, None)
        return PositionView(
            asset,
            mark.quantity,
            mark.average,
            last,
            mark.value,
            mark.value_eur,
            mark.unrealized_eur,
        )

    def _last_close(self, asset: Asset) -> Money | None:
        bars = self._storage.read_bars(
            asset.asset_id,
            Timeframe.DAILY,
            series_adjustment(asset.asset_type),
        )
        if not bars:
            return None
        return bars[-1].close


def _asset_ids(book: Book) -> tuple[AssetId, ...]:
    seen: list[AssetId] = []
    for lot in book.lots:
        if lot.asset_id not in seen:
            seen.append(lot.asset_id)
    return tuple(seen)


def _rate_views(rates: dict[str, Decimal]) -> tuple[RateView, ...]:
    stored = dict(rates)
    stored.setdefault("EUR", Decimal(1))
    return tuple(RateView(code, amount) for code, amount in sorted(stored.items()))


def _message(exc: Exception) -> str:
    text = str(exc)
    if text == "insufficient cash":
        return "Das Guthaben reicht nicht."
    if text == "sell exceeds the open position":
        return "Der Verkauf ist größer als der Bestand."
    if text.startswith("missing euro rate for "):
        code = text.removeprefix("missing euro rate for ")
        return f"Für {code} fehlt ein Euro-Kurs."
    if text == "the euro rate is 1":
        return "Der Euro-Kurs bleibt 1."
    if text == "euro rate must be positive":
        return "Der Euro-Kurs muss positiv sein."
    if text == "unknown manual account":
        return "Unbekanntes Konto."
    return text
