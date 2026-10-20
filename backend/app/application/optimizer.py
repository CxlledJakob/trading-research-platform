"""Optimizer for saved builder versions.

The ranking follows the objective score under the hard constraints, and a
recommended candidate comes from the top five; see ``scoring``.

A job searches a narrowed grid on one asset, either every candidate or a
TPE search within a budget of candidates. A budget that covers the grid
runs the grid. A TPE job without a seed draws one and stores it. The data
basis is either the train part, the first 60 % of the daily bars of the
period with the rest kept back as holdout, or the whole period. The job
stores the effective period, so a candidate opened as a backtest reads
exactly the bars the search used. Jobs run one after another on a
background thread; the candidates of a job run in low-priority worker
processes. Each candidate is one compact row of values and metrics.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import secrets
import threading
import uuid
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import Future, ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.application.builder import BUILDER, builder_sizer, parameter_set, space
from app.application.errors import InvalidRequest, NotFound
from app.application.grid_worker import (
    Plan,
    evaluate,
    evaluate_in_worker,
    start_worker,
)
from app.application.library import Library
from app.application.research import BacktestInput, Research, build_costs
from app.application.search import Batch, GridSearch, TpeSearch, metric_values
from app.application.strategies import CostInput, SizingInput, StrategyInput
from app.domain.research.experiment import TOP_CANDIDATES, Algorithm
from app.domain.research.grid import (
    MAX_CANDIDATES,
    Range,
    check_size,
    narrow,
    train_count,
)
from app.domain.research.objective import (
    Bound,
    Constraint,
    ConstraintStatus,
    Direction,
    Metric,
    Objective,
    ObjectiveTerm,
    unique_constraints,
)
from app.domain.research.parameters import ParameterSet, ParameterSpace
from app.domain.research.scoring import Recommendation, Scored, recommend, score
from app.domain.research.scoring import ranked as rank_scored
from app.infrastructure.storage import open_storage
from app.infrastructure.storage.optimizations import (
    DONE,
    FAILED,
    QUEUED,
    StoredCandidate,
    StoredJob,
)
from app.infrastructure.storage.runs import StoredRun
from app.infrastructure.storage.store import Storage

TRAIN = "train"
FULL = "full"
GRID = Algorithm.GRID.value
TPE = Algorithm.TPE.value
DEFAULT_BUDGET = 100
_BATCH = 25
_TICK = timedelta(microseconds=1)
_DAY = timedelta(days=1)
_LOG = logging.getLogger("app.optimizer")

Clock = Callable[[], datetime]
Search = GridSearch | TpeSearch
Execute = Callable[[Batch], Iterator[StoredCandidate]]


def default_workers() -> int:
    """``TRP_OPTIMIZER_WORKERS``, else half the logical CPUs, at most 8."""
    configured = os.environ.get("TRP_OPTIMIZER_WORKERS", "").strip()
    if configured:
        try:
            return max(1, int(configured))
        except ValueError:
            pass
    return min(8, max(1, (os.cpu_count() or 2) // 2))


@dataclass(frozen=True, slots=True)
class TermInput:
    metric: str
    direction: str
    weight: str = "1"


@dataclass(frozen=True, slots=True)
class ConstraintInput:
    metric: str
    bound: str
    limit: str


@dataclass(frozen=True, slots=True)
class GridInput:
    strategy_id: str
    version: int
    asset_id: str
    data_mode: str
    start: datetime | None
    end: datetime | None
    ranges: tuple[Range, ...]
    objective: tuple[TermInput, ...]
    sizing: SizingInput
    costs: CostInput
    constraints: tuple[ConstraintInput, ...] = ()
    algorithm: str = GRID
    budget: int | None = None
    seed: int | None = None


@dataclass(frozen=True, slots=True)
class GridPreview:
    """``algorithm`` is the one that runs; a budget that covers the grid runs
    the grid."""

    candidates: int
    period_start: datetime
    period_end: datetime
    daily_bars: int
    holdout_start: datetime | None
    grid_size: int
    algorithm: str
    requested_algorithm: str


@dataclass(frozen=True, slots=True)
class CandidateView:
    candidate: int
    values: dict[str, Any]
    metrics: dict[str, str | None]
    error: str | None
    score: Decimal
    statuses: tuple[ConstraintStatus, ...]
    valid: bool


@dataclass(frozen=True, slots=True)
class JobView:
    job: StoredJob
    strategy_name: str
    objective: Objective
    constraints: tuple[Constraint, ...]
    ranges: tuple[Range, ...]
    failed_candidates: int
    valid_candidates: int
    top: tuple[CandidateView, ...]
    recommendation: Recommendation | None
    algorithm: str
    requested_algorithm: str
    grid_size: int | None
    seed: int | None
    random_seed: bool


@dataclass(frozen=True, slots=True)
class _Prepared:
    plan: Plan
    grid: ParameterSpace
    preview: GridPreview
    objective: Objective
    constraints: tuple[Constraint, ...]


class GridRunner:
    """One background thread that runs queued jobs in order."""

    def __init__(self, root: Path, workers: int, clock: Clock | None = None) -> None:
        self._root = Path(root)
        self._workers = max(1, workers)
        self._clock = clock or _now
        self._queue: queue.Queue[tuple[str, Plan, Search] | None] = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def submit(self, job_id: str, plan: Plan, search: Search) -> None:
        with self._lock:
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._loop, name="grid-optimizer", daemon=True
                )
                self._thread.start()
        self._queue.put((job_id, plan, search))

    def wait_idle(self, timeout: float) -> bool:
        """Block until every submitted job finished. For tests."""
        done = threading.Event()

        def drained() -> None:
            self._queue.join()
            done.set()

        threading.Thread(target=drained, daemon=True).start()
        return done.wait(timeout)

    def close(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            self._queue.put(None)
            thread.join(timeout=30)

    def _loop(self) -> None:
        storage = open_storage(self._root)
        try:
            while True:
                item = self._queue.get()
                try:
                    if item is None:
                        return
                    self._run(storage, *item)
                finally:
                    self._queue.task_done()
        finally:
            storage.close()

    def _run(self, storage: Storage, job_id: str, plan: Plan, search: Search) -> None:
        jobs = storage.optimizations
        try:
            if self._stop.is_set():
                raise _Stopped
            jobs.set_running(job_id)
            with self._executor(plan) as execute:
                for batch in search.batches():
                    finished: list[StoredCandidate] = []
                    pending: list[StoredCandidate] = []
                    for row in execute(batch):
                        finished.append(row)
                        pending.append(row)
                        if len(pending) >= _BATCH:
                            jobs.add_candidates(job_id, pending)
                            pending = []
                    jobs.add_candidates(job_id, pending)
                    search.tell(finished)
            jobs.finish(job_id, DONE, self._clock(), None)
        except _Stopped:
            jobs.finish(job_id, FAILED, self._clock(), "stopped with the server")
        except Exception as exc:
            _LOG.error("optimizer job failed job=%s", job_id, exc_info=exc)
            jobs.finish(job_id, FAILED, self._clock(), str(exc) or "failed")

    @contextmanager
    def _executor(self, plan: Plan) -> Iterator[Execute]:
        if self._workers == 1:

            def inline(batch: Batch) -> Iterator[StoredCandidate]:
                for index, values in batch:
                    if self._stop.is_set():
                        raise _Stopped
                    yield evaluate(plan, index, values)

            yield inline
            return
        with ProcessPoolExecutor(
            max_workers=self._workers,
            initializer=start_worker,
            initargs=(plan,),
        ) as pool:

            def pooled(batch: Batch) -> Iterator[StoredCandidate]:
                futures: list[Future[StoredCandidate]] = [
                    pool.submit(evaluate_in_worker, index, values)
                    for index, values in batch
                ]
                try:
                    for future in as_completed(futures):
                        if self._stop.is_set():
                            raise _Stopped
                        yield future.result()
                finally:
                    for future in futures:
                        future.cancel()

            yield pooled


class _Stopped(Exception):
    pass


class Optimizer:
    def __init__(
        self, storage: Storage, runner: GridRunner | None, clock: Clock | None = None
    ) -> None:
        self._storage = storage
        self._runner = runner
        self._clock = clock or _now
        self._research = Research(storage)
        self._library = Library(storage)

    def check(self, request: GridInput) -> GridPreview:
        return self._prepare(request).preview

    def start(self, request: GridInput) -> JobView:
        if self._runner is None:
            raise InvalidRequest("the optimizer is not running")
        prepared = self._prepare(request)
        preview = prepared.preview
        seed = secrets.randbelow(2**31) if request.seed is None else request.seed
        search: Search = (
            TpeSearch(
                prepared.grid,
                preview.candidates,
                seed,
                prepared.objective,
                prepared.constraints,
            )
            if preview.algorithm == TPE
            else GridSearch(prepared.grid)
        )
        job = StoredJob(
            job_id=str(uuid.uuid4()),
            strategy_id=request.strategy_id,
            strategy_version=request.version,
            asset_id=request.asset_id,
            data_mode=request.data_mode,
            period_start=preview.period_start,
            period_end=preview.period_end,
            config=_config(request, prepared, seed),
            status=QUEUED,
            total=preview.candidates,
            done=0,
            error=None,
            created_at=self._clock(),
            finished_at=None,
        )
        self._storage.optimizations.insert(job)
        self._runner.submit(job.job_id, prepared.plan, search)
        return self.job(job.job_id)

    def jobs(self) -> tuple[JobView, ...]:
        return tuple(
            self._view(job, ranked=False) for job in self._storage.optimizations.jobs()
        )

    def job(self, job_id: str) -> JobView:
        return self._view(self._job(job_id), ranked=True)

    def backtest(self, job_id: str, candidate: int) -> StoredRun:
        job = self._job(job_id)
        stored = self._storage.optimizations.candidate(job_id, candidate)
        if stored is None:
            raise NotFound("candidate does not exist")
        config = json.loads(job.config)
        return self._research.run_backtest(
            BacktestInput(
                asset_id=job.asset_id,
                strategy=BUILDER,
                parameters=StrategyInput(None, None, None, None, None),
                sizing=SizingInput(**config["sizing"]),
                costs=CostInput(**config["costs"]),
                start=job.period_start,
                end=job.period_end,
                library_strategy_id=job.strategy_id,
                library_version=job.strategy_version,
                parameter_values=json.loads(stored.parameters),
            )
        )

    def _job(self, job_id: str) -> StoredJob:
        job = self._storage.optimizations.get(job_id)
        if job is None:
            raise NotFound("optimizer job does not exist")
        return job

    def _view(self, job: StoredJob, *, ranked: bool) -> JobView:
        config = json.loads(job.config)
        stored = self._storage.strategies.get(job.strategy_id)
        name = job.strategy_id if stored is None else stored.name
        objective, constraints = _stored_goal(config)
        ranges = tuple(Range(**item) for item in config["ranges"])
        rows = self._storage.optimizations.candidates(job.job_id) if ranked else ()
        scored = score(
            objective,
            constraints,
            [(row.candidate, metric_values(row)) for row in rows],
        )
        best = rank_scored(scored)[:TOP_CANDIDATES]
        by_number = {row.candidate: row for row in rows}
        recommendation: Recommendation | None = None
        if any(item.valid for item in best):
            grid, values = self._tested(job, ranges, rows)
            recommendation = recommend(best, scored, values, grid)
        return JobView(
            job=job,
            strategy_name=name,
            objective=objective,
            constraints=constraints,
            ranges=ranges,
            failed_candidates=sum(1 for row in rows if row.error is not None),
            valid_candidates=sum(1 for item in scored if item.valid),
            top=tuple(
                _candidate_view(by_number[item.candidate], item) for item in best
            ),
            recommendation=recommendation,
            algorithm=config.get("algorithm", GRID),
            requested_algorithm=config.get("requested_algorithm", GRID),
            grid_size=config.get("grid_size"),
            seed=config.get("seed"),
            random_seed=config.get("random_seed", False),
        )

    def _tested(
        self, job: StoredJob, ranges: tuple[Range, ...], rows: Sequence[StoredCandidate]
    ) -> tuple[ParameterSpace, dict[int, ParameterSet]]:
        """The searched grid and the typed values of each tested candidate."""
        version = self._library.program(job.strategy_id, job.strategy_version)
        base = space(version.parameters)
        values = {
            row.candidate: parameter_set(base, json.loads(row.parameters))
            for row in rows
        }
        return narrow(base, ranges), values

    def _prepare(self, request: GridInput) -> _Prepared:
        if request.data_mode not in (TRAIN, FULL):
            raise InvalidRequest("data mode must be train or full")
        objective, constraints = _goal(request.objective, request.constraints)
        if request.seed is not None and request.seed < 0:
            raise InvalidRequest("seed must not be negative")
        version = self._library.program(request.strategy_id, request.version)
        base = space(version.parameters)
        try:
            grid = narrow(base, request.ranges)
            grid_size, algorithm, candidates = _plan_search(
                grid, request.algorithm, request.budget
            )
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        asset = self._research.asset(request.asset_id)
        sizing = request.sizing
        sizer = builder_sizer(
            sizing.method,
            sizing.compounding,
            sizing.units,
            sizing.amount,
            sizing.percent,
            sizing.stop,
            asset.currency,
        )
        costs = build_costs(request.costs, asset.currency)
        daily, _ = self._research.backtest_bars(asset, request.start, request.end)
        start = request.start or daily[0].timestamp
        holdout: datetime | None = None
        if request.data_mode == TRAIN:
            try:
                count = train_count(len(daily))
            except ValueError as exc:
                raise InvalidRequest(str(exc)) from exc
            holdout = daily[count].timestamp
            end = holdout - _TICK
        else:
            end = request.end or daily[-1].timestamp + _DAY - _TICK
        daily, intraday = self._research.backtest_bars(asset, start, end)
        plan = Plan(
            asset=asset,
            daily=daily,
            intraday=intraday,
            program=_program_text(version.program),
            space=base,
            sizer=sizer,
            costs=costs,
        )
        preview = GridPreview(
            candidates,
            start,
            end,
            len(daily),
            holdout,
            grid_size,
            algorithm,
            request.algorithm,
        )
        return _Prepared(plan, grid, preview, objective, constraints)


def _goal(
    terms: Sequence[TermInput], bounds: Sequence[ConstraintInput]
) -> tuple[Objective, tuple[Constraint, ...]]:
    """Objective and constraints of a request."""
    try:
        objective = Objective(
            tuple(
                ObjectiveTerm(
                    _parse(Metric, term.metric, "metric"),
                    _parse(Direction, term.direction, "direction"),
                    _number(term.weight, "weight"),
                )
                for term in terms
            )
        )
        constraints = tuple(
            Constraint(
                _parse(Metric, item.metric, "metric"),
                _parse(Bound, item.bound, "bound"),
                _number(item.limit, "limit"),
            )
            for item in bounds
        )
        unique_constraints(constraints)
    except (TypeError, ValueError) as exc:
        raise InvalidRequest(str(exc)) from exc
    return objective, constraints


def _stored_goal(config: dict[str, Any]) -> tuple[Objective, tuple[Constraint, ...]]:
    """A job before WP11 stored one metric and direction."""
    terms = config.get("objective") or [
        {"metric": config["metric"], "direction": config["direction"], "weight": "1"}
    ]
    objective = Objective(
        tuple(
            ObjectiveTerm(
                Metric(item["metric"]),
                Direction(item["direction"]),
                Decimal(item["weight"]),
            )
            for item in terms
        )
    )
    constraints = tuple(
        Constraint(Metric(item["metric"]), Bound(item["bound"]), Decimal(item["limit"]))
        for item in config.get("constraints", [])
    )
    return objective, constraints


def _number(text: str, label: str) -> Decimal:
    try:
        number = Decimal(text.strip())
    except (ArithmeticError, AttributeError) as exc:
        raise InvalidRequest(f"{label} must be a number") from exc
    if not number.is_finite():
        raise InvalidRequest(f"{label} must be a number")
    return number


def _plan_search(
    grid: ParameterSpace, algorithm: str, budget: int | None
) -> tuple[int, str, int]:
    """Grid size, the algorithm that runs, and its number of candidates."""
    if algorithm == GRID:
        if budget is not None:
            raise ValueError("a grid search takes no budget")
        size = check_size(grid)
        return size, GRID, size
    if algorithm != TPE:
        raise ValueError(f"unknown algorithm: {algorithm}")
    size = grid.size()
    if size < 2:
        raise ValueError("a search needs at least two candidates")
    chosen = DEFAULT_BUDGET if budget is None else budget
    if chosen < 2 or chosen > MAX_CANDIDATES:
        raise ValueError(f"the budget must lie between 2 and {MAX_CANDIDATES}")
    if chosen >= size:
        return size, GRID, size
    return size, TPE, chosen


def _program_text(program: dict[str, Any]) -> str:
    return json.dumps(program, sort_keys=True, separators=(",", ":"))


def _config(request: GridInput, prepared: _Prepared, seed: int) -> str:
    preview = prepared.preview
    searched = preview.algorithm == TPE
    return json.dumps(
        {
            "algorithm": preview.algorithm,
            "constraints": [
                {
                    "bound": item.bound.value,
                    "limit": format(item.limit, "f"),
                    "metric": item.metric.value,
                }
                for item in prepared.constraints
            ],
            "costs": asdict(request.costs),
            "grid_size": preview.grid_size,
            "holdout_start": None
            if preview.holdout_start is None
            else preview.holdout_start.isoformat(),
            "objective": [
                {
                    "direction": term.direction.value,
                    "metric": term.metric.value,
                    "weight": format(term.weight, "f"),
                }
                for term in prepared.objective.terms
            ],
            "random_seed": searched and request.seed is None,
            "ranges": [asdict(item) for item in request.ranges],
            "requested_algorithm": request.algorithm,
            "seed": seed if searched else None,
            "sizing": asdict(request.sizing),
        },
        sort_keys=True,
    )


def _candidate_view(row: StoredCandidate, scored: Scored) -> CandidateView:
    return CandidateView(
        candidate=row.candidate,
        values=json.loads(row.parameters),
        metrics={} if row.metrics is None else json.loads(row.metrics),
        error=row.error,
        score=scored.score,
        statuses=scored.statuses,
        valid=scored.valid,
    )


def _parse(kind: Any, value: str, label: str) -> Any:
    try:
        return kind(value)
    except ValueError as exc:
        raise InvalidRequest(f"unknown {label}: {value}") from exc


def _now() -> datetime:
    return datetime.now(timezone.utc)
