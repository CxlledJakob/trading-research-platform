"""Use cases for the local research API.

The API lists stored assets and bars, calculates the V1 indicator set, builds
the daily watchlist, and runs a registered strategy. A finished run is stored
in SQLite and written to the three CSV files.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.application.builder import (
    BUILDER,
    BuiltProgram,
    ParameterInput,
    builder_sizer,
)
from app.application.builder import build as build_program
from app.application.errors import InvalidRequest, NotFound
from app.application.library import Library
from app.application.strategies import (
    BuiltStrategy,
    CostInput,
    SizingInput,
    StrategyInfo,
    StrategyInput,
    build_sizing,
    build_strategy,
    strategy_infos,
)
from app.application.watchlist_cache import (
    cache_key,
    cache_path,
    dump_insights,
    dump_intraday,
    dump_row,
    fresh,
    load_cache,
    load_insights,
    load_intraday,
    load_row,
    save_cache,
)
from app.domain.analysis.engine import Analysis
from app.domain.analysis.engine import analyze as analyze_bars
from app.domain.assets.asset import Asset
from app.domain.assets.mapping import SymbolMapping
from app.domain.backtesting.engine import run_backtest
from app.domain.decimals import to_decimal
from app.domain.execution.costs import (
    CostProfile,
    ing,
    trade_republic,
    zero_costs,
)
from app.domain.ids import AssetId
from app.domain.market_data.bar import (
    Adjustment,
    Bar,
    Timeframe,
    series_adjustment,
)
from app.domain.market_data.time import to_utc
from app.domain.money import Currency, Money
from app.domain.performance import build_report, write_csvs
from app.domain.portfolio.sizer import Sizer
from app.domain.portfolio.sizing import Sizing
from app.domain.strategy.api import Strategy
from app.domain.watchlist import Watchlist, WatchlistItem, watchlist_closes
from app.domain.watchlist.insights import (
    Insights,
    Spark,
    SparkRange,
    watchlist_insights,
)
from app.domain.watchlist.insights import spark as spark_line
from app.domain.watchlist.marks import (
    Collection,
    LabelColor,
    UserLabel,
    mark_name,
    new_mark_id,
)
from app.domain.watchlist.query import (
    Clause,
    FilterField,
    WatchFacts,
    matches,
    parse_clauses,
)
from app.infrastructure.storage.watch_views import StoredView
from app.infrastructure.storage.errors import StorageError
from app.infrastructure.storage.runs import RunSummary, StoredRun
from app.infrastructure.storage.store import Storage

_GROUPINGS = frozenset({"type", "exchange", "country", "sector"})

_PRESETS = {
    "zero": zero_costs,
    "trade_republic": trade_republic,
    "ing": ing,
}


@dataclass(frozen=True, slots=True)
class AssetView:
    """One asset and the provider symbols stored for it."""

    asset: Asset
    mappings: tuple[SymbolMapping, ...]


@dataclass(frozen=True, slots=True)
class WatchlistEntry:
    """One watchlist tile: the asset, its V1 row, and the WP22 figures."""

    asset: Asset
    item: WatchlistItem
    insights: Insights
    spark: Spark | None
    label_ids: tuple[str, ...] = ()
    collection_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ClauseInput:
    """One filter row as the API received it."""

    field: str
    op: str
    value: str
    negated: bool
    link: str


@dataclass(frozen=True, slots=True)
class WatchView:
    """A saved filter plus the grouping and sparkline range it opens with."""

    view_id: str
    name: str
    grouping: str
    range_key: str
    clauses: tuple[Clause, ...]


@dataclass(frozen=True, slots=True)
class TaxonomyInput:
    """Edited classification of one asset. Blank or missing clears a field."""

    country: str | None = None
    exchange: str | None = None
    sector: str | None = None
    industry: str | None = None


@dataclass(frozen=True, slots=True)
class BarSeriesView:
    """Stored bars for one asset and one timeframe."""

    asset_id: AssetId
    timeframe: Timeframe
    adjustment: Adjustment
    bars: tuple[Bar, ...]


@dataclass(frozen=True, slots=True)
class BacktestInput:
    """A request to run one registered strategy on stored daily bars.

    A builder run carries its program as IR JSON and its parameter
    definitions, or names a saved library version instead; the sizing then
    has no stop. Parameter values replace the defaults of a builder run.
    """

    asset_id: str
    strategy: str
    parameters: StrategyInput
    sizing: SizingInput
    costs: CostInput
    start: datetime | None
    end: datetime | None
    program: object | None = None
    builder_parameters: tuple[ParameterInput, ...] = ()
    library_strategy_id: str | None = None
    library_version: int | None = None
    parameter_values: Mapping[str, Any] | None = None


class Research:
    """Orchestrates storage, analysis, the backtest, and the result files."""

    def __init__(self, storage: Storage) -> None:
        self._storage = storage
        self._exports = storage.root / "exports"

    def list_assets(self, *, research_only: bool = False) -> tuple[AssetView, ...]:
        assets = self._storage.assets.list_assets()
        if research_only:
            assets = tuple(asset for asset in assets if asset.research_enabled)
        return tuple(self._view(asset) for asset in assets)

    def watchlist(self) -> Watchlist:
        board = self.watchlist_board(SparkRange.MONTH_1.value)
        return Watchlist(tuple(entry.item for entry in board))

    def watchlist_board(self, spark_range: str) -> tuple[WatchlistEntry, ...]:
        """Every stored asset with its row, insights, and one sparkline.

        The five-day sparkline uses four-hour bars where the asset has them
        and daily closes otherwise.
        """
        try:
            chosen = SparkRange.parse(spark_range)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        path = cache_path(self._storage.root)
        cache = load_cache(path)
        changed = False
        marks = self._storage.marks.membership()
        entries = []
        for asset in self._storage.assets.list_assets():
            item, insights, dirty = self._daily_entry(asset, cache)
            changed = changed or dirty
            spark = insights.sparks.get(chosen)
            if chosen is SparkRange.DAYS_5:
                intraday, dirty = self._intraday_spark(asset, cache)
                changed = changed or dirty
                spark = intraday or spark
            label_ids, collection_ids = marks.get(asset.asset_id.value, ((), ()))
            entries.append(
                WatchlistEntry(asset, item, insights, spark, label_ids, collection_ids)
            )
        if changed:
            save_cache(path, cache)
        return tuple(entries)

    def update_taxonomy(self, asset_id: str, values: TaxonomyInput) -> AssetView:
        """Replace country, exchange, sector, and industry. Blank clears.

        The starter taxonomy no longer touches an edited asset.
        """
        asset = self._asset(asset_id)
        try:
            updated = replace(
                asset,
                country=_blank_to_none(values.country),
                exchange=_blank_to_none(values.exchange),
                sector=_blank_to_none(values.sector),
                industry=_blank_to_none(values.industry),
            )
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(str(exc)) from exc
        self._storage.assets.update(updated)
        self._storage.assets.mark_taxonomy_seeded(updated.asset_id)
        return self._view(updated)

    def labels(self) -> tuple[UserLabel, ...]:
        return self._storage.marks.labels()

    def collections(self) -> tuple[Collection, ...]:
        return self._storage.marks.collections()

    def create_label(self, name: str, color: str) -> UserLabel:
        """Add a label. The name is unique ignoring case."""
        label = UserLabel(
            label_id=new_mark_id(),
            name=self._mark_name(name),
            color=self._color(color),
        )
        if self._storage.marks.label_name_taken(label.name):
            raise InvalidRequest("a label with this name already exists")
        self._store_mark(lambda: self._storage.marks.insert_label(label))
        return label

    def update_label(self, label_id: str, name: str, color: str) -> UserLabel:
        parsed_name = self._mark_name(name)
        parsed_color = self._color(color)
        if self._storage.marks.label_name_taken(parsed_name, label_id):
            raise InvalidRequest("a label with this name already exists")
        stored = self._store_mark(
            lambda: self._storage.marks.rename_label(
                label_id, parsed_name, parsed_color
            )
        )
        if not stored:
            raise NotFound("label does not exist")
        return UserLabel(label_id, parsed_name, parsed_color)

    def delete_label(self, label_id: str) -> UserLabel:
        found = next(
            (label for label in self.labels() if label.label_id == label_id), None
        )
        if found is None or not self._storage.marks.delete_label(label_id):
            raise NotFound("label does not exist")
        return found

    def create_collection(self, name: str) -> Collection:
        """Add a collection. The name is unique ignoring case."""
        collection = Collection(collection_id=new_mark_id(), name=self._mark_name(name))
        if self._storage.marks.collection_name_taken(collection.name):
            raise InvalidRequest("a collection with this name already exists")
        self._store_mark(lambda: self._storage.marks.insert_collection(collection))
        return collection

    def update_collection(self, collection_id: str, name: str) -> Collection:
        parsed_name = self._mark_name(name)
        if self._storage.marks.collection_name_taken(parsed_name, collection_id):
            raise InvalidRequest("a collection with this name already exists")
        stored = self._store_mark(
            lambda: self._storage.marks.rename_collection(collection_id, parsed_name)
        )
        if not stored:
            raise NotFound("collection does not exist")
        return Collection(collection_id, parsed_name)

    def delete_collection(self, collection_id: str) -> Collection:
        found = next(
            (
                collection
                for collection in self.collections()
                if collection.collection_id == collection_id
            ),
            None,
        )
        if found is None or not self._storage.marks.delete_collection(collection_id):
            raise NotFound("collection does not exist")
        return found

    def set_labels(self, asset_id: str, label_ids: list[str]) -> tuple[str, ...]:
        """Replace the labels of one asset. Order follows the catalog."""
        asset = self._asset(asset_id)
        chosen = self._known_ids(
            label_ids, tuple(label.label_id for label in self.labels()), "unknown label"
        )
        self._storage.marks.set_labels(asset.asset_id.value, chosen)
        return chosen

    def set_collections(
        self, asset_id: str, collection_ids: list[str]
    ) -> tuple[str, ...]:
        """Replace the collections of one asset. Order follows the catalog."""
        asset = self._asset(asset_id)
        chosen = self._known_ids(
            collection_ids,
            tuple(collection.collection_id for collection in self.collections()),
            "unknown collection",
        )
        self._storage.marks.set_collections(asset.asset_id.value, chosen)
        return chosen

    def views(self) -> tuple[WatchView, ...]:
        return tuple(self._watch_view(view) for view in self._storage.views.views())

    def get_view(self, view_id: str) -> WatchView:
        stored = self._storage.views.get(view_id)
        if stored is None:
            raise NotFound("view does not exist")
        return self._watch_view(stored)

    def create_view(
        self,
        name: str,
        grouping: str,
        range_key: str,
        clauses: list[ClauseInput],
    ) -> WatchView:
        """Save a filter with the grouping and range it should open."""
        parsed = self._parsed_view(name, grouping, range_key, clauses)
        view = StoredView(new_mark_id(), *parsed)
        if self._storage.views.name_taken(view.name):
            raise InvalidRequest("a view with this name already exists")
        self._store_mark(lambda: self._storage.views.insert(view))
        return self._watch_view(view)

    def update_view(
        self,
        view_id: str,
        name: str,
        grouping: str,
        range_key: str,
        clauses: list[ClauseInput],
    ) -> WatchView:
        parsed = self._parsed_view(name, grouping, range_key, clauses)
        view = StoredView(view_id, *parsed)
        if self._storage.views.name_taken(view.name, view_id):
            raise InvalidRequest("a view with this name already exists")
        stored = self._store_mark(lambda: self._storage.views.replace(view))
        if not stored:
            raise NotFound("view does not exist")
        return self._watch_view(view)

    def delete_view(self, view_id: str) -> WatchView:
        found = next((view for view in self.views() if view.view_id == view_id), None)
        if found is None or not self._storage.views.delete(view_id):
            raise NotFound("view does not exist")
        return found

    def match_watchlist(self, spark_range: str, clauses: list[ClauseInput]) -> tuple[str, ...]:
        """Asset ids that pass the filter for one sparkline range."""
        parsed = self._clauses(clauses)
        return tuple(
            entry.asset.asset_id.value
            for entry in self.watchlist_board(spark_range)
            if matches(self._facts(entry), parsed)
        )

    def _parsed_view(
        self,
        name: str,
        grouping: str,
        range_key: str,
        clauses: list[ClauseInput],
    ) -> tuple[str, str, str, tuple[Clause, ...]]:
        if grouping not in _GROUPINGS:
            raise InvalidRequest("unknown grouping")
        try:
            chosen = SparkRange.parse(range_key).value
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        return self._mark_name(name), grouping, chosen, self._clauses(clauses)

    def _clauses(self, clauses: list[ClauseInput]) -> tuple[Clause, ...]:
        raw = [
            {
                "field": clause.field,
                "op": clause.op,
                "value": clause.value,
                "negated": clause.negated,
                "link": clause.link,
            }
            for clause in clauses
        ]
        try:
            parsed = parse_clauses(raw)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        labels = {label.label_id for label in self.labels()}
        collections = {item.collection_id for item in self.collections()}
        for clause in parsed:
            if clause.field is FilterField.USER_LABEL and clause.value not in labels:
                raise InvalidRequest("unknown label")
            if clause.field is FilterField.COLLECTION and clause.value not in collections:
                raise InvalidRequest("unknown collection")
        return parsed

    def _facts(self, entry: WatchlistEntry) -> WatchFacts:
        asset = entry.asset
        return WatchFacts(
            asset_type=asset.asset_type.value,
            exchange=asset.exchange or "",
            country=asset.country or "",
            sector=asset.sector or "",
            industry=asset.industry or "",
            label_ids=frozenset(entry.label_ids),
            auto_labels=frozenset(label.value for label in entry.insights.labels),
            collection_ids=frozenset(entry.collection_ids),
            rsi=entry.item.rsi,
            change=None if entry.spark is None else entry.spark.change,
        )

    def _watch_view(self, view: StoredView) -> WatchView:
        return WatchView(
            view.view_id, view.name, view.grouping, view.range_key, view.clauses
        )

    def _mark_name(self, name: str) -> str:
        try:
            return mark_name(name)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc

    def _color(self, color: str) -> LabelColor:
        try:
            return LabelColor.parse(color)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc

    def _store_mark(self, write: Callable[[], bool | None]) -> bool | None:
        try:
            return write()
        except StorageError as exc:
            raise InvalidRequest("a mark with this name already exists") from exc

    def _known_ids(
        self, requested: list[str], catalog: tuple[str, ...], missing: str
    ) -> tuple[str, ...]:
        if any(mark_id not in catalog for mark_id in requested):
            raise InvalidRequest(missing)
        return tuple(mark_id for mark_id in catalog if mark_id in requested)

    def _daily_entry(
        self, asset: Asset, cache: dict[str, dict[str, object]]
    ) -> tuple[WatchlistItem, Insights, bool]:
        adjustment = series_adjustment(asset.asset_type)
        key = cache_key(asset, Timeframe.DAILY.value, adjustment.value)
        stamp = self._storage.series_stamp(asset.asset_id, Timeframe.DAILY, adjustment)
        if stamp is None:
            empty = watchlist_closes(asset, (), None)
            return empty, watchlist_insights(empty, (), ()), False
        cached = cache.get(key)
        if isinstance(cached, dict) and fresh(cached, stamp):
            item = load_row(asset, cached)
            insights = load_insights(cached)
            if item is not None and insights is not None:
                return item, insights, False
        loaded = self._storage.read_closes(asset.asset_id, Timeframe.DAILY, adjustment)
        if loaded.closes and loaded.currency != asset.currency.code:
            raise InvalidRequest("bars must use the asset currency")
        item = watchlist_closes(asset, loaded.closes, loaded.as_of)
        insights = watchlist_insights(item, loaded.timestamps, loaded.closes)
        cache[key] = {**dump_row(stamp, item), "insights": dump_insights(insights)}
        return item, insights, True

    def _intraday_spark(
        self, asset: Asset, cache: dict[str, dict[str, object]]
    ) -> tuple[Spark | None, bool]:
        adjustment = _stored_adjustment(asset, Timeframe.H4)
        stamp = self._storage.series_stamp(asset.asset_id, Timeframe.H4, adjustment)
        if stamp is None:
            return None, False
        key = cache_key(asset, Timeframe.H4.value, adjustment.value)
        cached = cache.get(key)
        if isinstance(cached, dict) and fresh(cached, stamp):
            usable, spark = load_intraday(cached)
            if usable:
                return spark, False
        loaded = self._storage.read_closes(asset.asset_id, Timeframe.H4, adjustment)
        if loaded.closes and loaded.currency != asset.currency.code:
            raise InvalidRequest("bars must use the asset currency")
        built = spark_line(
            loaded.timestamps, loaded.closes, SparkRange.DAYS_5, Timeframe.H4
        )
        cache[key] = dump_intraday(stamp, built)
        return built, True

    def get_asset(self, asset_id: str) -> AssetView:
        return self._view(self._asset(asset_id))

    def strategies(self) -> tuple[StrategyInfo, ...]:
        return strategy_infos()

    def cost_profiles(self, currency: str) -> tuple[tuple[str, CostProfile], ...]:
        try:
            code = Currency.parse(currency).code
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        return tuple((name, builder(code)) for name, builder in _PRESETS.items())

    def read_bars(
        self,
        asset_id: str,
        timeframe: str,
        start: datetime | None,
        end: datetime | None,
    ) -> BarSeriesView:
        asset = self._asset(asset_id)
        parsed = _timeframe(timeframe)
        adjustment = _stored_adjustment(asset, parsed)
        bars = self._read(asset, parsed, adjustment, start, end)
        return BarSeriesView(asset.asset_id, parsed, adjustment, bars)

    def analyze(
        self,
        asset_id: str,
        timeframe: str,
        start: datetime | None,
        end: datetime | None,
    ) -> Analysis:
        series = self.read_bars(asset_id, timeframe, start, end)
        if not series.bars:
            raise NotFound("no bars")
        return analyze_bars(series.bars)

    def _builder_program(
        self, request: BacktestInput
    ) -> tuple[object, tuple[ParameterInput, ...]]:
        strategy_id, version = request.library_strategy_id, request.library_version
        if strategy_id is None and version is None:
            if request.program is None:
                raise InvalidRequest("a builder run needs a program")
            return request.program, request.builder_parameters
        if strategy_id is None or version is None:
            raise InvalidRequest("a library run needs the strategy and the version")
        if request.program is not None or request.builder_parameters:
            raise InvalidRequest("a library run takes its program from the version")
        saved = Library(self._storage).program(strategy_id, version)
        return saved.program, saved.parameters

    def run_backtest(self, request: BacktestInput) -> StoredRun:
        asset = self._asset(request.asset_id)
        sizer: Sizer | None = None
        built: BuiltStrategy | None = None
        program: BuiltProgram | None = None
        library = (request.library_strategy_id, request.library_version)
        if library != (None, None) and request.strategy != BUILDER:
            raise InvalidRequest("only builder runs name a library version")
        if request.strategy == BUILDER:
            program_json, definitions = self._builder_program(request)
            data = request.sizing
            sizer = builder_sizer(
                data.method,
                data.compounding,
                data.units,
                data.amount,
                data.percent,
                data.stop,
                asset.currency,
            )
            program = build_program(program_json, definitions, request.parameter_values)
            sizing: Sizing | Sizer = sizer
            strategy: Strategy = program.strategy
            version = program.strategy.version
        else:
            if (
                request.program is not None
                or request.builder_parameters
                or request.parameter_values is not None
            ):
                raise InvalidRequest("only builder runs take a program")
            sizing = build_sizing(request.sizing, asset.currency)
            built = build_strategy(
                request.strategy, asset.currency, sizing, request.parameters
            )
            strategy = built.strategy
            version = built.version
        costs = build_costs(request.costs, asset.currency)
        daily, intraday = self.backtest_bars(asset, request.start, request.end)
        try:
            result = run_backtest(
                asset,
                daily,
                strategy,
                costs,
                intraday=intraday,
                strategy_version=version,
                sizer=sizer,
            )
            report = build_report(result, daily)
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(str(exc)) from exc
        exported = write_csvs(result, report, self._exports)
        summary = RunSummary(
            run_id=result.run_id,
            asset_id=result.asset_id,
            period_start=result.period_start,
            period_end=result.period_end,
            timeframe=result.timeframe,
            strategy_name=request.strategy,
            strategy_version=result.strategy_version,
            strategy_period=None if built is None else built.period,
            protection_stop=None if built is None else built.stop,
            protection_target=None if built is None else built.target,
            protection_trail=None if built is None else built.trail,
            protection_target_quantity=None if built is None else built.target_quantity,
            execution_policy=result.execution_policy,
            source=result.source,
            adjustment=result.adjustment,
            intrabar_resolution=result.intrabar_resolution,
            sizing_method=sizing.method,
            sizing_compounding=sizing.compounding,
            sizing_units=sizing.units,
            sizing_amount=sizing.amount,
            sizing_percent=sizing.percent,
            sizing_stop=sizing.stop if isinstance(sizing, Sizing) else None,
            sizing_methods=result.sizing_methods,
            closed_at_end=result.closed_at_end,
            metrics=report.metrics,
            costs=result.costs,
            csv_summary=_relative(exported.summary, self._storage.root),
            csv_journal=_relative(exported.journal, self._storage.root),
            csv_equity=_relative(exported.equity, self._storage.root),
            created_at=datetime.now(timezone.utc),
            strategy_source=None if program is None else program.source,
            library_strategy_id=request.library_strategy_id,
            library_version=request.library_version,
        )
        stored = StoredRun(summary, report.journal, report.equity, result.rejections)
        self._storage.runs.insert(stored)
        return stored

    def list_runs(self) -> tuple[RunSummary, ...]:
        return self._storage.runs.list_runs()

    def get_run(self, run_id: str) -> StoredRun:
        stored = self._storage.runs.get(run_id)
        if stored is None:
            raise NotFound("backtest run does not exist")
        return stored

    def csv_file(self, run_id: str, kind: str) -> Path:
        stored = self.get_run(run_id)
        relative = {
            "summary": stored.summary.csv_summary,
            "journal": stored.summary.csv_journal,
            "equity": stored.summary.csv_equity,
        }.get(kind)
        if relative is None:
            raise InvalidRequest("unknown csv")
        root = self._storage.root.resolve()
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or path.suffix != ".csv" or not path.is_file():
            raise NotFound("csv does not exist")
        return path

    def backtest_bars(
        self, asset: Asset, start: datetime | None, end: datetime | None
    ) -> tuple[tuple[Bar, ...], tuple[Bar, ...]]:
        """The daily and four-hour bars a backtest of the period reads."""
        adjustment = series_adjustment(asset.asset_type)
        daily = self._read(asset, Timeframe.DAILY, adjustment, start, end)
        if not daily:
            raise NotFound("no daily bars")
        intraday = self._read(asset, Timeframe.H4, adjustment, start, end)
        return daily, intraday

    def asset(self, asset_id: str) -> Asset:
        return self._asset(asset_id)

    def _view(self, asset: Asset) -> AssetView:
        return AssetView(asset, self._storage.mappings.list_for_asset(asset.asset_id))

    def _asset(self, asset_id: str) -> Asset:
        try:
            parsed = AssetId.parse(asset_id)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from exc
        asset = self._storage.assets.get(parsed)
        if asset is None:
            raise NotFound("asset does not exist")
        return asset

    def _read(
        self,
        asset: Asset,
        timeframe: Timeframe,
        adjustment: Adjustment,
        start: datetime | None,
        end: datetime | None,
    ) -> tuple[Bar, ...]:
        start_utc, end_utc = _bounds(start, end)
        try:
            return self._storage.read_bars(
                asset.asset_id,
                timeframe,
                adjustment,
                start=start_utc,
                end=end_utc,
            )
        except StorageError as exc:
            raise InvalidRequest(str(exc)) from exc


def build_costs(data: CostInput, currency: Currency) -> CostProfile:
    explicit = (
        data.fixed,
        data.percent,
        data.minimum,
        data.maximum,
        data.free_threshold,
        data.spread,
        data.slippage,
    )
    if data.preset is not None and any(value is not None for value in explicit):
        raise InvalidRequest("pass a cost preset or explicit costs, not both")
    if data.preset is not None:
        builder = _PRESETS.get(data.preset)
        if builder is None:
            raise InvalidRequest("unknown cost preset")
        return builder(currency.code)
    required = {
        "fixed": data.fixed,
        "percent": data.percent,
        "minimum": data.minimum,
        "free_threshold": data.free_threshold,
        "spread": data.spread,
        "slippage": data.slippage,
    }
    missing = [name for name, value in required.items() if value is None]
    if missing:
        raise InvalidRequest("explicit costs require " + ", ".join(missing))
    try:
        maximum = data.maximum
        return CostProfile(
            fixed=Money.of(_text(data.fixed), currency.code),
            percent=to_decimal(_text(data.percent)),
            minimum=Money.of(_text(data.minimum), currency.code),
            maximum=None if maximum is None else Money.of(maximum, currency.code),
            free_threshold=Money.of(_text(data.free_threshold), currency.code),
            spread=to_decimal(_text(data.spread)),
            slippage=to_decimal(_text(data.slippage)),
        )
    except (TypeError, ValueError) as exc:
        raise InvalidRequest(str(exc)) from exc


def _text(value: str | None) -> str:
    if value is None:
        raise InvalidRequest("explicit costs are incomplete")
    return value


def _stored_adjustment(asset: Asset, timeframe: Timeframe) -> Adjustment:
    """Adjustment key for a stored series.

    Five-minute bars are the raw CSV import. Daily and four-hour bars keep
    the asset's own adjustment, so an index stays split-adjusted there.
    """
    if timeframe is Timeframe.M5:
        return Adjustment.RAW
    return series_adjustment(asset.asset_type)


def _blank_to_none(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    return value


def _timeframe(value: str) -> Timeframe:
    try:
        return Timeframe.parse(value)
    except ValueError as exc:
        raise InvalidRequest(str(exc)) from exc


def _bounds(
    start: datetime | None,
    end: datetime | None,
) -> tuple[datetime | None, datetime | None]:
    return _bound(start, "start"), _bound(end, "end")


def _bound(value: datetime | None, label: str) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        raise InvalidRequest(f"{label} must include a timezone")
    return to_utc(value)


def _relative(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()
