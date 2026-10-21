"""SQLite storage for optimizer jobs and one compact row per candidate.

A candidate row holds its parameter values and its metrics as JSON text.
Journals, equity curves, and CSV files are produced only when a candidate
is opened as a normal backtest.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.domain.market_data.time import to_utc
from app.infrastructure.storage.errors import StorageError

QUEUED = "queued"
RUNNING = "running"
DONE = "done"
FAILED = "failed"


@dataclass(frozen=True, slots=True)
class StoredJob:
    job_id: str
    strategy_id: str
    strategy_version: int
    asset_id: str
    data_mode: str
    period_start: datetime
    period_end: datetime
    config: str
    status: str
    total: int
    done: int
    error: str | None
    created_at: datetime
    finished_at: datetime | None
    oos_candidate: int | None = None
    oos_metrics: str | None = None
    oos_error: str | None = None
    walk_status: str | None = None
    walk_progress: int = 0
    walk_result: str | None = None
    walk_error: str | None = None
    monte_candidate: int | None = None
    monte_result: str | None = None
    monte_error: str | None = None
    edge_candidate: int | None = None
    edge_result: str | None = None
    edge_error: str | None = None


@dataclass(frozen=True, slots=True)
class StoredCandidate:
    candidate: int
    parameters: str
    metrics: str | None
    error: str | None
    validation_metrics: str | None = None
    validation_error: str | None = None


_JOB_COLUMNS = """
    job_id, strategy_id, strategy_version, asset_id, data_mode, period_start,
    period_end, config, status, total, done, error, created_at, finished_at,
    oos_candidate, oos_metrics, oos_error,
    walk_status, walk_progress, walk_result, walk_error,
    monte_candidate, monte_result, monte_error,
    edge_candidate, edge_result, edge_error
"""


class SqliteOptimizationRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def insert(self, job: StoredJob) -> None:
        self._connection.execute(
            f"INSERT INTO optimizer_jobs ({_JOB_COLUMNS}) "
            "VALUES ("
            "?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
            "?, ?, ?, ?, ?, ?, ?"
            ")",
            (
                job.job_id,
                job.strategy_id,
                job.strategy_version,
                job.asset_id,
                job.data_mode,
                _time(job.period_start),
                _time(job.period_end),
                job.config,
                job.status,
                job.total,
                job.done,
                job.error,
                _time(job.created_at),
                None if job.finished_at is None else _time(job.finished_at),
                job.oos_candidate,
                job.oos_metrics,
                job.oos_error,
                job.walk_status,
                job.walk_progress,
                job.walk_result,
                job.walk_error,
                job.monte_candidate,
                job.monte_result,
                job.monte_error,
                job.edge_candidate,
                job.edge_result,
                job.edge_error,
            ),
        )
        self._connection.commit()

    def get(self, job_id: str) -> StoredJob | None:
        row = self._connection.execute(
            f"SELECT {_JOB_COLUMNS} FROM optimizer_jobs WHERE job_id = ?",
            (job_id,),
        ).fetchone()
        return None if row is None else _job(row)

    def jobs(self) -> tuple[StoredJob, ...]:
        rows = self._connection.execute(
            f"SELECT {_JOB_COLUMNS} FROM optimizer_jobs "
            "ORDER BY created_at DESC, job_id DESC"
        ).fetchall()
        return tuple(_job(row) for row in rows)

    def set_running(self, job_id: str) -> None:
        self._update(
            "UPDATE optimizer_jobs SET status = ? WHERE job_id = ? AND status = ?",
            (RUNNING, job_id, QUEUED),
        )

    def add_candidates(self, job_id: str, rows: Sequence[StoredCandidate]) -> None:
        """Store finished candidates and advance the progress in one step."""
        if not rows:
            return
        try:
            self._connection.executemany(
                """
                INSERT INTO optimizer_candidates (
                    job_id, candidate, parameters, metrics, error
                ) VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (job_id, row.candidate, row.parameters, row.metrics, row.error)
                    for row in rows
                ],
            )
            self._connection.execute(
                "UPDATE optimizer_jobs SET done = done + ? WHERE job_id = ?",
                (len(rows), job_id),
            )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

    def finish(
        self, job_id: str, status: str, finished_at: datetime, error: str | None
    ) -> None:
        if status not in (DONE, FAILED):
            raise StorageError("a job finishes as done or failed")
        self._update(
            """
            UPDATE optimizer_jobs SET status = ?, error = ?, finished_at = ?
            WHERE job_id = ?
            """,
            (status, error, _time(finished_at), job_id),
        )

    def set_validation(
        self, job_id: str, candidate: int, metrics: str | None, error: str | None
    ) -> None:
        updated = self._connection.execute(
            """
            UPDATE optimizer_candidates
            SET validation_metrics = ?, validation_error = ?
            WHERE job_id = ? AND candidate = ?
            """,
            (metrics, error, job_id, candidate),
        )
        self._connection.commit()
        if updated.rowcount != 1:
            raise StorageError("unknown optimizer candidate")

    def set_oos(
        self, job_id: str, candidate: int, metrics: str | None, error: str | None
    ) -> bool:
        """Store the holdout once. Returns false when one is already stored."""
        updated = self._connection.execute(
            """
            UPDATE optimizer_jobs
            SET oos_candidate = ?, oos_metrics = ?, oos_error = ?
            WHERE job_id = ? AND oos_candidate IS NULL
            """,
            (candidate, metrics, error, job_id),
        )
        self._connection.commit()
        return updated.rowcount == 1

    def set_monte(
        self, job_id: str, candidate: int, result: str | None, error: str | None
    ) -> bool:
        """Store the bootstrap once. Returns false when one is already stored."""
        updated = self._connection.execute(
            """
            UPDATE optimizer_jobs
            SET monte_candidate = ?, monte_result = ?, monte_error = ?
            WHERE job_id = ? AND monte_candidate IS NULL
            """,
            (candidate, result, error, job_id),
        )
        self._connection.commit()
        return updated.rowcount == 1

    def set_edge(
        self, job_id: str, candidate: int, result: str | None, error: str | None
    ) -> bool:
        """Store the null test once. Returns false when one is already stored."""
        updated = self._connection.execute(
            """
            UPDATE optimizer_jobs
            SET edge_candidate = ?, edge_result = ?, edge_error = ?
            WHERE job_id = ? AND edge_candidate IS NULL
            """,
            (candidate, result, error, job_id),
        )
        self._connection.commit()
        return updated.rowcount == 1

    def set_walk_queued(self, job_id: str) -> bool:
        """Claim the walk-forward once. A stored or running one stays."""
        updated = self._connection.execute(
            """
            UPDATE optimizer_jobs
            SET walk_status = ?, walk_progress = 0,
                walk_result = NULL, walk_error = NULL
            WHERE job_id = ? AND (walk_status IS NULL OR walk_status = ?)
            """,
            (QUEUED, job_id, FAILED),
        )
        self._connection.commit()
        return updated.rowcount == 1

    def set_walk_running(self, job_id: str) -> None:
        self._update(
            """
            UPDATE optimizer_jobs SET walk_status = ?
            WHERE job_id = ? AND walk_status = ?
            """,
            (RUNNING, job_id, QUEUED),
        )

    def set_walk_progress(self, job_id: str, progress: int) -> None:
        self._update(
            """
            UPDATE optimizer_jobs SET walk_progress = ?
            WHERE job_id = ? AND walk_status = ?
            """,
            (progress, job_id, RUNNING),
        )

    def set_walk_done(self, job_id: str, result: str, progress: int) -> None:
        self._update(
            """
            UPDATE optimizer_jobs
            SET walk_status = ?, walk_result = ?, walk_progress = ?, walk_error = NULL
            WHERE job_id = ? AND walk_status = ?
            """,
            (DONE, result, progress, job_id, RUNNING),
        )

    def set_walk_failed(self, job_id: str, error: str) -> None:
        self._update(
            """
            UPDATE optimizer_jobs SET walk_status = ?, walk_error = ?
            WHERE job_id = ? AND walk_status IN (?, ?)
            """,
            (FAILED, error, job_id, QUEUED, RUNNING),
        )

    def interrupt_unfinished(self, finished_at: datetime) -> int:
        """Fail jobs and walk-forwards a stopped process left unfinished."""
        try:
            jobs = self._connection.execute(
                """
                UPDATE optimizer_jobs SET status = ?, error = ?, finished_at = ?
                WHERE status IN (?, ?)
                """,
                (
                    FAILED,
                    "interrupted by a restart",
                    _time(finished_at),
                    QUEUED,
                    RUNNING,
                ),
            )
            walks = self._connection.execute(
                """
                UPDATE optimizer_jobs SET walk_status = ?, walk_error = ?
                WHERE walk_status IN (?, ?)
                """,
                (FAILED, "interrupted by a restart", QUEUED, RUNNING),
            )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise
        return jobs.rowcount + walks.rowcount

    def candidates(self, job_id: str) -> tuple[StoredCandidate, ...]:
        rows = self._connection.execute(
            """
            SELECT candidate, parameters, metrics, error,
                validation_metrics, validation_error
            FROM optimizer_candidates
            WHERE job_id = ?
            ORDER BY candidate
            """,
            (job_id,),
        ).fetchall()
        return tuple(_candidate(row) for row in rows)

    def candidate(self, job_id: str, candidate: int) -> StoredCandidate | None:
        row = self._connection.execute(
            """
            SELECT candidate, parameters, metrics, error,
                validation_metrics, validation_error
            FROM optimizer_candidates
            WHERE job_id = ? AND candidate = ?
            """,
            (job_id, candidate),
        ).fetchone()
        return None if row is None else _candidate(row)

    def _update(self, sql: str, values: tuple[object, ...]) -> None:
        updated = self._connection.execute(sql, values)
        self._connection.commit()
        if updated.rowcount != 1:
            raise StorageError("unknown or finished optimizer job")


def _time(value: datetime) -> str:
    return to_utc(value).isoformat()


def _job(row: sqlite3.Row) -> StoredJob:
    finished = row["finished_at"]
    return StoredJob(
        job_id=row["job_id"],
        strategy_id=row["strategy_id"],
        strategy_version=row["strategy_version"],
        asset_id=row["asset_id"],
        data_mode=row["data_mode"],
        period_start=datetime.fromisoformat(row["period_start"]),
        period_end=datetime.fromisoformat(row["period_end"]),
        config=row["config"],
        status=row["status"],
        total=row["total"],
        done=row["done"],
        error=row["error"],
        created_at=datetime.fromisoformat(row["created_at"]),
        finished_at=None if finished is None else datetime.fromisoformat(finished),
        oos_candidate=row["oos_candidate"],
        oos_metrics=row["oos_metrics"],
        oos_error=row["oos_error"],
        walk_status=row["walk_status"],
        walk_progress=row["walk_progress"],
        walk_result=row["walk_result"],
        walk_error=row["walk_error"],
        monte_candidate=row["monte_candidate"],
        monte_result=row["monte_result"],
        monte_error=row["monte_error"],
        edge_candidate=row["edge_candidate"],
        edge_result=row["edge_result"],
        edge_error=row["edge_error"],
    )


def _candidate(row: sqlite3.Row) -> StoredCandidate:
    return StoredCandidate(
        candidate=row["candidate"],
        parameters=row["parameters"],
        metrics=row["metrics"],
        error=row["error"],
        validation_metrics=row["validation_metrics"],
        validation_error=row["validation_error"],
    )
