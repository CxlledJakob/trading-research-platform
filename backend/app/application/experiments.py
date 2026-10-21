"""Save one finished optimization as a comparable experiment.

The snapshot pins the recommended candidate and whatever robustness is
already stored. A second save of the same run is rejected. Name, notes,
and tags can change later; the numbers cannot.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.application.builder import builder_sizer, space
from app.application.errors import InvalidRequest, NotFound
from app.application.library import Library
from app.application.optimizer import JobView, Optimizer
from app.application.research import Research, build_costs
from app.application.strategies import CostInput, SizingInput
from app.domain.ids import ExperimentId, StrategyId
from app.domain.market_data.bar import Timeframe
from app.domain.research.benchmark import Benchmark
from app.domain.research.experiment import (
    FULL_POLICY,
    SPLIT_POLICY,
    Algorithm,
    DataContext,
    Experiment,
    OptimizerConfig,
)
from app.domain.research.grid import Range, narrow
from app.domain.research.strategy_version import StrategyRef
from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.experiments import StoredExperiment
from app.infrastructure.storage.optimizations import DONE
from app.infrastructure.storage.store import Storage

Clock = Callable[[], datetime]


@dataclass(frozen=True, slots=True)
class ExperimentView:
    experiment_id: str
    job_id: str
    name: str
    notes: str
    tags: tuple[str, ...]
    created_at: datetime
    strategy_name: str
    strategy_version: int
    asset_id: str
    data_mode: str
    split_policy: str
    period_start: datetime
    period_end: datetime
    benchmark: str
    candidate: int
    score: str | None
    oos_net_profit: str | None
    oos_error: str | None
    walk_mean: str | None
    monte_loss: str | None
    edge_share: str | None


class Experiments:
    def __init__(self, storage: Storage, clock: Clock | None = None) -> None:
        self._storage = storage
        self._clock = clock or _now
        self._optimizer = Optimizer(storage, None, self._clock)
        self._research = Research(storage)
        self._library = Library(storage)

    def list(self) -> tuple[ExperimentView, ...]:
        return tuple(_view(item) for item in self._storage.experiments.list())

    def get(self, experiment_id: str) -> ExperimentView:
        stored = self._storage.experiments.get(experiment_id)
        if stored is None:
            raise NotFound("experiment does not exist")
        return _view(stored)

    def save(
        self,
        job_id: str,
        name: str = "",
        notes: str = "",
        tags: Sequence[str] = (),
    ) -> ExperimentView:
        """Snapshot the recommended candidate of one finished run."""
        if self._storage.experiments.by_job(job_id) is not None:
            raise InvalidRequest("this run is already saved as an experiment")
        view = self._optimizer.job(job_id)
        job = view.job
        if job.status != DONE:
            raise InvalidRequest("an experiment starts when the run has finished")
        chosen = view.recommendation
        if chosen is None:
            raise InvalidRequest("an experiment starts for the recommended candidate")
        config = json.loads(job.config)
        policy, end = _window(view)
        asset = self._research.asset(job.asset_id)
        daily, intraday = self._research.backtest_bars(asset, job.period_start, end)
        version = self._library.program(job.strategy_id, job.strategy_version)
        grid = narrow(
            space(version.parameters),
            tuple(Range(**item) for item in config["ranges"]),
        )
        sizing = SizingInput(**config["sizing"])
        values, score = _promoted(view, chosen.candidate)
        try:
            experiment = Experiment(
                experiment_id=ExperimentId.generate(),
                name=name or view.strategy_name,
                strategy=StrategyRef(
                    StrategyId.parse(job.strategy_id), job.strategy_version
                ),
                space=grid,
                data=DataContext(
                    asset.asset_id,
                    asset.currency,
                    daily[0].source,
                    daily[0].adjustment,
                    job.period_start,
                    end,
                    intrabar=Timeframe.H4 if intraday else None,
                ),
                costs=build_costs(CostInput(**config["costs"]), asset.currency),
                sizing=builder_sizer(
                    sizing.method,
                    sizing.compounding,
                    sizing.units,
                    sizing.amount,
                    sizing.percent,
                    sizing.stop,
                    asset.currency,
                ),
                created_at=self._clock(),
                benchmark=Benchmark(),
                optimizer=OptimizerConfig(
                    Algorithm(view.algorithm),
                    view.seed if isinstance(view.seed, int) and view.seed >= 0 else 0,
                    job.total if view.algorithm == Algorithm.TPE else None,
                ),
                objective=view.objective,
                constraints=view.constraints,
                split_policy=policy,
                notes=notes,
                tags=tuple(tags),
            )
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(str(exc)) from exc
        record = _record(view, end, policy, values, score)
        stored = StoredExperiment(
            experiment.experiment_id.value,
            job.job_id,
            experiment.name,
            experiment.notes,
            json.dumps(list(experiment.tags)),
            experiment.created_at,
            json.dumps(record, sort_keys=True),
        )
        try:
            self._storage.experiments.insert(stored)
        except StorageError as exc:
            raise InvalidRequest("this run is already saved as an experiment") from exc
        return _view(stored)

    def update(
        self, experiment_id: str, name: str, notes: str, tags: Sequence[str]
    ) -> ExperimentView:
        """Replace name, notes, and tags. The snapshot stays."""
        cleaned = _clean_tags(tags)
        if not isinstance(name, str) or not name.strip():
            raise InvalidRequest("experiment name must not be blank")
        if not isinstance(notes, str):
            raise InvalidRequest("notes must be text")
        saved = self._storage.experiments.update_text(
            experiment_id, name.strip(), notes, json.dumps(list(cleaned))
        )
        if not saved:
            raise NotFound("experiment does not exist")
        return self.get(experiment_id)


def _window(view: JobView) -> tuple[str, datetime]:
    job = view.job
    if job.data_mode == "full":
        return FULL_POLICY, job.period_end
    if view.split is None:
        raise InvalidRequest("this run has no stored split")
    return SPLIT_POLICY, view.split.test_end


def _promoted(view: JobView, candidate: int) -> tuple[dict[str, Any], str | None]:
    chosen = next((item for item in view.top if item.candidate == candidate), None)
    if chosen is None:
        raise NotFound("candidate does not exist")
    return chosen.values, format(chosen.score, "f")


def _record(
    view: JobView,
    end: datetime,
    policy: str,
    values: dict[str, Any],
    score: str | None,
) -> dict[str, Any]:
    job = view.job
    chosen = view.recommendation
    assert chosen is not None
    oos_net = None
    oos_error = None
    if job.oos_candidate == chosen.candidate and job.oos_metrics:
        raw_net = json.loads(job.oos_metrics).get("net_profit")
        oos_net = None if raw_net is None else str(raw_net)
    if job.oos_candidate == chosen.candidate:
        oos_error = job.oos_error
    walk = view.walk
    monte = view.monte.result if view.monte is not None else None
    edge = view.edge.result if view.edge is not None else None
    return {
        "asset_id": job.asset_id,
        "benchmark": "buy_and_hold",
        "candidate": chosen.candidate,
        "data_mode": job.data_mode,
        "edge_share": None if edge is None else format(edge.at_least_as_good, "f"),
        "monte_loss": None if monte is None else format(monte.loss_probability, "f"),
        "oos_error": oos_error,
        "oos_net_profit": oos_net,
        "parameters": values,
        "period_end": end.isoformat(),
        "period_start": job.period_start.isoformat(),
        "score": score,
        "split_policy": policy,
        "strategy_name": view.strategy_name,
        "strategy_version": job.strategy_version,
        "walk_mean": None
        if walk is None or walk.status != DONE or walk.mean_oos_score is None
        else format(walk.mean_oos_score, "f"),
    }


def _view(stored: StoredExperiment) -> ExperimentView:
    record = json.loads(stored.record)
    return ExperimentView(
        stored.experiment_id,
        stored.job_id,
        stored.name,
        stored.notes,
        tuple(json.loads(stored.tags)),
        stored.created_at,
        record["strategy_name"],
        record["strategy_version"],
        record["asset_id"],
        record["data_mode"],
        record["split_policy"],
        datetime.fromisoformat(record["period_start"]),
        datetime.fromisoformat(record["period_end"]),
        record["benchmark"],
        record["candidate"],
        record["score"],
        record["oos_net_profit"],
        record["oos_error"],
        record["walk_mean"],
        record["monte_loss"],
        record["edge_share"],
    )


def _clean_tags(tags: Sequence[str]) -> tuple[str, ...]:
    cleaned: list[str] = []
    for tag in tags:
        if not isinstance(tag, str) or not tag.strip():
            raise InvalidRequest("tags must not be blank")
        if tag.strip() not in cleaned:
            cleaned.append(tag.strip())
    return tuple(cleaned)


def _now() -> datetime:
    return datetime.now(timezone.utc)
