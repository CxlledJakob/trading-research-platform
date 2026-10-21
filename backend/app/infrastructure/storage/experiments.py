"""Saved research experiments.

One finished optimization can be saved once. The record is a snapshot, so a
later change to the job does not rewrite the numbers. Name, notes, and tags
stay editable.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from app.domain.market_data.time import to_utc
from app.infrastructure.storage.errors import StorageError


@dataclass(frozen=True, slots=True)
class StoredExperiment:
    experiment_id: str
    job_id: str
    name: str
    notes: str
    tags: str
    created_at: datetime
    record: str


class SqliteExperimentRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def insert(self, experiment: StoredExperiment) -> None:
        try:
            self._connection.execute(
                """
                INSERT INTO experiments (
                    experiment_id, job_id, name, notes, tags, created_at, record
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    experiment.experiment_id,
                    experiment.job_id,
                    experiment.name,
                    experiment.notes,
                    experiment.tags,
                    _time(experiment.created_at),
                    experiment.record,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise StorageError("experiment already exists") from exc
        self._connection.commit()

    def get(self, experiment_id: str) -> StoredExperiment | None:
        row = self._connection.execute(
            "SELECT * FROM experiments WHERE experiment_id = ?",
            (experiment_id,),
        ).fetchone()
        return None if row is None else _experiment(row)

    def by_job(self, job_id: str) -> StoredExperiment | None:
        row = self._connection.execute(
            "SELECT * FROM experiments WHERE job_id = ?",
            (job_id,),
        ).fetchone()
        return None if row is None else _experiment(row)

    def list(self) -> tuple[StoredExperiment, ...]:
        rows = self._connection.execute(
            "SELECT * FROM experiments ORDER BY created_at DESC, experiment_id DESC"
        ).fetchall()
        return tuple(_experiment(row) for row in rows)

    def update_text(self, experiment_id: str, name: str, notes: str, tags: str) -> bool:
        """Replace the editable text. The snapshot stays."""
        updated = self._connection.execute(
            """
            UPDATE experiments SET name = ?, notes = ?, tags = ?
            WHERE experiment_id = ?
            """,
            (name, notes, tags, experiment_id),
        )
        self._connection.commit()
        return updated.rowcount == 1


def _time(value: datetime) -> str:
    return to_utc(value).isoformat()


def _experiment(row: sqlite3.Row) -> StoredExperiment:
    return StoredExperiment(
        experiment_id=row["experiment_id"],
        job_id=row["job_id"],
        name=row["name"],
        notes=row["notes"],
        tags=row["tags"],
        created_at=datetime.fromisoformat(row["created_at"]),
        record=row["record"],
    )
