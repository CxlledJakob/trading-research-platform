"""What a run is compared against.

Buy & Hold holds the experiment's own asset over the same period. An asset
benchmark, for example an index, names another stored asset.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from app.domain.ids import AssetId


class BenchmarkKind(enum.StrEnum):
    BUY_AND_HOLD = "buy_and_hold"
    ASSET = "asset"


@dataclass(frozen=True, slots=True)
class Benchmark:
    kind: BenchmarkKind = BenchmarkKind.BUY_AND_HOLD
    asset_id: AssetId | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, BenchmarkKind):
            raise TypeError("benchmark kind must be a BenchmarkKind")
        if self.kind is BenchmarkKind.ASSET:
            if not isinstance(self.asset_id, AssetId):
                raise ValueError("an asset benchmark names an asset")
        elif self.asset_id is not None:
            raise ValueError("buy and hold uses the experiment asset")
