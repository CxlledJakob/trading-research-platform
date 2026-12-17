"""JSON shapes at the REST boundary.

Amounts and rates are strings so a binary float never enters the domain.
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.application.alerts import AlertSnapshot, ConditionInput
from app.application.builder import BuilderCheck, ParameterInput
from app.application.experiments import ExperimentView
from app.application.library import LibraryOverview, StrategyView, VersionView
from app.application.manual import BookView, PositionView, RateView
from app.application.minute_import import MinuteImport
from app.application.optimizer import (
    ConstraintInput,
    EdgeView,
    GridInput,
    GridPreview,
    JobView,
    MonteCarloView,
    PointView,
    TermInput,
    WalkView,
)
from app.application.overview import Overview, SettingsView, UpdateReport
from app.application.research import (
    AssetView,
    BacktestInput,
    BarSeriesView,
    RunSummary,
    StoredRun,
    ClauseInput,
    TaxonomyInput,
    WatchView,
    WatchlistEntry,
)
from app.application.strategies import (
    CostInput,
    SizingInput,
    StrategyInfo,
    StrategyInput,
)
from app.domain.alerts import AlertEvent, AlertRule
from app.domain.analysis.conditions import Condition
from app.domain.analysis.engine import Analysis
from app.domain.execution.costs import CostProfile
from app.domain.market_data.health import SeriesHealth
from app.domain.money import Money
from app.domain.performance.report import EquityPoint, JournalEntry, TradeMetrics
from app.domain.portfolio.manual import BookTrade
from app.domain.quantity import Quantity
from app.domain.research.grid import MAX_CANDIDATES, Range
from app.domain.watchlist.insights import Spark
from app.domain.watchlist.marks import Collection, UserLabel
from app.infrastructure.storage.updates import SeriesUpdate


class ParametersRequest(BaseModel):
    """Optional parameters of a registered strategy."""

    model_config = ConfigDict(extra="forbid")

    period: int | None = None
    stop: str | None = None
    target: str | None = None
    trail: str | None = None
    target_quantity: str | None = None


class SizingRequest(BaseModel):
    """One V1 sizing instruction."""

    model_config = ConfigDict(extra="forbid")

    method: Literal["fixed_units", "fixed_amount", "account_percent", "risk_percent"]
    compounding: bool = True
    units: str | None = None
    amount: str | None = None
    percent: str | None = None
    stop: str | None = None

    def to_input(self) -> SizingInput:
        return SizingInput(
            self.method,
            self.compounding,
            self.units,
            self.amount,
            self.percent,
            self.stop,
        )


class CostRequest(BaseModel):
    """A named preset, or every explicit cost field."""

    model_config = ConfigDict(extra="forbid")

    preset: Literal["zero", "trade_republic", "ing"] | None = None
    fixed: str | None = None
    percent: str | None = None
    minimum: str | None = None
    maximum: str | None = None
    free_threshold: str | None = None
    spread: str | None = None
    slippage: str | None = None

    def to_input(self) -> CostInput:
        return CostInput(
            self.preset,
            self.fixed,
            self.percent,
            self.minimum,
            self.maximum,
            self.free_threshold,
            self.spread,
            self.slippage,
        )


class BuilderParameterRequest(BaseModel):
    """One parameter definition of a builder program, as text."""

    model_config = ConfigDict(extra="forbid")

    name: str
    kind: Literal["integer", "decimal", "boolean"]
    default: str
    minimum: str | None = None
    maximum: str | None = None
    step: str | None = None
    optimizer_enabled: bool = True

    def to_input(self) -> ParameterInput:
        return ParameterInput(
            self.name,
            self.kind,
            self.default,
            self.minimum,
            self.maximum,
            self.step,
            self.optimizer_enabled,
        )


class BuilderCheckRequest(BaseModel):
    """A builder program as IR JSON with its parameter definitions."""

    model_config = ConfigDict(extra="forbid")

    program: dict[str, Any]
    parameters: list[BuilderParameterRequest] = Field(default_factory=list)


class ProblemResponse(BaseModel):
    path: str
    message: str


class BuilderCheckResponse(BaseModel):
    valid: bool
    text: str | None
    problems: list[ProblemResponse]


def builder_check_response(result: BuilderCheck) -> BuilderCheckResponse:
    return BuilderCheckResponse(
        valid=result.valid,
        text=result.text,
        problems=[
            ProblemResponse(path=p.path, message=p.message) for p in result.problems
        ],
    )


class NewStrategyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    program: dict[str, Any]
    parameters: list[BuilderParameterRequest] = Field(default_factory=list)
    notes: str = ""


class NewVersionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program: dict[str, Any]
    parameters: list[BuilderParameterRequest] = Field(default_factory=list)
    notes: str = ""


class CloneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    name: str


class BuilderParameterResponse(BaseModel):
    name: str
    kind: str
    default: str
    minimum: str | None
    maximum: str | None
    step: str | None
    optimizer_enabled: bool


class VersionResponse(BaseModel):
    version: int
    program: dict[str, Any]
    parameters: list[BuilderParameterResponse]
    notes: str
    created_at: datetime


class LibraryStrategyResponse(BaseModel):
    strategy_id: str
    name: str
    kind: str
    archived: bool
    created_at: datetime
    latest_version: int
    versions: list[VersionResponse]


class LibraryResponse(BaseModel):
    python: list[StrategyResponse]
    strategies: list[LibraryStrategyResponse]


def library_strategy_response(view: StrategyView) -> LibraryStrategyResponse:
    return LibraryStrategyResponse(
        strategy_id=view.strategy_id,
        name=view.name,
        kind=view.kind.value,
        archived=view.archived,
        created_at=view.created_at,
        latest_version=view.latest_version,
        versions=[_version_response(version) for version in view.versions],
    )


def library_response(overview: LibraryOverview) -> LibraryResponse:
    return LibraryResponse(
        python=[strategy_response(info) for info in overview.python],
        strategies=[library_strategy_response(view) for view in overview.strategies],
    )


def _version_response(view: VersionView) -> VersionResponse:
    return VersionResponse(
        version=view.version,
        program=view.program,
        parameters=[
            BuilderParameterResponse(
                name=p.name,
                kind=p.kind,
                default=p.default,
                minimum=p.minimum,
                maximum=p.maximum,
                step=p.step,
                optimizer_enabled=p.optimizer_enabled,
            )
            for p in view.parameters
        ],
        notes=view.notes,
        created_at=view.created_at,
    )


class BacktestRequest(BaseModel):
    """Run one registered strategy or a builder program on daily bars."""

    model_config = ConfigDict(extra="forbid")

    asset_id: str
    strategy: Literal["sma_cross", "protected_entry", "builder"]
    parameters: ParametersRequest = Field(default_factory=ParametersRequest)
    sizing: SizingRequest
    costs: CostRequest
    start: datetime | None = None
    end: datetime | None = None
    program: dict[str, Any] | None = None
    builder_parameters: list[BuilderParameterRequest] = Field(default_factory=list)
    library_strategy_id: str | None = None
    library_version: int | None = None

    def to_input(self) -> BacktestInput:
        parameters = self.parameters
        return BacktestInput(
            asset_id=self.asset_id,
            strategy=self.strategy,
            parameters=StrategyInput(
                parameters.period,
                parameters.stop,
                parameters.target,
                parameters.trail,
                parameters.target_quantity,
            ),
            sizing=self.sizing.to_input(),
            costs=self.costs.to_input(),
            start=self.start,
            end=self.end,
            program=self.program,
            builder_parameters=tuple(p.to_input() for p in self.builder_parameters),
            library_strategy_id=self.library_strategy_id,
            library_version=self.library_version,
        )


class RangeRequest(BaseModel):
    """A narrower search for one parameter; empty bounds keep the version's."""

    model_config = ConfigDict(extra="forbid")

    name: str
    enabled: bool = True
    minimum: str | None = None
    maximum: str | None = None
    step: str | None = None


class TermRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric: str
    direction: Literal["maximize", "minimize"]
    weight: str = "1"


class ConstraintRequest(BaseModel):
    """A hard bound; fractions such as drawdown are given as 0.25 for 25 %."""

    model_config = ConfigDict(extra="forbid")

    metric: str
    bound: Literal[">=", "<="]
    limit: str


class GridRequest(BaseModel):
    """A search over a saved builder version on one asset."""

    model_config = ConfigDict(extra="forbid")

    strategy_id: str
    version: int
    asset_id: str
    data_mode: Literal["train", "full"]
    start: datetime | None = None
    end: datetime | None = None
    ranges: list[RangeRequest] = Field(default_factory=list)
    objective: list[TermRequest]
    constraints: list[ConstraintRequest] = Field(default_factory=list)
    sizing: SizingRequest
    costs: CostRequest
    algorithm: Literal["grid", "tpe"] = "grid"
    budget: int | None = None
    seed: int | None = None

    def to_input(self) -> GridInput:
        return GridInput(
            strategy_id=self.strategy_id,
            version=self.version,
            asset_id=self.asset_id,
            data_mode=self.data_mode,
            start=self.start,
            end=self.end,
            ranges=tuple(
                Range(r.name, r.enabled, r.minimum, r.maximum, r.step)
                for r in self.ranges
            ),
            objective=tuple(
                TermInput(t.metric, t.direction, t.weight) for t in self.objective
            ),
            constraints=tuple(
                ConstraintInput(c.metric, c.bound, c.limit) for c in self.constraints
            ),
            sizing=self.sizing.to_input(),
            costs=self.costs.to_input(),
            algorithm=self.algorithm,
            budget=self.budget,
            seed=self.seed,
        )


class SplitResponse(BaseModel):
    train_bars: int
    validation_bars: int
    test_bars: int
    validation_start: datetime
    validation_end: datetime
    test_start: datetime
    test_end: datetime


class GridPreviewResponse(BaseModel):
    candidates: int
    limit: int
    period_start: datetime
    period_end: datetime
    daily_bars: int
    holdout_start: datetime | None
    grid_size: int
    algorithm: str
    requested_algorithm: str
    split: SplitResponse | None = None


class RangeResponse(BaseModel):
    name: str
    enabled: bool
    minimum: str | None
    maximum: str | None
    step: str | None


class CandidateResponse(BaseModel):
    candidate: int
    values: dict[str, Any]
    metrics: dict[str, str | None]
    error: str | None
    score: str
    constraints: list[str]
    valid: bool
    validation_metrics: dict[str, str | None] | None = None
    validation_error: str | None = None
    validation_score: str | None = None
    validation_valid: bool | None = None


class TermResponse(BaseModel):
    metric: str
    direction: str
    weight: str


class ConstraintResponse(BaseModel):
    metric: str
    bound: str
    limit: str


class RecommendationResponse(BaseModel):
    """``basis`` is ``validation`` or ``plateau``. Stability belongs to the
    plateau; ``validation_score`` belongs to the split."""

    candidate: int
    basis: str
    stability: str | None = None
    neighbours: int | None = None
    validation_score: str | None = None


class PointResponse(BaseModel):
    candidate: int
    values: dict[str, Any]
    score: str
    valid: bool
    error: str | None


def point_response(point: PointView) -> PointResponse:
    return PointResponse(
        candidate=point.candidate,
        values=point.values,
        score=_score_text(point.score),
        valid=point.valid,
        error=point.error,
    )


class OosResponse(BaseModel):
    candidate: int
    metrics: dict[str, str | None] | None
    error: str | None


class WalkFoldResponse(BaseModel):
    fold: int
    train_start: datetime
    train_end: datetime
    test_start: datetime
    test_end: datetime
    values: dict[str, Any] | None
    train_score: str | None
    oos_score: str | None
    oos_valid: bool | None
    oos_metrics: dict[str, str | None] | None
    oos_error: str | None
    error: str | None


class WalkForwardResponse(BaseModel):
    status: str
    progress: int
    train_bars: int | None
    oos_bars: int | None
    mean_oos_score: str | None
    folds: list[WalkFoldResponse]
    error: str | None


class QuantileResponse(BaseModel):
    minimum: str
    p05: str
    p50: str
    p95: str
    maximum: str


class MonteBinResponse(BaseModel):
    low: str
    high: str
    count: int


class MonteCarloResponse(BaseModel):
    candidate: int
    error: str | None
    seed: int | None = None
    simulations: int | None = None
    trades: int | None = None
    starting: str | None = None
    loss_probability: str | None = None
    ending: QuantileResponse | None = None
    max_drawdown: QuantileResponse | None = None
    bins: list[MonteBinResponse] = Field(default_factory=list)


class EdgeResponse(BaseModel):
    candidate: int
    error: str | None
    seed: int | None = None
    simulations: int | None = None
    trades: int | None = None
    starting: str | None = None
    observed: str | None = None
    at_least_as_good: str | None = None
    null_ending: QuantileResponse | None = None
    bins: list[MonteBinResponse] = Field(default_factory=list)


class ExperimentBody(BaseModel):
    job_id: str
    name: str = ""
    notes: str = ""
    tags: list[str] = Field(default_factory=list)


class ExperimentText(BaseModel):
    name: str
    notes: str = ""
    tags: list[str] = Field(default_factory=list)


class ExperimentResponse(BaseModel):
    experiment_id: str
    job_id: str
    name: str
    notes: str
    tags: list[str]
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


class JobResponse(BaseModel):
    job_id: str
    strategy_id: str
    strategy_name: str
    strategy_version: int
    asset_id: str
    data_mode: str
    period_start: datetime
    period_end: datetime
    objective: list[TermResponse]
    constraints: list[ConstraintResponse]
    ranges: list[RangeResponse]
    status: str
    total: int
    done: int
    failed_candidates: int
    valid_candidates: int
    error: str | None
    created_at: datetime
    finished_at: datetime | None
    top: list[CandidateResponse]
    recommendation: RecommendationResponse | None
    algorithm: str
    requested_algorithm: str
    grid_size: int | None
    seed: int | None
    random_seed: bool
    split: SplitResponse | None = None
    oos: OosResponse | None = None
    walk_forward: WalkForwardResponse | None = None
    monte_carlo: MonteCarloResponse | None = None
    edge: EdgeResponse | None = None


def grid_preview_response(preview: GridPreview) -> GridPreviewResponse:
    return GridPreviewResponse(
        candidates=preview.candidates,
        limit=MAX_CANDIDATES,
        period_start=preview.period_start,
        period_end=preview.period_end,
        daily_bars=preview.daily_bars,
        holdout_start=preview.holdout_start,
        grid_size=preview.grid_size,
        algorithm=preview.algorithm,
        requested_algorithm=preview.requested_algorithm,
        split=_split_response(preview.split),
    )


def experiment_response(view: ExperimentView) -> ExperimentResponse:
    return ExperimentResponse(
        experiment_id=view.experiment_id,
        job_id=view.job_id,
        name=view.name,
        notes=view.notes,
        tags=list(view.tags),
        created_at=view.created_at,
        strategy_name=view.strategy_name,
        strategy_version=view.strategy_version,
        asset_id=view.asset_id,
        data_mode=view.data_mode,
        split_policy=view.split_policy,
        period_start=view.period_start,
        period_end=view.period_end,
        benchmark=view.benchmark,
        candidate=view.candidate,
        score=view.score,
        oos_net_profit=view.oos_net_profit,
        oos_error=view.oos_error,
        walk_mean=view.walk_mean,
        monte_loss=view.monte_loss,
        edge_share=view.edge_share,
    )


def job_response(view: JobView) -> JobResponse:
    job = view.job
    return JobResponse(
        job_id=job.job_id,
        strategy_id=job.strategy_id,
        strategy_name=view.strategy_name,
        strategy_version=job.strategy_version,
        asset_id=job.asset_id,
        data_mode=job.data_mode,
        period_start=job.period_start,
        period_end=job.period_end,
        objective=[
            TermResponse(
                metric=t.metric.value,
                direction=t.direction.value,
                weight=format(t.weight, "f"),
            )
            for t in view.objective.terms
        ],
        constraints=[
            ConstraintResponse(
                metric=c.metric.value, bound=c.bound.value, limit=format(c.limit, "f")
            )
            for c in view.constraints
        ],
        ranges=[
            RangeResponse(
                name=r.name,
                enabled=r.enabled,
                minimum=r.minimum,
                maximum=r.maximum,
                step=r.step,
            )
            for r in view.ranges
        ],
        status=job.status,
        total=job.total,
        done=job.done,
        failed_candidates=view.failed_candidates,
        valid_candidates=view.valid_candidates,
        error=job.error,
        created_at=job.created_at,
        finished_at=job.finished_at,
        top=[
            CandidateResponse(
                candidate=c.candidate,
                values=c.values,
                metrics=c.metrics,
                error=c.error,
                score=_score_text(c.score),
                constraints=[status.value for status in c.statuses],
                valid=c.valid,
                validation_metrics=c.validation_metrics,
                validation_error=c.validation_error,
                validation_score=None
                if c.validation_score is None
                else _score_text(c.validation_score),
                validation_valid=c.validation_valid,
            )
            for c in view.top
        ],
        recommendation=None
        if view.recommendation is None
        else RecommendationResponse(
            candidate=view.recommendation.candidate,
            basis=view.recommendation.basis,
            stability=None
            if view.recommendation.stability is None
            else _score_text(view.recommendation.stability),
            neighbours=view.recommendation.neighbours,
            validation_score=None
            if view.recommendation.validation_score is None
            else _score_text(view.recommendation.validation_score),
        ),
        algorithm=view.algorithm,
        requested_algorithm=view.requested_algorithm,
        grid_size=view.grid_size,
        seed=view.seed,
        random_seed=view.random_seed,
        split=_split_response(view.split),
        oos=None
        if job.oos_candidate is None
        else OosResponse(
            candidate=job.oos_candidate,
            metrics=None if job.oos_metrics is None else json.loads(job.oos_metrics),
            error=job.oos_error,
        ),
        walk_forward=_walk_response(view.walk),
        monte_carlo=_monte_response(view.monte),
        edge=_edge_response(view.edge),
    )


def _monte_response(monte: MonteCarloView | None) -> MonteCarloResponse | None:
    if monte is None:
        return None
    result = monte.result
    if result is None:
        return MonteCarloResponse(candidate=monte.candidate, error=monte.error)
    return MonteCarloResponse(
        candidate=monte.candidate,
        error=None,
        seed=result.seed,
        simulations=result.simulations,
        trades=result.trades,
        starting=_money_text(result.starting),
        loss_probability=_score_text(result.loss_probability),
        ending=_money_quantiles(result.ending),
        max_drawdown=_ratio_quantiles(result.max_drawdown),
        bins=[
            MonteBinResponse(
                low=_money_text(item.low),
                high=_money_text(item.high),
                count=item.count,
            )
            for item in result.bins
        ],
    )


def _money_quantiles(value: Any) -> QuantileResponse:
    return QuantileResponse(
        minimum=_money_text(value.minimum),
        p05=_money_text(value.p05),
        p50=_money_text(value.p50),
        p95=_money_text(value.p95),
        maximum=_money_text(value.maximum),
    )


def _ratio_quantiles(value: Any) -> QuantileResponse:
    return QuantileResponse(
        minimum=_score_text(value.minimum),
        p05=_score_text(value.p05),
        p50=_score_text(value.p50),
        p95=_score_text(value.p95),
        maximum=_score_text(value.maximum),
    )


def _money_text(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01")), "f")


def _edge_response(edge: EdgeView | None) -> EdgeResponse | None:
    if edge is None:
        return None
    result = edge.result
    if result is None:
        return EdgeResponse(candidate=edge.candidate, error=edge.error)
    return EdgeResponse(
        candidate=edge.candidate,
        error=None,
        seed=result.seed,
        simulations=result.simulations,
        trades=result.trades,
        starting=_money_text(result.starting),
        observed=_money_text(result.observed),
        at_least_as_good=_score_text(result.at_least_as_good),
        null_ending=_money_quantiles(result.null_ending),
        bins=[
            MonteBinResponse(
                low=_money_text(item.low),
                high=_money_text(item.high),
                count=item.count,
            )
            for item in result.bins
        ],
    )


def _walk_response(walk: WalkView | None) -> WalkForwardResponse | None:
    if walk is None:
        return None
    return WalkForwardResponse(
        status=walk.status,
        progress=walk.progress,
        train_bars=walk.train_bars,
        oos_bars=walk.oos_bars,
        mean_oos_score=None
        if walk.mean_oos_score is None
        else _score_text(walk.mean_oos_score),
        folds=[
            WalkFoldResponse(
                fold=item.fold,
                train_start=item.train_start,
                train_end=item.train_end,
                test_start=item.test_start,
                test_end=item.test_end,
                values=item.values,
                train_score=None
                if item.train_score is None
                else _score_text(item.train_score),
                oos_score=None
                if item.oos_score is None
                else _score_text(item.oos_score),
                oos_valid=item.oos_valid,
                oos_metrics=item.oos_metrics,
                oos_error=item.oos_error,
                error=item.error,
            )
            for item in walk.folds
        ],
        error=walk.error,
    )


def _split_response(window: Any) -> SplitResponse | None:
    if window is None:
        return None
    return SplitResponse(
        train_bars=window.train_bars,
        validation_bars=window.validation_bars,
        test_bars=window.test_bars,
        validation_start=window.validation_start,
        validation_end=window.validation_end,
        test_start=window.test_start,
        test_end=window.test_end,
    )


class HealthResponse(BaseModel):
    status: str


class SparkResponse(BaseModel):
    range: str
    timeframe: str
    start: datetime
    end: datetime
    change: str | None
    closes: list[str]


class WatchlistItemResponse(BaseModel):
    asset_id: str
    symbol: str
    name: str
    currency: str
    price: str | None
    daily_change: str | None
    daily_change_amount: str | None
    sma_50: str | None
    sma_100: str | None
    sma_200: str | None
    versus_sma_200: str | None
    trend: str | None
    rsi: str | None
    macd: str | None
    macd_histogram: str | None
    as_of: datetime | None
    asset_type: str
    country: str | None
    exchange: str | None
    sector: str | None
    industry: str | None
    distance_sma_200: str | None
    performance: dict[str, str | None]
    labels: list[str]
    spark: SparkResponse | None
    label_ids: list[str]
    collection_ids: list[str]


class UserLabelResponse(BaseModel):
    label_id: str
    name: str
    color: str


class CollectionResponse(BaseModel):
    collection_id: str
    name: str


class WatchlistResponse(BaseModel):
    range: str
    items: list[WatchlistItemResponse]
    labels: list[UserLabelResponse]
    collections: list[CollectionResponse]


class LabelWriteRequest(BaseModel):
    """A user label. The name is trimmed and must be unique ignoring case."""

    model_config = ConfigDict(extra="forbid")

    name: str
    color: str


class CollectionWriteRequest(BaseModel):
    """A collection name. It is trimmed and must be unique ignoring case."""

    model_config = ConfigDict(extra="forbid")

    name: str


class LabelMembershipRequest(BaseModel):
    """The full set of labels for one asset. Missing ids are removed."""

    model_config = ConfigDict(extra="forbid")

    label_ids: list[str]


class CollectionMembershipRequest(BaseModel):
    """The full set of collections for one asset. Missing ids are removed."""

    model_config = ConfigDict(extra="forbid")

    collection_ids: list[str]


class ClauseRequest(BaseModel):
    """One filter row. ``link`` joins it to the row above and is ignored on the first."""

    model_config = ConfigDict(extra="forbid")

    field: str
    op: str
    value: str
    negated: bool = False
    link: str = "and"

    def to_input(self) -> ClauseInput:
        return ClauseInput(self.field, self.op, self.value, self.negated, self.link)


class ViewWriteRequest(BaseModel):
    """A saved view: filter, grouping, and sparkline range."""

    model_config = ConfigDict(extra="forbid")

    name: str
    grouping: str
    range: str
    clauses: list[ClauseRequest]


class MatchRequest(BaseModel):
    """A draft filter for one sparkline range."""

    model_config = ConfigDict(extra="forbid")

    range: str
    clauses: list[ClauseRequest]


class ClauseResponse(BaseModel):
    field: str
    op: str
    value: str
    negated: bool
    link: str


class WatchViewResponse(BaseModel):
    view_id: str
    name: str
    grouping: str
    range: str
    clauses: list[ClauseResponse]


class MatchResponse(BaseModel):
    asset_ids: list[str]


class LabelMembershipResponse(BaseModel):
    label_ids: list[str]


class CollectionMembershipResponse(BaseModel):
    collection_ids: list[str]


class TaxonomyRequest(BaseModel):
    """Classification of one asset. A blank or missing field is cleared."""

    model_config = ConfigDict(extra="forbid")

    country: str | None = None
    exchange: str | None = None
    sector: str | None = None
    industry: str | None = None

    def to_input(self) -> TaxonomyInput:
        return TaxonomyInput(
            country=self.country,
            exchange=self.exchange,
            sector=self.sector,
            industry=self.industry,
        )


class MappingResponse(BaseModel):
    provider: str
    provider_symbol: str
    market: str | None
    timeframe: str
    priority: int


class AssetResponse(BaseModel):
    asset_id: str
    symbol: str
    name: str
    asset_type: str
    currency: str
    active: bool
    isin: str | None
    wkn: str | None
    country: str | None
    exchange: str | None
    sector: str | None
    industry: str | None
    research_enabled: bool
    optimization_enabled: bool
    deep_intraday_enabled: bool
    mappings: list[MappingResponse]


class BarPointResponse(BaseModel):
    timestamp: datetime
    open: str
    high: str
    low: str
    close: str
    volume: str
    currency: str
    source: str


class BarSeriesResponse(BaseModel):
    asset_id: str
    timeframe: str
    adjustment: str
    bars: list[BarPointResponse]


class MinuteImportRequest(BaseModel):
    timezone: str
    broker: str
    csv: str


class MinuteImportResponse(BaseModel):
    timeframe: str
    adjustment: str
    source: str
    bar_count: int
    first: datetime
    last: datetime


class AnalysisPointResponse(BaseModel):
    timestamp: datetime
    close: str | None
    sma_50: str | None
    sma_100: str | None
    sma_200: str | None
    rsi: str | None
    macd: str | None
    macd_signal: str | None
    macd_histogram: str | None
    trend: str | None
    versus_sma_200: str | None


class AnalysisResponse(BaseModel):
    asset_id: str
    timeframe: str
    points: list[AnalysisPointResponse]


class StrategyResponse(BaseModel):
    name: str
    description: str
    parameters: list[str]


class CostFieldsResponse(BaseModel):
    currency: str
    fixed: str
    percent: str
    minimum: str
    maximum: str | None
    free_threshold: str
    spread: str
    slippage: str


class CostProfileResponse(CostFieldsResponse):
    name: str


class MetricsResponse(BaseModel):
    currency: str
    starting: str
    ending: str
    net_profit: str
    net_profit_fraction: str
    realized: str
    fees: str
    trades: int
    wins: int
    losses: int
    win_fraction: str | None
    profit_factor: str | None
    max_drawdown: str
    max_drawdown_fraction: str


class RunSummaryResponse(BaseModel):
    run_id: str
    asset_id: str
    period_start: datetime
    period_end: datetime
    timeframe: str
    strategy_name: str
    strategy_version: str
    strategy_period: int | None
    protection_stop: str | None
    protection_target: str | None
    protection_trail: str | None
    protection_target_quantity: str | None
    execution_policy: str
    source: str
    adjustment: str
    intrabar_resolution: str
    sizing_method: str
    sizing_compounding: bool
    sizing_units: str | None
    sizing_amount: str | None
    sizing_percent: str | None
    sizing_stop: str | None
    sizing_methods: list[str]
    closed_at_end: bool
    metrics: MetricsResponse
    costs: CostFieldsResponse
    csv_summary: str
    csv_journal: str
    csv_equity: str
    created_at: datetime
    strategy_source: str | None = None
    library_strategy_id: str | None = None
    library_version: int | None = None


class JournalRowResponse(BaseModel):
    entry_time: datetime
    entry_price: str
    exit_time: datetime
    exit_price: str
    quantity: str
    exit_role: str
    gross_pnl: str
    fees: str
    net_pnl: str
    currency: str


class EquityRowResponse(BaseModel):
    timestamp: datetime
    equity: str
    drawdown: str
    drawdown_fraction: str


class RunDetailResponse(BaseModel):
    run: RunSummaryResponse
    journal: list[JournalRowResponse]
    equity: list[EquityRowResponse]
    rejections: list[str]


def watchlist_response(
    spark_range: str,
    entries: tuple[WatchlistEntry, ...],
    labels: tuple[UserLabel, ...],
    collections: tuple[Collection, ...],
) -> WatchlistResponse:
    return WatchlistResponse(
        range=spark_range,
        items=[_watchlist_item(entry) for entry in entries],
        labels=[_user_label(label) for label in labels],
        collections=[_collection(collection) for collection in collections],
    )


def _watchlist_item(entry: WatchlistEntry) -> WatchlistItemResponse:
    item = entry.item
    asset = entry.asset
    insights = entry.insights
    return WatchlistItemResponse(
        asset_id=item.asset_id.value,
        symbol=item.symbol,
        name=item.name,
        currency=item.currency.code,
        price=_optional_money(item.price),
        daily_change=_decimal(item.daily_change),
        daily_change_amount=_optional_money(item.daily_change_amount),
        sma_50=_decimal(item.sma_50),
        sma_100=_decimal(item.sma_100),
        sma_200=_decimal(item.sma_200),
        versus_sma_200=_decimal(item.versus_sma_200),
        trend=None if item.trend is None else item.trend.value,
        rsi=_decimal(item.rsi),
        macd=_decimal(item.macd),
        macd_histogram=_decimal(item.macd_histogram),
        as_of=item.as_of,
        asset_type=asset.asset_type.value,
        country=asset.country,
        exchange=asset.exchange,
        sector=asset.sector,
        industry=asset.industry,
        distance_sma_200=_decimal(insights.distance_sma_200),
        performance={
            period.value: _decimal(value)
            for period, value in insights.performance.items()
        },
        labels=[label.value for label in insights.labels],
        spark=None if entry.spark is None else _spark(entry.spark),
        label_ids=list(entry.label_ids),
        collection_ids=list(entry.collection_ids),
    )


def watch_view_response(view: WatchView) -> WatchViewResponse:
    return WatchViewResponse(
        view_id=view.view_id,
        name=view.name,
        grouping=view.grouping,
        range=view.range_key,
        clauses=[
            ClauseResponse(
                field=clause.field.value,
                op=clause.operator.value,
                value=clause.value,
                negated=clause.negated,
                link=clause.link.value,
            )
            for clause in view.clauses
        ],
    )


def user_label_response(label: UserLabel) -> UserLabelResponse:
    return _user_label(label)


def collection_response(collection: Collection) -> CollectionResponse:
    return _collection(collection)


def _user_label(label: UserLabel) -> UserLabelResponse:
    return UserLabelResponse(
        label_id=label.label_id, name=label.name, color=label.color.value
    )


def _collection(collection: Collection) -> CollectionResponse:
    return CollectionResponse(
        collection_id=collection.collection_id, name=collection.name
    )


def _spark(spark: Spark) -> SparkResponse:
    return SparkResponse(
        range=spark.range.value,
        timeframe=spark.timeframe.value,
        start=spark.start,
        end=spark.end,
        change=_decimal(spark.change),
        closes=[format(value, "f") for value in spark.closes],
    )


def asset_response(view: AssetView) -> AssetResponse:
    asset = view.asset
    return AssetResponse(
        asset_id=asset.asset_id.value,
        symbol=asset.symbol,
        name=asset.name,
        asset_type=asset.asset_type.value,
        currency=asset.currency.code,
        active=asset.active,
        isin=asset.isin,
        wkn=asset.wkn,
        country=asset.country,
        exchange=asset.exchange,
        sector=asset.sector,
        industry=asset.industry,
        research_enabled=asset.research_enabled,
        optimization_enabled=asset.optimization_enabled,
        deep_intraday_enabled=asset.deep_intraday_enabled,
        mappings=[
            MappingResponse(
                provider=mapping.provider,
                provider_symbol=mapping.provider_symbol,
                market=mapping.market,
                timeframe=mapping.timeframe.value,
                priority=mapping.priority,
            )
            for mapping in view.mappings
        ],
    )


def minute_import_response(imported: MinuteImport) -> MinuteImportResponse:
    return MinuteImportResponse(
        timeframe="5min",
        adjustment="raw",
        source=imported.source,
        bar_count=imported.bar_count,
        first=imported.first,
        last=imported.last,
    )


def bars_response(series: BarSeriesView) -> BarSeriesResponse:
    return BarSeriesResponse(
        asset_id=series.asset_id.value,
        timeframe=series.timeframe.value,
        adjustment=series.adjustment.value,
        bars=[
            BarPointResponse(
                timestamp=bar.timestamp,
                open=_money(bar.open),
                high=_money(bar.high),
                low=_money(bar.low),
                close=_money(bar.close),
                volume=_quantity(bar.volume),
                currency=bar.close.currency.code,
                source=bar.source,
            )
            for bar in series.bars
        ],
    )


def analysis_response(result: Analysis) -> AnalysisResponse:
    return AnalysisResponse(
        asset_id=result.close.asset_id.value,
        timeframe=result.close.timeframe.value,
        points=[
            AnalysisPointResponse(
                timestamp=point.timestamp,
                close=_decimal(point.value),
                sma_50=_decimal(result.sma_50.points[index].value),
                sma_100=_decimal(result.sma_100.points[index].value),
                sma_200=_decimal(result.sma_200.points[index].value),
                rsi=_decimal(result.rsi.points[index].value),
                macd=_decimal(result.macd.points[index].value),
                macd_signal=_decimal(result.macd_signal.points[index].value),
                macd_histogram=_decimal(result.macd_histogram.points[index].value),
                trend=(
                    None
                    if result.trend[index].state is None
                    else result.trend[index].state.value
                ),
                versus_sma_200=_decimal(result.versus_sma_200[index].value),
            )
            for index, point in enumerate(result.close.points)
        ],
    )


def strategy_response(info: StrategyInfo) -> StrategyResponse:
    return StrategyResponse(
        name=info.name,
        description=info.description,
        parameters=list(info.parameters),
    )


def cost_response(name: str, profile: CostProfile) -> CostProfileResponse:
    return CostProfileResponse(name=name, **_cost_fields(profile))


def _cost_fields(profile: CostProfile) -> dict[str, str | None]:
    return {
        "currency": profile.fixed.currency.code,
        "fixed": _money(profile.fixed),
        "percent": _required_decimal(profile.percent),
        "minimum": _money(profile.minimum),
        "maximum": None if profile.maximum is None else _money(profile.maximum),
        "free_threshold": _money(profile.free_threshold),
        "spread": _required_decimal(profile.spread),
        "slippage": _required_decimal(profile.slippage),
    }


def run_summary_response(summary: RunSummary) -> RunSummaryResponse:
    return RunSummaryResponse(
        run_id=summary.run_id,
        asset_id=summary.asset_id.value,
        period_start=summary.period_start,
        period_end=summary.period_end,
        timeframe=summary.timeframe.value,
        strategy_name=summary.strategy_name,
        strategy_version=summary.strategy_version,
        strategy_period=summary.strategy_period,
        protection_stop=_optional_money(summary.protection_stop),
        protection_target=_optional_money(summary.protection_target),
        protection_trail=_decimal(summary.protection_trail),
        protection_target_quantity=_optional_quantity(
            summary.protection_target_quantity
        ),
        execution_policy=summary.execution_policy,
        source=summary.source,
        adjustment=summary.adjustment.value,
        intrabar_resolution=summary.intrabar_resolution,
        sizing_method=summary.sizing_method.value,
        sizing_compounding=summary.sizing_compounding,
        sizing_units=_optional_quantity(summary.sizing_units),
        sizing_amount=_optional_money(summary.sizing_amount),
        sizing_percent=_decimal(summary.sizing_percent),
        sizing_stop=_optional_money(summary.sizing_stop),
        sizing_methods=list(summary.sizing_methods),
        closed_at_end=summary.closed_at_end,
        metrics=_metrics(summary.metrics),
        costs=CostFieldsResponse(**_cost_fields(summary.costs)),
        csv_summary=summary.csv_summary,
        csv_journal=summary.csv_journal,
        csv_equity=summary.csv_equity,
        created_at=summary.created_at,
        strategy_source=summary.strategy_source,
        library_strategy_id=summary.library_strategy_id,
        library_version=summary.library_version,
    )


def run_detail_response(stored: StoredRun) -> RunDetailResponse:
    currency = stored.summary.metrics.currency.code
    return RunDetailResponse(
        run=run_summary_response(stored.summary),
        journal=[_journal_row(entry, currency) for entry in stored.journal],
        equity=[_equity_row(point) for point in stored.equity],
        rejections=list(stored.rejections),
    )


def _metrics(metrics: TradeMetrics) -> MetricsResponse:
    return MetricsResponse(
        currency=metrics.currency.code,
        starting=_money(metrics.starting),
        ending=_money(metrics.ending),
        net_profit=_money(metrics.net_profit),
        net_profit_fraction=_required_decimal(metrics.net_profit_fraction),
        realized=_money(metrics.realized),
        fees=_money(metrics.fees),
        trades=metrics.trades,
        wins=metrics.wins,
        losses=metrics.losses,
        win_fraction=_decimal(metrics.win_fraction),
        profit_factor=_decimal(metrics.profit_factor),
        max_drawdown=_money(metrics.max_drawdown),
        max_drawdown_fraction=_required_decimal(metrics.max_drawdown_fraction),
    )


def _journal_row(entry: JournalEntry, currency: str) -> JournalRowResponse:
    return JournalRowResponse(
        entry_time=entry.entry_time,
        entry_price=_money(entry.entry_price),
        exit_time=entry.exit_time,
        exit_price=_money(entry.exit_price),
        quantity=_quantity(entry.quantity),
        exit_role=entry.exit_role.value,
        gross_pnl=_money(entry.gross_pnl),
        fees=_money(entry.fees),
        net_pnl=_money(entry.net_pnl),
        currency=currency,
    )


def _equity_row(point: EquityPoint) -> EquityRowResponse:
    return EquityRowResponse(
        timestamp=point.timestamp,
        equity=_money(point.equity),
        drawdown=_money(point.drawdown),
        drawdown_fraction=_required_decimal(point.drawdown_fraction),
    )


def _money(value: Money) -> str:
    return format(value.amount, "f")


def _optional_money(value: Money | None) -> str | None:
    if value is None:
        return None
    return _money(value)


def _quantity(value: Quantity) -> str:
    return format(value.amount, "f")


def _optional_quantity(value: Quantity | None) -> str | None:
    if value is None:
        return None
    return _quantity(value)


def _decimal(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value, "f")


def _required_decimal(value: Decimal) -> str:
    return format(value, "f")


def _score_text(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.0001")), "f")


class RateRequest(BaseModel):
    """One undated euro rate. EUR itself cannot be changed."""

    model_config = ConfigDict(extra="forbid")

    currency: str
    eur_per_unit: str


class TradeRequest(BaseModel):
    """One manual buy or sell. The price uses the asset currency."""

    model_config = ConfigDict(extra="forbid")

    asset_id: str
    side: Literal["buy", "sell"]
    quantity: str
    price: str
    fee: str = "0"


class RateResponse(BaseModel):
    currency: str
    eur_per_unit: str


class PositionResponse(BaseModel):
    asset_id: str
    symbol: str
    name: str
    currency: str
    quantity: str
    average: str
    last: str | None
    value: str | None
    value_eur: str | None
    unrealized_eur: str | None


class ManualTradeResponse(BaseModel):
    trade_id: str
    asset_id: str
    side: str
    quantity: str
    price: str
    currency: str
    fee: str
    rate: str
    cash_after: str
    realized: str
    traded_at: datetime


class AccountResponse(BaseModel):
    name: str
    cash: str
    total_eur: str | None
    positions: list[PositionResponse]
    trades: list[ManualTradeResponse]
    rates: list[RateResponse]


def rate_response(view: RateView) -> RateResponse:
    return RateResponse(
        currency=view.currency,
        eur_per_unit=_required_decimal(view.eur_per_unit),
    )


def account_response(view: BookView) -> AccountResponse:
    return AccountResponse(
        name=view.name,
        cash=_money(view.cash),
        total_eur=_optional_money(view.total_eur),
        positions=[_position(item) for item in view.positions],
        trades=[_manual_trade(item) for item in view.trades],
        rates=[rate_response(item) for item in view.rates],
    )


def _position(item: PositionView) -> PositionResponse:
    return PositionResponse(
        asset_id=item.asset.asset_id.value,
        symbol=item.asset.symbol,
        name=item.asset.name,
        currency=item.asset.currency.code,
        quantity=_quantity(item.quantity),
        average=_money(item.average),
        last=_optional_money(item.last),
        value=_optional_money(item.value),
        value_eur=_optional_money(item.value_eur),
        unrealized_eur=_optional_money(item.unrealized_eur),
    )


def _manual_trade(item: BookTrade) -> ManualTradeResponse:
    return ManualTradeResponse(
        trade_id=item.trade_id,
        asset_id=item.asset_id.value,
        side=item.side.value,
        quantity=_quantity(item.quantity),
        price=_money(item.price),
        currency=item.price.currency.code,
        fee=_money(item.fee),
        rate=_required_decimal(item.rate),
        cash_after=_money(item.cash_after),
        realized=_money(item.realized),
        traded_at=item.traded_at,
    )


class AlertConditionRequest(BaseModel):
    """One price or indicator comparison."""

    model_config = ConfigDict(extra="forbid")

    left: str
    operator: str
    right_value: str | None = None
    right_field: str | None = None

    def to_input(self) -> ConditionInput:
        return ConditionInput(
            self.left, self.operator, self.right_value, self.right_field
        )


class AlertRuleRequest(BaseModel):
    """A named rule joined with AND or OR."""

    model_config = ConfigDict(extra="forbid")

    name: str
    asset_id: str
    combiner: Literal["and", "or"]
    conditions: list[AlertConditionRequest] = Field(min_length=1)


class AlertConditionResponse(BaseModel):
    left: str
    operator: str
    right_value: str | None
    right_field: str | None


class AlertRuleResponse(BaseModel):
    rule_id: str
    name: str
    asset_id: str
    combiner: str
    enabled: bool
    conditions: list[AlertConditionResponse]


class AlertEventResponse(BaseModel):
    event_id: str
    rule_id: str
    asset_id: str
    bar_time: datetime


class AlertsResponse(BaseModel):
    rules: list[AlertRuleResponse]
    events: list[AlertEventResponse]


def alerts_response(snapshot: AlertSnapshot) -> AlertsResponse:
    return AlertsResponse(
        rules=[alert_rule_response(rule) for rule in snapshot.rules],
        events=[alert_event_response(event) for event in snapshot.events],
    )


def alert_rule_response(rule: AlertRule) -> AlertRuleResponse:
    return AlertRuleResponse(
        rule_id=rule.rule_id,
        name=rule.name,
        asset_id=rule.asset_id.value,
        combiner=rule.combiner.value,
        enabled=rule.enabled,
        conditions=[_alert_condition(item) for item in rule.conditions],
    )


def alert_event_response(event: AlertEvent) -> AlertEventResponse:
    return AlertEventResponse(
        event_id=event.event_id,
        rule_id=event.rule_id,
        asset_id=event.asset_id.value,
        bar_time=event.bar_time,
    )


def _alert_condition(condition: Condition) -> AlertConditionResponse:
    if isinstance(condition.right, str):
        return AlertConditionResponse(
            left=condition.left,
            operator=condition.operator.value,
            right_value=None,
            right_field=condition.right,
        )
    return AlertConditionResponse(
        left=condition.left,
        operator=condition.operator.value,
        right_value=format(condition.right, "f"),
        right_field=None,
    )


class DashboardAssetResponse(BaseModel):
    asset_id: str
    symbol: str
    name: str
    currency: str


class DashboardRunResponse(BaseModel):
    run_id: str
    symbol: str
    strategy_name: str
    net_profit: str
    currency: str
    created_at: datetime


class DashboardEventResponse(BaseModel):
    event_id: str
    rule_name: str
    symbol: str
    bar_time: datetime


class DashboardResponse(BaseModel):
    asset_count: int
    portfolio_cash: str
    paper_cash: str
    relevant: list[DashboardAssetResponse]
    runs: list[DashboardRunResponse]
    events: list[DashboardEventResponse]


class ProviderStatusResponse(BaseModel):
    name: str
    configured: bool
    mappings: int


class UpdateStatusResponse(BaseModel):
    asset_id: str
    timeframe: str
    status: str
    bar_count: int
    error: str
    updated_at: datetime


class SettingsResponse(BaseModel):
    providers: list[ProviderStatusResponse]
    updates: list[UpdateStatusResponse]
    updated: int
    failed: int
    skipped: int
    last_update: datetime | None


class UpdateReportResponse(BaseModel):
    updated: int
    failed: int
    skipped: int
    failures: list[UpdateStatusResponse]


class HealthCheckResponse(BaseModel):
    name: str
    status: str
    detail: str


class SeriesHealthResponse(BaseModel):
    asset_id: str
    symbol: str
    timeframe: str
    status: str
    first: datetime | None
    last: datetime | None
    bar_count: int
    checks: list[HealthCheckResponse]


def dashboard_response(view: Overview) -> DashboardResponse:
    return DashboardResponse(
        asset_count=view.asset_count,
        portfolio_cash=_money(view.portfolio_cash),
        paper_cash=_money(view.paper_cash),
        relevant=[
            DashboardAssetResponse(
                asset_id=asset.asset_id.value,
                symbol=asset.symbol,
                name=asset.name,
                currency=asset.currency.code,
            )
            for asset in view.relevant
        ],
        runs=[
            DashboardRunResponse(
                run_id=item.run_id,
                symbol=item.symbol,
                strategy_name=item.strategy_name,
                net_profit=_money(item.net_profit),
                currency=item.net_profit.currency.code,
                created_at=item.created_at,
            )
            for item in view.runs
        ],
        events=[
            DashboardEventResponse(
                event_id=item.event_id,
                rule_name=item.rule_name,
                symbol=item.symbol,
                bar_time=item.bar_time,
            )
            for item in view.events
        ],
    )


def settings_response(view: SettingsView) -> SettingsResponse:
    return SettingsResponse(
        providers=[
            ProviderStatusResponse(
                name=item.name,
                configured=item.configured,
                mappings=item.mappings,
            )
            for item in view.providers
        ],
        updates=[_update_status(item) for item in view.updates],
        updated=view.updated,
        failed=view.failed,
        skipped=view.skipped,
        last_update=view.last_update,
    )


def update_report_response(report: UpdateReport) -> UpdateReportResponse:
    return UpdateReportResponse(
        updated=report.updated,
        failed=report.failed,
        skipped=report.skipped,
        failures=[_update_status(item) for item in report.failures],
    )


def series_health_response(row: SeriesHealth) -> SeriesHealthResponse:
    return SeriesHealthResponse(
        asset_id=row.asset_id.value,
        symbol=row.symbol,
        timeframe=row.timeframe.value,
        status=row.status,
        first=row.first,
        last=row.last,
        bar_count=row.bar_count,
        checks=[
            HealthCheckResponse(name=item.name, status=item.status, detail=item.detail)
            for item in row.checks
        ],
    )


def _update_status(item: SeriesUpdate) -> UpdateStatusResponse:
    return UpdateStatusResponse(
        asset_id=item.asset_id.value,
        timeframe=item.timeframe.value,
        status=item.status,
        bar_count=item.bar_count,
        error=item.error,
        updated_at=item.updated_at,
    )
