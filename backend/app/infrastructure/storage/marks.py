"""SQLite storage for user labels, collections, and their asset membership."""

from __future__ import annotations

import sqlite3

from app.domain.watchlist.marks import (
    Collection,
    LabelColor,
    UserLabel,
    same_name,
)
from app.infrastructure.storage.errors import StorageError


class SqliteMarksRepository:
    """Store labels and collections in catalog order."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def labels(self) -> tuple[UserLabel, ...]:
        rows = self._connection.execute(
            """
            SELECT label_id, name, color
            FROM watch_labels
            ORDER BY position, label_id
            """
        ).fetchall()
        return tuple(
            UserLabel(row["label_id"], row["name"], LabelColor(row["color"]))
            for row in rows
        )

    def collections(self) -> tuple[Collection, ...]:
        rows = self._connection.execute(
            """
            SELECT collection_id, name
            FROM watch_collections
            ORDER BY position, collection_id
            """
        ).fetchall()
        return tuple(Collection(row["collection_id"], row["name"]) for row in rows)

    def label_name_taken(self, name: str, ignore_id: str | None = None) -> bool:
        return self._name_taken("watch_labels", "label_id", name, ignore_id)

    def collection_name_taken(self, name: str, ignore_id: str | None = None) -> bool:
        return self._name_taken("watch_collections", "collection_id", name, ignore_id)

    def insert_label(self, label: UserLabel) -> None:
        self._insert(
            """
            INSERT INTO watch_labels (label_id, name, color, position)
            VALUES (?, ?, ?, ?)
            """,
            (label.label_id, label.name, label.color.value),
            "watch_labels",
        )

    def insert_collection(self, collection: Collection) -> None:
        self._insert(
            """
            INSERT INTO watch_collections (collection_id, name, position)
            VALUES (?, ?, ?)
            """,
            (collection.collection_id, collection.name),
            "watch_collections",
        )

    def rename_label(self, label_id: str, name: str, color: LabelColor) -> bool:
        return self._update(
            """
            UPDATE watch_labels
            SET name = ?, color = ?
            WHERE label_id = ?
            """,
            (name, color.value, label_id),
        )

    def rename_collection(self, collection_id: str, name: str) -> bool:
        return self._update(
            "UPDATE watch_collections SET name = ? WHERE collection_id = ?",
            (name, collection_id),
        )

    def delete_label(self, label_id: str) -> bool:
        return self._delete("watch_labels", "label_id", label_id)

    def delete_collection(self, collection_id: str) -> bool:
        return self._delete("watch_collections", "collection_id", collection_id)

    def set_labels(self, asset_id: str, label_ids: tuple[str, ...]) -> None:
        self._replace(
            "watch_label_assets",
            "label_id",
            asset_id,
            label_ids,
        )

    def set_collections(self, asset_id: str, collection_ids: tuple[str, ...]) -> None:
        self._replace(
            "watch_collection_assets",
            "collection_id",
            asset_id,
            collection_ids,
        )

    def membership(self) -> dict[str, tuple[tuple[str, ...], tuple[str, ...]]]:
        """Label ids and collection ids per asset, in catalog order."""
        labels: dict[str, list[str]] = {}
        collections: dict[str, list[str]] = {}
        for row in self._connection.execute(
            """
            SELECT member.asset_id, member.label_id
            FROM watch_label_assets AS member
            JOIN watch_labels AS label ON label.label_id = member.label_id
            ORDER BY label.position, label.label_id
            """
        ):
            labels.setdefault(row["asset_id"], []).append(row["label_id"])
        for row in self._connection.execute(
            """
            SELECT member.asset_id, member.collection_id
            FROM watch_collection_assets AS member
            JOIN watch_collections AS collection
                ON collection.collection_id = member.collection_id
            ORDER BY collection.position, collection.collection_id
            """
        ):
            collections.setdefault(row["asset_id"], []).append(row["collection_id"])
        asset_ids = set(labels) | set(collections)
        return {
            asset_id: (
                tuple(labels.get(asset_id, ())),
                tuple(collections.get(asset_id, ())),
            )
            for asset_id in asset_ids
        }

    def _name_taken(
        self, table: str, id_column: str, name: str, ignore_id: str | None
    ) -> bool:
        rows = self._connection.execute(
            f"SELECT {id_column} AS mark_id, name FROM {table}"
        ).fetchall()
        return any(
            same_name(row["name"], name) and row["mark_id"] != ignore_id for row in rows
        )

    def _insert(self, sql: str, values: tuple[str, ...], table: str) -> None:
        position = self._connection.execute(
            f"SELECT COALESCE(MAX(position), -1) + 1 AS next_position FROM {table}"
        ).fetchone()["next_position"]
        try:
            self._connection.execute(sql, (*values, position))
        except sqlite3.IntegrityError as exc:
            raise StorageError("mark was not stored") from exc
        self._connection.commit()

    def _update(self, sql: str, values: tuple[str, ...]) -> bool:
        try:
            updated = self._connection.execute(sql, values)
            self._connection.commit()
        except sqlite3.IntegrityError as exc:
            self._connection.rollback()
            raise StorageError("mark was not stored") from exc
        return updated.rowcount == 1

    def _delete(self, table: str, id_column: str, mark_id: str) -> bool:
        self._connection.execute("BEGIN")
        try:
            updated = self._connection.execute(
                f"DELETE FROM {table} WHERE {id_column} = ?",
                (mark_id,),
            )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise
        return updated.rowcount == 1

    def _replace(
        self,
        table: str,
        id_column: str,
        asset_id: str,
        mark_ids: tuple[str, ...],
    ) -> None:
        self._connection.execute("BEGIN")
        try:
            self._connection.execute(
                f"DELETE FROM {table} WHERE asset_id = ?",
                (asset_id,),
            )
            self._connection.executemany(
                f"INSERT INTO {table} ({id_column}, asset_id) VALUES (?, ?)",
                [(mark_id, asset_id) for mark_id in mark_ids],
            )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise
