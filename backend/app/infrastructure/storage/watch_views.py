"""SQLite storage for saved watchlist views."""

from __future__ import annotations

import sqlite3

from app.domain.watchlist.marks import same_name
from app.domain.watchlist.query import Clause, FilterField, FilterOp, Join
from app.infrastructure.storage.errors import StorageError


class StoredView:
    """One saved view and its clauses, in row order."""

    def __init__(
        self,
        view_id: str,
        name: str,
        grouping: str,
        range_key: str,
        clauses: tuple[Clause, ...],
    ) -> None:
        self.view_id = view_id
        self.name = name
        self.grouping = grouping
        self.range_key = range_key
        self.clauses = clauses


class SqliteViewRepository:
    """Store views in the order they were created."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def views(self) -> tuple[StoredView, ...]:
        rows = self._connection.execute(
            """
            SELECT view_id, name, grouping, range_key
            FROM watch_views
            ORDER BY position, view_id
            """
        ).fetchall()
        clauses = self._clauses()
        return tuple(
            StoredView(
                row["view_id"],
                row["name"],
                row["grouping"],
                row["range_key"],
                clauses.get(row["view_id"], ()),
            )
            for row in rows
        )

    def get(self, view_id: str) -> StoredView | None:
        return next((view for view in self.views() if view.view_id == view_id), None)

    def name_taken(self, name: str, ignore_id: str | None = None) -> bool:
        rows = self._connection.execute(
            "SELECT view_id, name FROM watch_views"
        ).fetchall()
        return any(
            same_name(row["name"], name) and row["view_id"] != ignore_id for row in rows
        )

    def insert(self, view: StoredView) -> None:
        position = self._connection.execute(
            "SELECT COALESCE(MAX(position), -1) + 1 AS next_position FROM watch_views"
        ).fetchone()["next_position"]
        self._connection.execute("BEGIN")
        try:
            self._connection.execute(
                """
                INSERT INTO watch_views (
                    view_id, name, grouping, range_key, position
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (view.view_id, view.name, view.grouping, view.range_key, position),
            )
            self._write_clauses(view)
            self._connection.commit()
        except sqlite3.IntegrityError as exc:
            self._connection.rollback()
            raise StorageError("view was not stored") from exc
        except Exception:
            self._connection.rollback()
            raise

    def replace(self, view: StoredView) -> bool:
        self._connection.execute("BEGIN")
        try:
            updated = self._connection.execute(
                """
                UPDATE watch_views
                SET name = ?, grouping = ?, range_key = ?
                WHERE view_id = ?
                """,
                (view.name, view.grouping, view.range_key, view.view_id),
            )
            if updated.rowcount == 1:
                self._connection.execute(
                    "DELETE FROM watch_view_clauses WHERE view_id = ?",
                    (view.view_id,),
                )
                self._write_clauses(view)
            self._connection.commit()
        except sqlite3.IntegrityError as exc:
            self._connection.rollback()
            raise StorageError("view was not stored") from exc
        except Exception:
            self._connection.rollback()
            raise
        return updated.rowcount == 1

    def delete(self, view_id: str) -> bool:
        self._connection.execute("BEGIN")
        try:
            updated = self._connection.execute(
                "DELETE FROM watch_views WHERE view_id = ?",
                (view_id,),
            )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise
        return updated.rowcount == 1

    def _clauses(self) -> dict[str, tuple[Clause, ...]]:
        grouped: dict[str, list[Clause]] = {}
        rows = self._connection.execute(
            """
            SELECT view_id, field, operator, value, negated, link
            FROM watch_view_clauses
            ORDER BY view_id, position
            """
        )
        for row in rows:
            grouped.setdefault(row["view_id"], []).append(
                Clause(
                    FilterField(row["field"]),
                    FilterOp(row["operator"]),
                    row["value"],
                    bool(row["negated"]),
                    Join(row["link"]),
                )
            )
        return {view_id: tuple(items) for view_id, items in grouped.items()}

    def _write_clauses(self, view: StoredView) -> None:
        self._connection.executemany(
            """
            INSERT INTO watch_view_clauses (
                view_id, position, field, operator, value, negated, link
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    view.view_id,
                    index,
                    clause.field.value,
                    clause.operator.value,
                    clause.value,
                    1 if clause.negated else 0,
                    clause.link.value,
                )
                for index, clause in enumerate(view.clauses)
            ],
        )
