"""SQLite storage for the two manual euro books and their rates."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from decimal import Decimal

from app.domain.decimals import to_decimal
from app.domain.ids import AssetId
from app.domain.market_data.time import to_utc
from app.domain.money import Currency, Money
from app.domain.orders.model import Side
from app.domain.portfolio.manual import Book, BookTrade, ManualLot, open_book
from app.domain.quantity import Quantity
from app.infrastructure.storage.errors import StorageError


class SqliteManualRepository:
    """Load and replace one manual book. Rates are shared by both books."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def rates(self) -> dict[str, Decimal]:
        rows = self._connection.execute(
            "SELECT currency, eur_per_unit FROM fx_rates ORDER BY currency"
        ).fetchall()
        return {row["currency"]: to_decimal(row["eur_per_unit"]) for row in rows}

    def set_rate(self, currency: str, eur_per_unit: Decimal) -> None:
        code = Currency.parse(currency).code
        if code == "EUR":
            raise StorageError("the euro rate is 1")
        if eur_per_unit <= 0:
            raise StorageError("euro rate must be positive")
        self._connection.execute(
            """
            INSERT INTO fx_rates (currency, eur_per_unit)
            VALUES (?, ?)
            ON CONFLICT(currency) DO UPDATE SET eur_per_unit = excluded.eur_per_unit
            """,
            (code, format(eur_per_unit, "f")),
        )
        self._connection.commit()

    def load(self, name: str) -> Book:
        row = self._connection.execute(
            "SELECT cash FROM manual_accounts WHERE name = ?", (name,)
        ).fetchone()
        if row is None:
            raise StorageError("unknown manual account")
        lots = tuple(
            ManualLot(
                AssetId.parse(item["asset_id"]),
                Quantity.of(item["quantity"]),
                Money.of(item["price"], item["price_currency"]),
                to_utc_text(item["opened_at"]),
            )
            for item in self._connection.execute(
                """
                SELECT asset_id, quantity, price, price_currency, opened_at
                FROM manual_lots
                WHERE account = ?
                ORDER BY position
                """,
                (name,),
            )
        )
        trades = tuple(
            BookTrade(
                item["trade_id"],
                AssetId.parse(item["asset_id"]),
                Side(item["side"]),
                Quantity.of(item["quantity"]),
                Money.of(item["price"], item["price_currency"]),
                Money.of(item["fee"], "EUR"),
                to_decimal(item["rate"]),
                Money.of(item["cash_after"], "EUR"),
                Money.of(item["realized"], "EUR"),
                to_utc_text(item["traded_at"]),
            )
            for item in self._connection.execute(
                """
                SELECT trade_id, asset_id, side, quantity, price, price_currency,
                       fee, rate, cash_after, realized, traded_at
                FROM manual_trades
                WHERE account = ?
                ORDER BY traded_at, trade_id
                """,
                (name,),
            )
        )
        book = open_book(name)
        return Book(book.name, Money.of(row["cash"], "EUR"), lots, trades)

    def save(self, book: Book) -> None:
        self._connection.execute("BEGIN")
        try:
            self._connection.execute(
                "UPDATE manual_accounts SET cash = ? WHERE name = ?",
                (format(book.cash.amount, "f"), book.name),
            )
            self._connection.execute(
                "DELETE FROM manual_lots WHERE account = ?", (book.name,)
            )
            self._connection.executemany(
                """
                INSERT INTO manual_lots (
                    account, position, asset_id, quantity, price,
                    price_currency, opened_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        book.name,
                        index,
                        lot.asset_id.value,
                        format(lot.quantity.amount, "f"),
                        format(lot.price.amount, "f"),
                        lot.price.currency.code,
                        lot.opened_at.isoformat(),
                    )
                    for index, lot in enumerate(book.lots)
                ],
            )
            if book.trades:
                trade = book.trades[-1]
                self._connection.execute(
                    """
                    INSERT INTO manual_trades (
                        trade_id, account, asset_id, side, quantity, price,
                        price_currency, fee, rate, cash_after, realized, traded_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        trade.trade_id,
                        book.name,
                        trade.asset_id.value,
                        trade.side.value,
                        format(trade.quantity.amount, "f"),
                        format(trade.price.amount, "f"),
                        trade.price.currency.code,
                        format(trade.fee.amount, "f"),
                        format(trade.rate, "f"),
                        format(trade.cash_after.amount, "f"),
                        format(trade.realized.amount, "f"),
                        trade.traded_at.isoformat(),
                    ),
                )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise


def to_utc_text(value: str) -> datetime:
    return to_utc(datetime.fromisoformat(value))
