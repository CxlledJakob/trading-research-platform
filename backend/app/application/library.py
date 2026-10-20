"""Strategy library: saved builder strategies and their fixed versions.

A version never changes. Saving a change appends the next version, cloning
starts a new strategy at version 1, and archiving only hides a strategy.
Registered Python strategies are listed read-only; their version follows
the code.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.application import builder
from app.application.builder import ParameterInput
from app.application.errors import InvalidRequest, NotFound
from app.application.examples import examples
from app.application.strategies import StrategyInfo, strategy_infos
from app.domain.ids import StrategyId
from app.domain.research.strategy_version import StrategyKind, StrategyVersion
from app.infrastructure.storage.store import Storage
from app.infrastructure.storage.strategies import StoredStrategy, StoredVersion


@dataclass(frozen=True, slots=True)
class VersionView:
    version: int
    program: dict[str, Any]
    parameters: tuple[ParameterInput, ...]
    notes: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class StrategyView:
    """One library strategy; ``versions`` is empty in the overview."""

    strategy_id: str
    name: str
    kind: StrategyKind
    archived: bool
    created_at: datetime
    latest_version: int
    versions: tuple[VersionView, ...] = ()


@dataclass(frozen=True, slots=True)
class LibraryOverview:
    python: tuple[StrategyInfo, ...]
    strategies: tuple[StrategyView, ...]


class Library:
    def __init__(
        self,
        storage: Storage,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._repository = storage.strategies
        self._clock = clock

    def overview(self, *, archived: bool) -> LibraryOverview:
        latest = self._repository.latest_versions()
        views = tuple(
            _view(stored, latest.get(stored.strategy_id, 0))
            for stored in self._repository.strategies(archived=archived)
        )
        return LibraryOverview(strategy_infos(), views)

    def get(self, strategy_id: str) -> StrategyView:
        stored = self._strategy(strategy_id)
        versions = tuple(
            _version_view(v) for v in self._repository.versions(strategy_id)
        )
        return _view(stored, versions[-1].version if versions else 0, versions)

    def create(
        self,
        name: str,
        program: Any,
        parameters: tuple[ParameterInput, ...],
        notes: str,
    ) -> StrategyView:
        strategy_id = StrategyId.generate()
        now = self._clock()
        version = self._version(strategy_id, 1, name, program, parameters, notes, now)
        self._repository.create(
            StoredStrategy(
                strategy_id.value, version.name, StrategyKind.BUILDER, False, now
            ),
            _stored(version, parameters),
        )
        return self.get(strategy_id.value)

    def add_version(
        self,
        strategy_id: str,
        program: Any,
        parameters: tuple[ParameterInput, ...],
        notes: str,
    ) -> StrategyView:
        stored = self._strategy(strategy_id)
        if stored.archived:
            raise InvalidRequest("restore the strategy before saving a new version")
        versions = self._repository.versions(strategy_id)
        last = versions[-1]
        version = self._version(
            StrategyId.parse(strategy_id),
            last.version + 1,
            stored.name,
            program,
            parameters,
            notes,
            self._clock(),
        )
        candidate = _stored(version, parameters)
        if (candidate.source, candidate.parameters) == (last.source, last.parameters):
            raise InvalidRequest(f"no change against version {last.version}")
        self._repository.add_version(candidate)
        return self.get(strategy_id)

    def clone(self, strategy_id: str, version: int, name: str) -> StrategyView:
        stored = self._strategy(strategy_id)
        original = self.program(strategy_id, version)
        return self.create(
            name,
            original.program,
            original.parameters,
            f"Kopie von {stored.name} v{version}",
        )

    def add_examples(self) -> tuple[str, ...]:
        """Create the example strategies whose names are not taken yet."""
        taken = {
            stored.name
            for archived in (False, True)
            for stored in self._repository.strategies(archived=archived)
        }
        created = []
        for example in examples():
            if example.name in taken:
                continue
            self.create(
                example.name, example.program, example.parameters, example.notes
            )
            created.append(example.name)
        return tuple(created)

    def set_archived(self, strategy_id: str, archived: bool) -> StrategyView:
        self._strategy(strategy_id)
        self._repository.set_archived(strategy_id, archived)
        return self.get(strategy_id)

    def program(self, strategy_id: str, version: int) -> VersionView:
        self._strategy(strategy_id)
        stored = self._repository.version(strategy_id, version)
        if stored is None:
            raise NotFound(f"unknown version: {version}")
        return _version_view(stored)

    def _strategy(self, strategy_id: str) -> StoredStrategy:
        stored = self._repository.get(strategy_id)
        if stored is None:
            raise NotFound(f"unknown strategy: {strategy_id}")
        return stored

    def _version(
        self,
        strategy_id: StrategyId,
        number: int,
        name: str,
        program: Any,
        parameters: tuple[ParameterInput, ...],
        notes: str,
        created_at: datetime,
    ) -> StrategyVersion:
        checked = builder.check(program, parameters)
        if not checked.valid or checked.text is None:
            raise InvalidRequest(
                "; ".join(f"{p.path}: {p.message}" for p in checked.problems)
            )
        try:
            return StrategyVersion(
                strategy_id,
                number,
                name,
                StrategyKind.BUILDER,
                checked.text,
                builder.space(parameters),
                created_at,
                notes.strip(),
            )
        except (TypeError, ValueError) as exc:
            raise InvalidRequest(str(exc)) from exc


def _stored(
    version: StrategyVersion, parameters: tuple[ParameterInput, ...]
) -> StoredVersion:
    return StoredVersion(
        version.strategy_id.value,
        version.version,
        version.source,
        builder.parameter_text(parameters),
        version.notes,
        version.created_at,
    )


def _view(
    stored: StoredStrategy, latest: int, versions: tuple[VersionView, ...] = ()
) -> StrategyView:
    return StrategyView(
        stored.strategy_id,
        stored.name,
        stored.kind,
        stored.archived,
        stored.created_at,
        latest,
        versions,
    )


def _version_view(stored: StoredVersion) -> VersionView:
    return VersionView(
        stored.version,
        json.loads(stored.source),
        builder.parameter_inputs(stored.parameters),
        stored.notes,
        stored.created_at,
    )
