"""Local REST API.

The process binds to loopback. There is no login because V1 is one user on
one machine.
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.dto import (
    AccountResponse,
    AlertEventResponse,
    AlertRuleRequest,
    AlertRuleResponse,
    AlertsResponse,
    AnalysisResponse,
    AssetResponse,
    BacktestRequest,
    BarSeriesResponse,
    BuilderCheckRequest,
    BuilderCheckResponse,
    CloneRequest,
    CollectionMembershipRequest,
    CollectionMembershipResponse,
    CollectionResponse,
    CollectionWriteRequest,
    CostProfileResponse,
    DashboardResponse,
    ExperimentBody,
    ExperimentResponse,
    ExperimentText,
    GridPreviewResponse,
    GridRequest,
    HealthResponse,
    JobResponse,
    LabelMembershipRequest,
    LabelMembershipResponse,
    LabelWriteRequest,
    LibraryResponse,
    LibraryStrategyResponse,
    MinuteImportRequest,
    MinuteImportResponse,
    NewStrategyRequest,
    NewVersionRequest,
    PointResponse,
    RateRequest,
    RateResponse,
    RunDetailResponse,
    RunSummaryResponse,
    SeriesHealthResponse,
    SettingsResponse,
    StrategyResponse,
    TaxonomyRequest,
    TradeRequest,
    UpdateReportResponse,
    UserLabelResponse,
    WatchlistResponse,
    account_response,
    alert_event_response,
    alert_rule_response,
    alerts_response,
    analysis_response,
    asset_response,
    bars_response,
    builder_check_response,
    collection_response,
    cost_response,
    dashboard_response,
    experiment_response,
    grid_preview_response,
    job_response,
    library_response,
    library_strategy_response,
    minute_import_response,
    point_response,
    rate_response,
    run_detail_response,
    run_summary_response,
    series_health_response,
    settings_response,
    strategy_response,
    update_report_response,
    user_label_response,
    watchlist_response,
)
from app.application import builder
from app.application.alerts import AlertBook
from app.application.data_health import DataHealth
from app.application.errors import InvalidRequest, NotFound
from app.application.experiments import Experiments
from app.application.library import Library
from app.application.manual import ManualBooks
from app.application.minute_import import MinuteImports
from app.application.optimizer import GridRunner, Optimizer, default_workers
from app.application.overview import Workspace
from app.application.research import Research
from app.infrastructure.config import load_env_file
from app.infrastructure.logging import configure_logging
from app.infrastructure.storage import open_storage
from app.infrastructure.storage.store import Storage

_LOCAL_ORIGINS = (
    "http://127.0.0.1:5173",
    "http://localhost:5173",
)
_LOG = logging.getLogger("app.api")


def create_app(storage: Storage, optimizer_workers: int | None = None) -> FastAPI:
    """Serve the research use cases from an open storage root.

    Optimizer jobs left unfinished by an earlier process are marked failed.
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        _LOG.info("api ready")
        yield
        app.state.optimizer.close()
        app.state.storage.close()

    app = FastAPI(title="Trading Research Platform", lifespan=lifespan)
    app.state.storage = storage
    storage.optimizations.interrupt_unfinished(datetime.now(timezone.utc))
    workers = default_workers() if optimizer_workers is None else optimizer_workers
    app.state.optimizer = GridRunner(storage.root, workers)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(_LOCAL_ORIGINS),
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["*"],
    )

    app.add_middleware(_OneDatabaseUser)
    app.add_exception_handler(NotFound, _not_found)
    app.add_exception_handler(InvalidRequest, _invalid)
    app.add_exception_handler(RequestValidationError, _validation)
    app.add_exception_handler(Exception, _unexpected)
    app.include_router(_router())
    return app


def create_default_app() -> FastAPI:
    """Open the repository ``data`` directory, or ``TRP_DATA_DIR`` when set."""
    repo = Path(__file__).resolve().parents[3]
    load_env_file(repo / ".env")
    override = os.environ.get("TRP_DATA_DIR", "").strip()
    root = Path(override) if override else repo / "data"
    return create_app(open_storage(root))


def _router() -> APIRouter:
    router = APIRouter()

    @router.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @router.get("/watchlist", response_model=WatchlistResponse)
    def get_watchlist(
        spark_range: str = Query(default="1m", alias="range"),
        research: Research = Depends(_research),
    ) -> WatchlistResponse:
        return watchlist_response(
            spark_range,
            research.watchlist_board(spark_range),
            research.labels(),
            research.collections(),
        )

    @router.put("/assets/{asset_id}/taxonomy", response_model=AssetResponse)
    def put_taxonomy(
        asset_id: str,
        body: TaxonomyRequest,
        research: Research = Depends(_research),
    ) -> AssetResponse:
        return asset_response(research.update_taxonomy(asset_id, body.to_input()))

    @router.post("/watch-labels", response_model=UserLabelResponse)
    def post_label(
        body: LabelWriteRequest, research: Research = Depends(_research)
    ) -> UserLabelResponse:
        return user_label_response(research.create_label(body.name, body.color))

    @router.put("/watch-labels/{label_id}", response_model=UserLabelResponse)
    def put_label(
        label_id: str, body: LabelWriteRequest, research: Research = Depends(_research)
    ) -> UserLabelResponse:
        return user_label_response(
            research.update_label(label_id, body.name, body.color)
        )

    @router.delete("/watch-labels/{label_id}", response_model=UserLabelResponse)
    def remove_label(
        label_id: str, research: Research = Depends(_research)
    ) -> UserLabelResponse:
        return user_label_response(research.delete_label(label_id))

    @router.put("/assets/{asset_id}/labels", response_model=LabelMembershipResponse)
    def put_labels(
        asset_id: str,
        body: LabelMembershipRequest,
        research: Research = Depends(_research),
    ) -> LabelMembershipResponse:
        return LabelMembershipResponse(
            label_ids=list(research.set_labels(asset_id, body.label_ids))
        )

    @router.post("/collections", response_model=CollectionResponse)
    def post_collection(
        body: CollectionWriteRequest, research: Research = Depends(_research)
    ) -> CollectionResponse:
        return collection_response(research.create_collection(body.name))

    @router.put("/collections/{collection_id}", response_model=CollectionResponse)
    def put_collection(
        collection_id: str,
        body: CollectionWriteRequest,
        research: Research = Depends(_research),
    ) -> CollectionResponse:
        return collection_response(research.update_collection(collection_id, body.name))

    @router.delete("/collections/{collection_id}", response_model=CollectionResponse)
    def remove_collection(
        collection_id: str, research: Research = Depends(_research)
    ) -> CollectionResponse:
        return collection_response(research.delete_collection(collection_id))

    @router.put(
        "/assets/{asset_id}/collections",
        response_model=CollectionMembershipResponse,
    )
    def put_collections(
        asset_id: str,
        body: CollectionMembershipRequest,
        research: Research = Depends(_research),
    ) -> CollectionMembershipResponse:
        return CollectionMembershipResponse(
            collection_ids=list(research.set_collections(asset_id, body.collection_ids))
        )

    @router.get("/assets", response_model=list[AssetResponse])
    def list_assets(
        research_only: bool = Query(default=False, alias="research"),
        research: Research = Depends(_research),
    ) -> list[AssetResponse]:
        return [
            asset_response(view)
            for view in research.list_assets(research_only=research_only)
        ]

    @router.get("/assets/{asset_id}", response_model=AssetResponse)
    def get_asset(
        asset_id: str, research: Research = Depends(_research)
    ) -> AssetResponse:
        return asset_response(research.get_asset(asset_id))

    @router.get("/assets/{asset_id}/bars", response_model=BarSeriesResponse)
    def get_bars(
        asset_id: str,
        timeframe: str = "1day",
        start: datetime | None = None,
        end: datetime | None = None,
        research: Research = Depends(_research),
    ) -> BarSeriesResponse:
        return bars_response(research.read_bars(asset_id, timeframe, start, end))

    @router.post(
        "/assets/{asset_id}/bars/import",
        response_model=MinuteImportResponse,
    )
    def import_minute_bars(
        asset_id: str,
        body: MinuteImportRequest,
        importer: MinuteImports = Depends(_minute_imports),
    ) -> MinuteImportResponse:
        return minute_import_response(
            importer.import_csv(asset_id, body.timezone, body.broker, body.csv)
        )

    @router.get("/assets/{asset_id}/analysis", response_model=AnalysisResponse)
    def get_analysis(
        asset_id: str,
        timeframe: str = "1day",
        start: datetime | None = None,
        end: datetime | None = None,
        research: Research = Depends(_research),
    ) -> AnalysisResponse:
        return analysis_response(research.analyze(asset_id, timeframe, start, end))

    @router.get("/strategies", response_model=list[StrategyResponse])
    def list_strategies(
        research: Research = Depends(_research),
    ) -> list[StrategyResponse]:
        return [strategy_response(info) for info in research.strategies()]

    @router.get("/builder/catalog")
    def builder_catalog() -> dict[str, Any]:
        return builder.catalog()

    @router.get("/library", response_model=LibraryResponse)
    def list_library(
        archived: bool = False, library: Library = Depends(_library)
    ) -> LibraryResponse:
        return library_response(library.overview(archived=archived))

    @router.post("/library", response_model=LibraryStrategyResponse)
    def create_library_strategy(
        body: NewStrategyRequest, library: Library = Depends(_library)
    ) -> LibraryStrategyResponse:
        parameters = tuple(p.to_input() for p in body.parameters)
        created = library.create(body.name, body.program, parameters, body.notes)
        return library_strategy_response(created)

    @router.post("/library/examples")
    def add_library_examples(library: Library = Depends(_library)) -> dict[str, Any]:
        return {"created": list(library.add_examples())}

    @router.get("/library/{strategy_id}", response_model=LibraryStrategyResponse)
    def get_library_strategy(
        strategy_id: str, library: Library = Depends(_library)
    ) -> LibraryStrategyResponse:
        return library_strategy_response(library.get(strategy_id))

    @router.post(
        "/library/{strategy_id}/versions", response_model=LibraryStrategyResponse
    )
    def add_library_version(
        strategy_id: str, body: NewVersionRequest, library: Library = Depends(_library)
    ) -> LibraryStrategyResponse:
        parameters = tuple(p.to_input() for p in body.parameters)
        saved = library.add_version(strategy_id, body.program, parameters, body.notes)
        return library_strategy_response(saved)

    @router.post("/library/{strategy_id}/clone", response_model=LibraryStrategyResponse)
    def clone_library_strategy(
        strategy_id: str, body: CloneRequest, library: Library = Depends(_library)
    ) -> LibraryStrategyResponse:
        cloned = library.clone(strategy_id, body.version, body.name)
        return library_strategy_response(cloned)

    @router.post(
        "/library/{strategy_id}/archive", response_model=LibraryStrategyResponse
    )
    def archive_library_strategy(
        strategy_id: str, library: Library = Depends(_library)
    ) -> LibraryStrategyResponse:
        return library_strategy_response(library.set_archived(strategy_id, True))

    @router.post(
        "/library/{strategy_id}/restore", response_model=LibraryStrategyResponse
    )
    def restore_library_strategy(
        strategy_id: str, library: Library = Depends(_library)
    ) -> LibraryStrategyResponse:
        return library_strategy_response(library.set_archived(strategy_id, False))

    @router.post("/builder/check", response_model=BuilderCheckResponse)
    def builder_check(body: BuilderCheckRequest) -> BuilderCheckResponse:
        parameters = tuple(p.to_input() for p in body.parameters)
        return builder_check_response(builder.check(body.program, parameters))

    @router.get("/cost-profiles", response_model=list[CostProfileResponse])
    def list_cost_profiles(
        currency: str = Query(min_length=3, max_length=3),
        research: Research = Depends(_research),
    ) -> list[CostProfileResponse]:
        return [
            cost_response(name, profile)
            for name, profile in research.cost_profiles(currency)
        ]

    @router.post("/backtests", response_model=RunDetailResponse)
    def create_backtest(
        body: BacktestRequest,
        research: Research = Depends(_research),
    ) -> RunDetailResponse:
        return run_detail_response(research.run_backtest(body.to_input()))

    @router.get("/backtests", response_model=list[RunSummaryResponse])
    def list_backtests(
        research: Research = Depends(_research),
    ) -> list[RunSummaryResponse]:
        return [run_summary_response(summary) for summary in research.list_runs()]

    @router.get("/backtests/{run_id}", response_model=RunDetailResponse)
    def get_backtest(
        run_id: str, research: Research = Depends(_research)
    ) -> RunDetailResponse:
        return run_detail_response(research.get_run(run_id))

    @router.get("/backtests/{run_id}/csv/{kind}")
    def download_backtest_csv(
        run_id: str, kind: str, research: Research = Depends(_research)
    ) -> FileResponse:
        path = research.csv_file(run_id, kind)
        return FileResponse(path, media_type="text/csv", filename=path.name)

    @router.post("/optimizations/check", response_model=GridPreviewResponse)
    def check_optimization(
        body: GridRequest, optimizer: Optimizer = Depends(_optimizer)
    ) -> GridPreviewResponse:
        return grid_preview_response(optimizer.check(body.to_input()))

    @router.post("/optimizations", response_model=JobResponse)
    def start_optimization(
        body: GridRequest, optimizer: Optimizer = Depends(_optimizer)
    ) -> JobResponse:
        return job_response(optimizer.start(body.to_input()))

    @router.get("/optimizations", response_model=list[JobResponse])
    def list_optimizations(
        optimizer: Optimizer = Depends(_optimizer),
    ) -> list[JobResponse]:
        return [job_response(view) for view in optimizer.jobs()]

    @router.get("/optimizations/{job_id}", response_model=JobResponse)
    def get_optimization(
        job_id: str, optimizer: Optimizer = Depends(_optimizer)
    ) -> JobResponse:
        return job_response(optimizer.job(job_id))

    @router.get(
        "/optimizations/{job_id}/candidates",
        response_model=list[PointResponse],
    )
    def list_candidates(
        job_id: str, optimizer: Optimizer = Depends(_optimizer)
    ) -> list[PointResponse]:
        return [point_response(point) for point in optimizer.points(job_id)]

    @router.post("/optimizations/{job_id}/holdout", response_model=JobResponse)
    def open_holdout(
        job_id: str, optimizer: Optimizer = Depends(_optimizer)
    ) -> JobResponse:
        return job_response(optimizer.holdout(job_id))

    @router.post("/optimizations/{job_id}/walk-forward", response_model=JobResponse)
    def open_walk_forward(
        job_id: str, optimizer: Optimizer = Depends(_optimizer)
    ) -> JobResponse:
        return job_response(optimizer.walk_forward(job_id))

    @router.post("/optimizations/{job_id}/monte-carlo", response_model=JobResponse)
    def open_monte_carlo(
        job_id: str, optimizer: Optimizer = Depends(_optimizer)
    ) -> JobResponse:
        return job_response(optimizer.monte_carlo(job_id))

    @router.post("/optimizations/{job_id}/edge", response_model=JobResponse)
    def open_edge(
        job_id: str, optimizer: Optimizer = Depends(_optimizer)
    ) -> JobResponse:
        return job_response(optimizer.edge_test(job_id))

    @router.get("/experiments", response_model=list[ExperimentResponse])
    def list_experiments(
        experiments: Experiments = Depends(_experiments),
    ) -> list[ExperimentResponse]:
        return [experiment_response(item) for item in experiments.list()]

    @router.post("/experiments", response_model=ExperimentResponse)
    def save_experiment(
        body: ExperimentBody, experiments: Experiments = Depends(_experiments)
    ) -> ExperimentResponse:
        return experiment_response(
            experiments.save(body.job_id, body.name, body.notes, body.tags)
        )

    @router.get("/experiments/{experiment_id}", response_model=ExperimentResponse)
    def get_experiment(
        experiment_id: str, experiments: Experiments = Depends(_experiments)
    ) -> ExperimentResponse:
        return experiment_response(experiments.get(experiment_id))

    @router.post("/experiments/{experiment_id}", response_model=ExperimentResponse)
    def update_experiment(
        experiment_id: str,
        body: ExperimentText,
        experiments: Experiments = Depends(_experiments),
    ) -> ExperimentResponse:
        return experiment_response(
            experiments.update(experiment_id, body.name, body.notes, body.tags)
        )

    @router.post(
        "/optimizations/{job_id}/candidates/{candidate}/backtest",
        response_model=RunDetailResponse,
    )
    def backtest_candidate(
        job_id: str, candidate: int, optimizer: Optimizer = Depends(_optimizer)
    ) -> RunDetailResponse:
        return run_detail_response(optimizer.backtest(job_id, candidate))

    @router.get("/fx-rates", response_model=list[RateResponse])
    def list_fx_rates(books: ManualBooks = Depends(_books)) -> list[RateResponse]:
        return [rate_response(item) for item in books.rates()]

    @router.post("/fx-rates", response_model=list[RateResponse])
    def save_fx_rate(
        body: RateRequest, books: ManualBooks = Depends(_books)
    ) -> list[RateResponse]:
        return [
            rate_response(item)
            for item in books.set_rate(body.currency, body.eur_per_unit)
        ]

    @router.get("/accounts/{name}", response_model=AccountResponse)
    def get_account(name: str, books: ManualBooks = Depends(_books)) -> AccountResponse:
        return account_response(books.view(name))

    @router.post("/accounts/{name}/trades", response_model=AccountResponse)
    def create_trade(
        name: str, body: TradeRequest, books: ManualBooks = Depends(_books)
    ) -> AccountResponse:
        return account_response(
            books.trade(
                name, body.asset_id, body.side, body.quantity, body.price, body.fee
            )
        )

    @router.get("/alerts", response_model=AlertsResponse)
    def list_alerts(alerts: AlertBook = Depends(_alerts)) -> AlertsResponse:
        return alerts_response(alerts.snapshot())

    @router.post("/alerts/rules", response_model=AlertRuleResponse)
    def create_alert(
        body: AlertRuleRequest, alerts: AlertBook = Depends(_alerts)
    ) -> AlertRuleResponse:
        rule = alerts.create(
            body.name,
            body.asset_id,
            body.combiner,
            tuple(item.to_input() for item in body.conditions),
        )
        return alert_rule_response(rule)

    @router.post("/alerts/rules/{rule_id}/toggle", response_model=AlertRuleResponse)
    def toggle_alert(
        rule_id: str, alerts: AlertBook = Depends(_alerts)
    ) -> AlertRuleResponse:
        return alert_rule_response(alerts.toggle(rule_id))

    @router.post("/alerts/evaluate", response_model=list[AlertEventResponse])
    def evaluate_alerts(
        alerts: AlertBook = Depends(_alerts),
    ) -> list[AlertEventResponse]:
        return [alert_event_response(event) for event in alerts.evaluate()]

    @router.get("/dashboard", response_model=DashboardResponse)
    def get_dashboard(workspace: Workspace = Depends(_workspace)) -> DashboardResponse:
        return dashboard_response(workspace.overview())

    @router.get("/data-health", response_model=list[SeriesHealthResponse])
    def get_data_health(
        health: DataHealth = Depends(_data_health),
    ) -> list[SeriesHealthResponse]:
        return [series_health_response(row) for row in health.report()]

    @router.get("/settings", response_model=SettingsResponse)
    def get_settings(workspace: Workspace = Depends(_workspace)) -> SettingsResponse:
        return settings_response(workspace.settings())

    @router.post("/data-update", response_model=UpdateReportResponse)
    def run_data_update(
        workspace: Workspace = Depends(_workspace),
    ) -> UpdateReportResponse:
        return update_report_response(workspace.update())

    return router


class _OneDatabaseUser:
    """Run one HTTP request at a time.

    The storage connection is shared. An asyncio lock keeps the event loop
    free while a synchronous route uses that connection on a worker thread.
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app
        self._lock = asyncio.Lock()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        async with self._lock:
            await self._app(scope, receive, send)


def _data_health(request: Request) -> DataHealth:
    return DataHealth(request.app.state.storage)


def _research(request: Request) -> Research:
    return Research(request.app.state.storage)


def _minute_imports(request: Request) -> MinuteImports:
    return MinuteImports(request.app.state.storage)


def _library(request: Request) -> Library:
    return Library(request.app.state.storage)


def _optimizer(request: Request) -> Optimizer:
    return Optimizer(request.app.state.storage, request.app.state.optimizer)


def _experiments(request: Request) -> Experiments:
    return Experiments(request.app.state.storage)


def _books(request: Request) -> ManualBooks:
    return ManualBooks(request.app.state.storage)


def _alerts(request: Request) -> AlertBook:
    return AlertBook(request.app.state.storage)


def _workspace(request: Request) -> Workspace:
    return Workspace(request.app.state.storage)


def _not_found(request: Request, exc: Exception) -> JSONResponse:
    _LOG.info(
        "not found method=%s path=%s detail=%s", request.method, request.url.path, exc
    )
    return JSONResponse(status_code=404, content={"detail": str(exc)})


def _invalid(request: Request, exc: Exception) -> JSONResponse:
    _LOG.warning(
        "rejected method=%s path=%s detail=%s", request.method, request.url.path, exc
    )
    return JSONResponse(status_code=422, content={"detail": str(exc)})


def _validation(request: Request, exc: Exception) -> JSONResponse:
    detail = _validation_detail(exc)
    _LOG.warning(
        "rejected method=%s path=%s detail=%s", request.method, request.url.path, detail
    )
    return JSONResponse(status_code=422, content={"detail": detail})


def _unexpected(request: Request, exc: Exception) -> JSONResponse:
    _LOG.error(
        "request failed method=%s path=%s",
        request.method,
        request.url.path,
        exc_info=exc,
    )
    return JSONResponse(status_code=500, content={"detail": "Interner Fehler."})


def _validation_detail(exc: Exception) -> str:
    errors = getattr(exc, "errors", None)
    if not callable(errors):
        return "Die Anfrage ist ungültig."
    parts: list[str] = []
    for error in errors():
        location = ".".join(
            str(item) for item in error.get("loc", ()) if item != "body"
        )
        message = str(error.get("msg", "invalid"))
        parts.append(f"{location}: {message}" if location else message)
    if not parts:
        return "Die Anfrage ist ungültig."
    return "; ".join(parts)
