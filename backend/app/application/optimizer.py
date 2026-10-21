"""Optimizer for saved builder versions.

The ranking follows the objective score under the hard constraints, and a
recommended candidate comes from the top five; see ``scoring``.

A job searches a narrowed grid on one asset, either every candidate or a
TPE search within a budget of candidates. A budget that covers the grid
runs the grid. A TPE job without a seed draws one and stores it. The data
basis is either the fixed 60/20/20 split, where the search sees only train,
validation then selects the recommendation, and the test stays locked, or
the whole period. A finished job can run a separate walk-forward: three
rolling folds search again and each trades only its following window. The
locked test stays out of those folds. A finished job can also bootstrap the
closed trades of the recommended candidate on the search window, or compare
that same list with a null that keeps each amount and draws a fresh sign.
The job stores the effective windows, so a candidate opened as a backtest reads
exactly the bars the search used. Jobs run one after another on a background
thread; the candidates of a job run in low-priority worker processes. Each
candidate is one compact row of values and metrics.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import secrets
import threading
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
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
from app.application.search import (
    Batch,
    GridSearch,
    TpeSearch,
    metric_values,
    parsed_metrics,
)
from app.application.strategies import CostInput, SizingInput, StrategyInput
from app.domain.backtesting.engine import run_backtest
from app.domain.performance import build_report
from app.domain.research.edge import Edge, randomize
from app.domain.research.experiment import TOP_CANDIDATES, Algorithm
from app.domain.research.grid import (
    MAX_CANDIDATES,
    Range,
    check_size,
    narrow,
)
from app.domain.research.montecarlo import Bin, MonteCarlo, Quantiles, bootstrap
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
from app.domain.research.scoring import (
    Recommendation,
    Scored,
    recommend,
    recommend_validation,
    score,
)
from app.domain.research.scoring import ranked as rank_scored
from app.domain.research.split import split_counts
from app.domain.research.walkforward import FoldWindow, walk_forward_windows
from app.domain.strategy.ir import IrStrategy, loads
from app.infrastructure.storage import open_storage
from app.infrastructure.storage.optimizations import (
    DONE,
    FAILED,
    QUEUED,
    RUNNING,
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
    split: SplitPreview | None = None


@dataclass(frozen=True, slots=True)
class SplitPreview:
    train_bars: int
    validation_bars: int
    test_bars: int
    validation_start: datetime
    validation_end: datetime
    test_start: datetime
    test_end: datetime


@dataclass(frozen=True, slots=True)
class CandidateView:
    candidate: int
    values: dict[str, Any]
    metrics: dict[str, str | None]
    error: str | None
    score: Decimal
    statuses: tuple[ConstraintStatus, ...]
    valid: bool
    validation_metrics: dict[str, str | None] | None = None
    validation_error: str | None = None
    validation_score: Decimal | None = None
    validation_valid: bool | None = None


@dataclass(frozen=True, slots=True)
class PointView:
    """One tested candidate for the charts. ``valid`` is false when it breaks
    a constraint or the run failed."""

    candidate: int
    values: dict[str, Any]
    score: Decimal
    valid: bool
    error: str | None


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
    split: SplitPreview | None = None
    walk: WalkView | None = None
    monte: MonteCarloView | None = None
    edge: EdgeView | None = None


@dataclass(frozen=True, slots=True)
class WalkFoldView:
    fold: int
    train_start: datetime
    train_end: datetime
    test_start: datetime
    test_end: datetime
    values: dict[str, Any] | None
    train_score: Decimal | None
    oos_score: Decimal | None
    oos_valid: bool | None
    oos_metrics: dict[str, str | None] | None
    oos_error: str | None
    error: str | None


@dataclass(frozen=True, slots=True)
class WalkView:
    """A separate robustness run. ``status`` follows the job status words."""

    status: str
    progress: int
    train_bars: int | None
    oos_bars: int | None
    mean_oos_score: Decimal | None
    folds: tuple[WalkFoldView, ...]
    error: str | None


@dataclass(frozen=True, slots=True)
class MonteCarloView:
    """Bootstrap of the recommended candidate. ``result`` is absent when it failed."""

    candidate: int
    error: str | None
    result: MonteCarlo | None


@dataclass(frozen=True, slots=True)
class EdgeView:
    """Sign-randomization null of the recommended candidate."""

    candidate: int
    error: str | None
    result: Edge | None


@dataclass(frozen=True, slots=True)
class _Validation:
    plan: Plan
    objective: Objective
    constraints: tuple[Constraint, ...]


@dataclass(frozen=True, slots=True)
class _Prepared:
    plan: Plan
    grid: ParameterSpace
    preview: GridPreview
    objective: Objective
    constraints: tuple[Constraint, ...]
    validation: _Validation | None = None


@dataclass(frozen=True, slots=True)
class _FoldRun:
    train: Plan
    oos: Plan
    train_start: datetime
    train_end: datetime
    test_start: datetime
    test_end: datetime


@dataclass(frozen=True, slots=True)
class _WalkRequest:
    job_id: str
    folds: tuple[_FoldRun, ...]
    objective: Objective
    constraints: tuple[Constraint, ...]
    grid: ParameterSpace
    new_search: Callable[[], Search]
    train_bars: int
    oos_bars: int


class GridRunner:
    """One background thread that runs queued jobs in order."""

    def __init__(self, root: Path, workers: int, clock: Clock | None = None) -> None:
        self._root = Path(root)
        self._workers = max(1, workers)
        self._clock = clock or _now
        self._queue: queue.Queue[
            tuple[str, Plan, Search, _Validation | None] | _WalkRequest | None
        ] = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def submit(
        self, job_id: str, plan: Plan, search: Search, validation: _Validation | None
    ) -> None:
        self._ensure_thread()
        self._queue.put((job_id, plan, search, validation))

    def submit_walk(self, request: _WalkRequest) -> None:
        self._ensure_thread()
        self._queue.put(request)

    def _ensure_thread(self) -> None:
        with self._lock:
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._loop, name="grid-optimizer", daemon=True
                )
                self._thread.start()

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
                    if isinstance(item, _WalkRequest):
                        self._walk(storage, item)
                    else:
                        self._run(storage, *item)
                finally:
                    self._queue.task_done()
        finally:
            storage.close()

    def _run(
        self,
        storage: Storage,
        job_id: str,
        plan: Plan,
        search: Search,
        validation: _Validation | None,
    ) -> None:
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
            if validation is not None:
                self._validate(storage, job_id, validation)
            jobs.finish(job_id, DONE, self._clock(), None)
        except _Stopped:
            jobs.finish(job_id, FAILED, self._clock(), "stopped with the server")
        except Exception as exc:
            _LOG.error("optimizer job failed job=%s", job_id, exc_info=exc)
            jobs.finish(job_id, FAILED, self._clock(), str(exc) or "failed")

    def _validate(self, storage: Storage, job_id: str, validation: _Validation) -> None:
        """Score the train top five on the validation window."""
        jobs = storage.optimizations
        rows = jobs.candidates(job_id)
        order = rank_scored(
            score(
                validation.objective,
                validation.constraints,
                [(row.candidate, metric_values(row)) for row in rows],
            )
        )
        chosen = {item.candidate for item in order[:TOP_CANDIDATES]}
        batch: Batch = []
        for row in rows:
            if row.candidate not in chosen:
                continue
            if row.error is not None:
                jobs.set_validation(job_id, row.candidate, None, row.error)
                continue
            batch.append(
                (
                    row.candidate,
                    parameter_set(validation.plan.space, json.loads(row.parameters)),
                )
            )
        with self._executor(validation.plan) as execute:
            for result in execute(batch):
                jobs.set_validation(
                    job_id, result.candidate, result.metrics, result.error
                )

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

    def _walk(self, storage: Storage, request: _WalkRequest) -> None:
        """Search each fold, then trade only that fold's out-of-sample window."""
        jobs = storage.optimizations
        try:
            if self._stop.is_set():
                raise _Stopped
            jobs.set_walk_running(request.job_id)
            folds: list[dict[str, Any]] = []
            scores: list[Decimal] = []
            for index, fold in enumerate(request.folds, start=1):
                if self._stop.is_set():
                    raise _Stopped
                outcome = self._walk_fold(request, fold, index)
                folds.append(outcome)
                if outcome["oos_score"] is not None:
                    scores.append(Decimal(outcome["oos_score"]))
                jobs.set_walk_progress(request.job_id, index)
            mean = (
                None
                if not scores
                else _four_digits(sum(scores, Decimal(0)) / len(scores))
            )
            jobs.set_walk_done(
                request.job_id,
                json.dumps(
                    {
                        "folds": folds,
                        "mean_oos_score": mean,
                        "oos_bars": request.oos_bars,
                        "train_bars": request.train_bars,
                    },
                    sort_keys=True,
                ),
                len(folds),
            )
        except _Stopped:
            self._walk_failed(jobs, request.job_id, "stopped with the server")
        except Exception as exc:
            _LOG.error("walk-forward failed job=%s", request.job_id, exc_info=exc)
            self._walk_failed(jobs, request.job_id, str(exc) or "failed")

    def _walk_fold(
        self, request: _WalkRequest, fold: _FoldRun, index: int
    ) -> dict[str, Any]:
        values: dict[int, ParameterSet] = {}
        collected: list[StoredCandidate] = []
        search = request.new_search()
        with self._executor(fold.train) as execute:
            for batch in search.batches():
                for number, candidate_values in batch:
                    values[number] = candidate_values
                finished = list(execute(batch))
                collected.extend(finished)
                search.tell(finished)
        usable = [row for row in collected if row.error is None]
        scored = rank_scored(
            score(
                request.objective,
                request.constraints,
                [(row.candidate, metric_values(row)) for row in usable],
            )
        )
        chosen = recommend(scored[:TOP_CANDIDATES], scored, values, request.grid)
        base = _fold_body(fold, index)
        if chosen is None:
            return {**base, "error": "no valid candidate"}
        result = evaluate(fold.oos, chosen.candidate, values[chosen.candidate])
        train_score = next(
            item.score for item in scored if item.candidate == chosen.candidate
        )
        base["values"] = json.loads(
            next(
                row.parameters for row in collected if row.candidate == chosen.candidate
            )
        )
        base["train_score"] = _four_digits(train_score)
        if result.error is not None or result.metrics is None:
            base["oos_error"] = result.error or "no metrics"
            return base
        population = [(row.candidate, metric_values(row)) for row in usable]
        population.append((-1, parsed_metrics(result.metrics)))
        oos_scored = score(request.objective, request.constraints, population)[-1]
        base["oos_score"] = _four_digits(oos_scored.score)
        base["oos_valid"] = oos_scored.valid
        base["oos_metrics"] = json.loads(result.metrics)
        return base

    def _walk_failed(self, jobs: Any, job_id: str, error: str) -> None:
        try:
            jobs.set_walk_failed(job_id, error)
        except Exception:
            _LOG.error("could not store the walk-forward failure job=%s", job_id)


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
        self._runner.submit(job.job_id, prepared.plan, search, prepared.validation)
        return self.job(job.job_id)

    def jobs(self) -> tuple[JobView, ...]:
        return tuple(
            self._view(job, ranked=False) for job in self._storage.optimizations.jobs()
        )

    def job(self, job_id: str) -> JobView:
        return self._view(self._job(job_id), ranked=True)

    def points(self, job_id: str) -> tuple[PointView, ...]:
        """Every tested candidate, best valid score first."""
        job = self._job(job_id)
        config = json.loads(job.config)
        objective, constraints = _stored_goal(config)
        rows = self._storage.optimizations.candidates(job_id)
        by_number = {row.candidate: row for row in rows}
        scored = rank_scored(
            score(
                objective,
                constraints,
                [(row.candidate, metric_values(row)) for row in rows],
            )
        )
        return tuple(
            PointView(
                item.candidate,
                json.loads(by_number[item.candidate].parameters),
                item.score,
                item.valid and by_number[item.candidate].error is None,
                by_number[item.candidate].error,
            )
            for item in scored
        )

    def holdout(self, job_id: str) -> JobView:
        """Evaluate the locked test window of the recommended candidate once."""
        job = self._job(job_id)
        if job.status != DONE:
            raise InvalidRequest("the holdout opens when the run has finished")
        config = json.loads(job.config)
        if not config.get("split"):
            raise InvalidRequest("this run has no locked holdout")
        view = self.job(job_id)
        chosen = view.recommendation
        if chosen is None or chosen.basis != "validation":
            raise InvalidRequest("the holdout opens for the recommended candidate")
        if job.oos_candidate is not None:
            if job.oos_candidate != chosen.candidate:
                raise InvalidRequest("the holdout is already stored")
            return view
        stored = self._storage.optimizations.candidate(job_id, chosen.candidate)
        if stored is None:
            raise NotFound("candidate does not exist")
        plan = self._oos_plan(job, config)
        result = evaluate(
            plan,
            chosen.candidate,
            parameter_set(plan.space, json.loads(stored.parameters)),
        )
        saved = self._storage.optimizations.set_oos(
            job_id, chosen.candidate, result.metrics, result.error
        )
        if not saved:
            job = self._job(job_id)
            if job.oos_candidate != chosen.candidate:
                raise InvalidRequest("the holdout is already stored")
        return self.job(job_id)

    def walk_forward(self, job_id: str) -> JobView:
        """Search three rolling folds. The locked test stays untouched."""
        if self._runner is None:
            raise InvalidRequest("the optimizer is not running")
        job = self._job(job_id)
        if job.status != DONE:
            raise InvalidRequest("the walk-forward starts when the run has finished")
        if job.walk_status in (QUEUED, RUNNING, DONE):
            return self.job(job_id)
        request = self._walk_request(job)
        if not self._storage.optimizations.set_walk_queued(job_id):
            return self.job(job_id)
        self._runner.submit_walk(request)
        return self.job(job_id)

    def monte_carlo(self, job_id: str) -> JobView:
        """Bootstrap the recommended candidate on the search window."""
        job = self._job(job_id)
        if job.status != DONE:
            raise InvalidRequest("monte carlo starts when the run has finished")
        view = self.job(job_id)
        chosen = view.recommendation
        if job.monte_candidate is not None:
            if chosen is None or chosen.candidate != job.monte_candidate:
                raise InvalidRequest("monte carlo is already stored")
            return view
        if chosen is None:
            raise InvalidRequest("monte carlo starts for the recommended candidate")
        pnls, starting = self._closed_trades(job, chosen.candidate)
        if len(pnls) < 2:
            raise InvalidRequest("the recommended candidate closed fewer than 2 trades")
        config = json.loads(job.config)
        seed = config.get("seed")
        used = seed if isinstance(seed, int) and seed >= 0 else 0
        try:
            result = bootstrap(pnls, starting, used)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        saved = self._storage.optimizations.set_monte(
            job_id, chosen.candidate, _monte_json(result), None
        )
        if not saved:
            job = self._job(job_id)
            if job.monte_candidate != chosen.candidate:
                raise InvalidRequest("monte carlo is already stored")
        return self.job(job_id)

    def edge_test(self, job_id: str) -> JobView:
        """Randomize the signs of the recommended candidate on the search window."""
        job = self._job(job_id)
        if job.status != DONE:
            raise InvalidRequest("the edge test starts when the run has finished")
        view = self.job(job_id)
        chosen = view.recommendation
        if job.edge_candidate is not None:
            if chosen is None or chosen.candidate != job.edge_candidate:
                raise InvalidRequest("the edge test is already stored")
            return view
        if chosen is None:
            raise InvalidRequest("the edge test starts for the recommended candidate")
        pnls, starting = self._closed_trades(job, chosen.candidate)
        if len(pnls) < 2:
            raise InvalidRequest("the recommended candidate closed fewer than 2 trades")
        config = json.loads(job.config)
        seed = config.get("seed")
        used = seed if isinstance(seed, int) and seed >= 0 else 0
        try:
            result = randomize(pnls, starting, used)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        saved = self._storage.optimizations.set_edge(
            job_id, chosen.candidate, _edge_json(result), None
        )
        if not saved:
            job = self._job(job_id)
            if job.edge_candidate != chosen.candidate:
                raise InvalidRequest("the edge test is already stored")
        return self.job(job_id)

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
        window = _stored_split(config.get("split"))
        checked = _validation_scores(objective, constraints, best, by_number)
        recommendation = self._choose(job, ranges, rows, best, scored, window, checked)
        return JobView(
            job=job,
            strategy_name=name,
            objective=objective,
            constraints=constraints,
            ranges=ranges,
            failed_candidates=sum(1 for row in rows if row.error is not None),
            valid_candidates=sum(1 for item in scored if item.valid),
            top=tuple(
                _candidate_view(
                    by_number[item.candidate], item, checked.get(item.candidate)
                )
                for item in best
            ),
            recommendation=recommendation,
            algorithm=config.get("algorithm", GRID),
            requested_algorithm=config.get("requested_algorithm", GRID),
            grid_size=config.get("grid_size"),
            seed=config.get("seed"),
            random_seed=config.get("random_seed", False),
            split=window,
            walk=_walk_view(job),
            monte=_monte_view(job),
            edge=_edge_view(job),
        )

    def _choose(
        self,
        job: StoredJob,
        ranges: tuple[Range, ...],
        rows: Sequence[StoredCandidate],
        best: Sequence[Scored],
        scored: Sequence[Scored],
        window: SplitPreview | None,
        checked: Mapping[int, Scored],
    ) -> Recommendation | None:
        """Validation selects a split run; a full run keeps the plateau."""
        if window is not None:
            return recommend_validation(best, checked)
        if not any(item.valid for item in best):
            return None
        grid, values = self._tested(job, ranges, rows)
        return recommend(best, scored, values, grid)

    def _oos_plan(self, job: StoredJob, config: dict[str, Any]) -> Plan:
        """Train and validation as warmup, trades only in the stored test."""
        split = config["split"]
        test_start = datetime.fromisoformat(split["test_start"])
        test_end = datetime.fromisoformat(split["test_end"])
        version = self._library.program(job.strategy_id, job.strategy_version)
        base = space(version.parameters)
        asset = self._research.asset(job.asset_id)
        sizing = SizingInput(**config["sizing"])
        daily, intraday = self._research.backtest_bars(
            asset, job.period_start, test_end
        )
        section = next(
            index for index, bar in enumerate(daily) if bar.timestamp >= test_start
        )
        return Plan(
            asset=asset,
            daily=daily,
            intraday=intraday,
            program=_program_text(version.program),
            space=base,
            sizer=builder_sizer(
                sizing.method,
                sizing.compounding,
                sizing.units,
                sizing.amount,
                sizing.percent,
                sizing.stop,
                asset.currency,
            ),
            costs=build_costs(CostInput(**config["costs"]), asset.currency),
            section=section,
        )

    def _closed_trades(
        self, job: StoredJob, candidate: int
    ) -> tuple[tuple[Decimal, ...], Decimal]:
        """Net results of closed positions on the search window, and the start."""
        stored = self._storage.optimizations.candidate(job.job_id, candidate)
        if stored is None:
            raise NotFound("candidate does not exist")
        if stored.error is not None:
            raise InvalidRequest("the recommended candidate did not finish")
        config = json.loads(job.config)
        version = self._library.program(job.strategy_id, job.strategy_version)
        base = space(version.parameters)
        asset = self._research.asset(job.asset_id)
        sizing = SizingInput(**config["sizing"])
        daily, intraday = self._research.backtest_bars(
            asset, job.period_start, job.period_end
        )
        values = parameter_set(base, json.loads(stored.parameters))
        strategy = IrStrategy(loads(_program_text(version.program)), base, values)
        try:
            result = run_backtest(
                asset,
                daily,
                strategy,
                build_costs(CostInput(**config["costs"]), asset.currency),
                intraday=intraday,
                strategy_version=strategy.version,
                sizer=builder_sizer(
                    sizing.method,
                    sizing.compounding,
                    sizing.units,
                    sizing.amount,
                    sizing.percent,
                    sizing.stop,
                    asset.currency,
                ),
            )
            report = build_report(result, daily)
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(str(exc)) from exc
        closed = tuple(
            trade.net_pnl.amount
            for trade in report.trades
            if trade.closed and trade.net_pnl is not None
        )
        return closed, report.metrics.starting.amount

    def _walk_request(self, job: StoredJob) -> _WalkRequest:
        config = json.loads(job.config)
        objective, constraints = _stored_goal(config)
        version = self._library.program(job.strategy_id, job.strategy_version)
        base = space(version.parameters)
        ranges = tuple(Range(**item) for item in config["ranges"])
        grid = narrow(base, ranges)
        asset = self._research.asset(job.asset_id)
        sizing = SizingInput(**config["sizing"])
        sizer = builder_sizer(
            sizing.method,
            sizing.compounding,
            sizing.units,
            sizing.amount,
            sizing.percent,
            sizing.stop,
            asset.currency,
        )
        costs = build_costs(CostInput(**config["costs"]), asset.currency)
        program = _program_text(version.program)
        split = config.get("split")
        span_end = (
            job.period_end
            if not isinstance(split, dict)
            else datetime.fromisoformat(split["validation_end"])
        )
        daily, intraday = self._research.backtest_bars(
            asset, job.period_start, span_end
        )
        try:
            windows = walk_forward_windows(len(daily))
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        folds = tuple(
            _fold_run(
                asset, daily, intraday, span_end, program, base, sizer, costs, window
            )
            for window in windows
        )
        algorithm = config.get("algorithm", GRID)
        seed = config.get("seed")
        budget = job.total

        def new_search() -> Search:
            if algorithm == TPE:
                if not isinstance(seed, int):
                    raise InvalidRequest("a TPE run has no seed")
                return TpeSearch(grid, budget, seed, objective, constraints)
            return GridSearch(grid)

        return _WalkRequest(
            job.job_id,
            folds,
            objective,
            constraints,
            grid,
            new_search,
            windows[0].train_bars,
            windows[0].test_bars,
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
        span, span_intraday = self._research.backtest_bars(
            asset, request.start, request.end
        )
        start = request.start or span[0].timestamp
        program = _program_text(version.program)
        validation: _Validation | None = None
        window: SplitPreview | None = None
        if request.data_mode == TRAIN:
            try:
                parts = split_counts(len(span))
            except ValueError as exc:
                raise InvalidRequest(str(exc)) from exc
            validation_start = span[parts.validation_at].timestamp
            test_start = span[parts.test_at].timestamp
            train_end = validation_start - _TICK
            validation_end = test_start - _TICK
            test_end = request.end or span[-1].timestamp + _DAY - _TICK
            plan = Plan(
                asset=asset,
                daily=span[: parts.train],
                intraday=_through(span_intraday, train_end),
                program=program,
                space=base,
                sizer=sizer,
                costs=costs,
            )
            validation = _Validation(
                Plan(
                    asset=asset,
                    daily=span[: parts.test_at],
                    intraday=_through(span_intraday, validation_end),
                    program=program,
                    space=base,
                    sizer=sizer,
                    costs=costs,
                    section=parts.train,
                ),
                objective,
                constraints,
            )
            end = train_end
            holdout: datetime | None = validation_start
            measured = parts.train
            window = SplitPreview(
                parts.train,
                parts.validation,
                parts.test,
                validation_start,
                validation_end,
                test_start,
                test_end,
            )
        else:
            end = request.end or span[-1].timestamp + _DAY - _TICK
            daily, intraday = self._research.backtest_bars(asset, start, end)
            plan = Plan(
                asset=asset,
                daily=daily,
                intraday=intraday,
                program=program,
                space=base,
                sizer=sizer,
                costs=costs,
            )
            holdout = None
            measured = len(daily)
        preview = GridPreview(
            candidates,
            start,
            end,
            measured,
            holdout,
            grid_size,
            algorithm,
            request.algorithm,
            window,
        )
        return _Prepared(plan, grid, preview, objective, constraints, validation)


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
            "split": None if preview.split is None else _split_config(preview.split),
        },
        sort_keys=True,
    )


def _split_config(window: SplitPreview) -> dict[str, Any]:
    return {
        "test_bars": window.test_bars,
        "test_end": window.test_end.isoformat(),
        "test_start": window.test_start.isoformat(),
        "train_bars": window.train_bars,
        "validation_bars": window.validation_bars,
        "validation_end": window.validation_end.isoformat(),
        "validation_start": window.validation_start.isoformat(),
    }


def _stored_split(raw: Any) -> SplitPreview | None:
    if not isinstance(raw, dict):
        return None
    return SplitPreview(
        raw["train_bars"],
        raw["validation_bars"],
        raw["test_bars"],
        datetime.fromisoformat(raw["validation_start"]),
        datetime.fromisoformat(raw["validation_end"]),
        datetime.fromisoformat(raw["test_start"]),
        datetime.fromisoformat(raw["test_end"]),
    )


def _validation_scores(
    objective: Objective,
    constraints: tuple[Constraint, ...],
    best: Sequence[Scored],
    rows: Mapping[int, StoredCandidate],
) -> dict[int, Scored]:
    present = [
        (item.candidate, parsed_metrics(rows[item.candidate].validation_metrics))
        for item in best
        if rows[item.candidate].validation_metrics is not None
    ]
    return {item.candidate: item for item in score(objective, constraints, present)}


def _candidate_view(
    row: StoredCandidate, scored: Scored, validation: Scored | None
) -> CandidateView:
    checked = row.validation_metrics is not None or row.validation_error is not None
    return CandidateView(
        candidate=row.candidate,
        values=json.loads(row.parameters),
        metrics={} if row.metrics is None else json.loads(row.metrics),
        error=row.error,
        score=scored.score,
        statuses=scored.statuses,
        valid=scored.valid,
        validation_metrics=None
        if row.validation_metrics is None
        else json.loads(row.validation_metrics),
        validation_error=row.validation_error,
        validation_score=None if validation is None else validation.score,
        validation_valid=None
        if not checked
        else validation is not None
        and validation.valid
        and row.validation_error is None,
    )


def _fold_run(
    asset: Any,
    daily: Sequence[Any],
    intraday: Sequence[Any],
    span_end: datetime,
    program: str,
    base: ParameterSpace,
    sizer: Any,
    costs: Any,
    window: FoldWindow,
) -> _FoldRun:
    """Search plan sees only the in-sample bars. The out-of-sample plan uses
    them as warmup and trades from the first out-of-sample bar."""
    test_at = window.test_at
    test_end_at = test_at + window.test_bars
    train_start = daily[window.train_at].timestamp
    test_start = daily[test_at].timestamp
    train_end = _edge(daily, test_at, span_end)
    test_end = _edge(daily, test_end_at, span_end)
    shared = dict(
        asset=asset,
        program=program,
        space=base,
        sizer=sizer,
        costs=costs,
    )
    return _FoldRun(
        Plan(
            **shared,
            daily=tuple(daily[window.train_at : test_at]),
            intraday=_between(intraday, train_start, train_end),
        ),
        Plan(
            **shared,
            daily=tuple(daily[window.train_at : test_end_at]),
            intraday=_between(intraday, train_start, test_end),
            section=window.train_bars,
        ),
        train_start,
        train_end,
        test_start,
        test_end,
    )


def _edge(daily: Sequence[Any], index: int, span_end: datetime) -> datetime:
    if index >= len(daily):
        return span_end
    return daily[index].timestamp - _TICK


def _between(bars: Sequence[Any], start: datetime, end: datetime) -> tuple[Any, ...]:
    return tuple(bar for bar in bars if start <= bar.timestamp <= end)


def _fold_body(fold: _FoldRun, index: int) -> dict[str, Any]:
    return {
        "error": None,
        "fold": index,
        "oos_error": None,
        "oos_metrics": None,
        "oos_score": None,
        "oos_valid": None,
        "test_end": fold.test_end.isoformat(),
        "test_start": fold.test_start.isoformat(),
        "train_end": fold.train_end.isoformat(),
        "train_score": None,
        "train_start": fold.train_start.isoformat(),
        "values": None,
    }


def _four_digits(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.0001")), "f")


def _monte_json(result: MonteCarlo) -> str:
    return json.dumps(
        {
            "bins": [
                {
                    "count": item.count,
                    "high": format(item.high, "f"),
                    "low": format(item.low, "f"),
                }
                for item in result.bins
            ],
            "ending": _quantile_json(result.ending),
            "loss_probability": format(result.loss_probability, "f"),
            "max_drawdown": _quantile_json(result.max_drawdown),
            "seed": result.seed,
            "simulations": result.simulations,
            "starting": format(result.starting, "f"),
            "trades": result.trades,
        },
        sort_keys=True,
    )


def _quantile_json(value: Any) -> dict[str, str]:
    return {
        "max": format(value.maximum, "f"),
        "min": format(value.minimum, "f"),
        "p05": format(value.p05, "f"),
        "p50": format(value.p50, "f"),
        "p95": format(value.p95, "f"),
    }


def _monte_view(job: StoredJob) -> MonteCarloView | None:
    if job.monte_candidate is None:
        return None
    if job.monte_error or not job.monte_result:
        return MonteCarloView(job.monte_candidate, job.monte_error, None)
    raw = json.loads(job.monte_result)
    return MonteCarloView(job.monte_candidate, None, _monte_result(raw))


def _monte_result(raw: dict[str, Any]) -> MonteCarlo:
    return MonteCarlo(
        raw["seed"],
        raw["simulations"],
        raw["trades"],
        Decimal(raw["starting"]),
        Decimal(raw["loss_probability"]),
        _quantiles(raw["ending"]),
        _quantiles(raw["max_drawdown"]),
        tuple(
            Bin(Decimal(item["low"]), Decimal(item["high"]), item["count"])
            for item in raw["bins"]
        ),
    )


def _quantiles(item: dict[str, str]) -> Quantiles:
    return Quantiles(
        Decimal(item["min"]),
        Decimal(item["p05"]),
        Decimal(item["p50"]),
        Decimal(item["p95"]),
        Decimal(item["max"]),
    )


def _edge_json(result: Edge) -> str:
    return json.dumps(
        {
            "at_least_as_good": format(result.at_least_as_good, "f"),
            "bins": [
                {
                    "count": item.count,
                    "high": format(item.high, "f"),
                    "low": format(item.low, "f"),
                }
                for item in result.bins
            ],
            "null_ending": _quantile_json(result.null_ending),
            "observed": format(result.observed, "f"),
            "seed": result.seed,
            "simulations": result.simulations,
            "starting": format(result.starting, "f"),
            "trades": result.trades,
        },
        sort_keys=True,
    )


def _edge_view(job: StoredJob) -> EdgeView | None:
    if job.edge_candidate is None:
        return None
    if job.edge_error or not job.edge_result:
        return EdgeView(job.edge_candidate, job.edge_error, None)
    raw = json.loads(job.edge_result)
    return EdgeView(job.edge_candidate, None, _edge_result(raw))


def _edge_result(raw: dict[str, Any]) -> Edge:
    return Edge(
        raw["seed"],
        raw["simulations"],
        raw["trades"],
        Decimal(raw["starting"]),
        Decimal(raw["observed"]),
        Decimal(raw["at_least_as_good"]),
        _quantiles(raw["null_ending"]),
        tuple(
            Bin(Decimal(item["low"]), Decimal(item["high"]), item["count"])
            for item in raw["bins"]
        ),
    )


def _walk_view(job: StoredJob) -> WalkView | None:
    if job.walk_status is None:
        return None
    if job.walk_status != DONE or not job.walk_result:
        return WalkView(
            job.walk_status, job.walk_progress, None, None, None, (), job.walk_error
        )
    raw = json.loads(job.walk_result)
    mean = raw["mean_oos_score"]
    return WalkView(
        job.walk_status,
        job.walk_progress,
        raw["train_bars"],
        raw["oos_bars"],
        None if mean is None else Decimal(mean),
        tuple(_fold_view(item) for item in raw["folds"]),
        None,
    )


def _fold_view(raw: dict[str, Any]) -> WalkFoldView:
    train_score = raw["train_score"]
    oos_score = raw["oos_score"]
    return WalkFoldView(
        raw["fold"],
        datetime.fromisoformat(raw["train_start"]),
        datetime.fromisoformat(raw["train_end"]),
        datetime.fromisoformat(raw["test_start"]),
        datetime.fromisoformat(raw["test_end"]),
        raw["values"],
        None if train_score is None else Decimal(train_score),
        None if oos_score is None else Decimal(oos_score),
        raw["oos_valid"],
        raw["oos_metrics"],
        raw["oos_error"],
        raw["error"],
    )


def _through(bars: Sequence[Any], end: datetime) -> tuple[Any, ...]:
    return tuple(bar for bar in bars if bar.timestamp <= end)


def _parse(kind: Any, value: str, label: str) -> Any:
    try:
        return kind(value)
    except ValueError as exc:
        raise InvalidRequest(f"unknown {label}: {value}") from exc


def _now() -> datetime:
    return datetime.now(timezone.utc)
