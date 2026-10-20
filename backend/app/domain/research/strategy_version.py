"""A fixed version of one strategy.

A version does not change after it exists; a change is a new version. A
Python version names a registered strategy. A builder version carries its
Strategy IR as canonical text; the IR itself is defined in WP06.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime

from app.domain.ids import StrategyId
from app.domain.market_data.time import to_utc
from app.domain.research.parameters import ParameterSpace


class StrategyKind(enum.StrEnum):
    PYTHON = "python"
    BUILDER = "builder"


@dataclass(frozen=True, slots=True)
class StrategyRef:
    """Points at exactly one version."""

    strategy_id: StrategyId
    version: int

    def __post_init__(self) -> None:
        if not isinstance(self.strategy_id, StrategyId):
            raise TypeError("strategy_id must be a StrategyId")
        if isinstance(self.version, bool) or not isinstance(self.version, int):
            raise TypeError("version must be an int")
        if self.version < 1:
            raise ValueError("version numbers start at 1")


@dataclass(frozen=True, slots=True)
class StrategyVersion:
    strategy_id: StrategyId
    version: int
    name: str
    kind: StrategyKind
    source: str
    parameters: ParameterSpace
    created_at: datetime
    notes: str = ""

    def __post_init__(self) -> None:
        StrategyRef(self.strategy_id, self.version)
        if not isinstance(self.kind, StrategyKind):
            raise TypeError("kind must be a StrategyKind")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("strategy name must not be blank")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("strategy source must not be blank")
        if not isinstance(self.parameters, ParameterSpace):
            raise TypeError("parameters must be a ParameterSpace")
        if not isinstance(self.notes, str):
            raise TypeError("notes must be text")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "created_at", to_utc(self.created_at))

    @property
    def ref(self) -> StrategyRef:
        return StrategyRef(self.strategy_id, self.version)

    @property
    def label(self) -> str:
        return f"{self.name} v{self.version}"
