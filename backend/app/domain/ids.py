"""Stable domain identifiers.

Further identifiers arrive with the aggregates that own them. WP2 defines
the asset identity.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

_ASSET_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


@dataclass(frozen=True, slots=True)
class AssetId:
    """Immutable internal asset identity.

    The value is assigned once. It is not a market symbol and it is not a
    provider symbol.
    """

    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or _ASSET_ID.fullmatch(self.value) is None:
            raise ValueError("asset_id must be a stable non-blank token")

    @classmethod
    def generate(cls) -> AssetId:
        """Create a new identity. Callers store it and do not replace it."""
        return cls(str(uuid.uuid4()))

    @classmethod
    def parse(cls, value: str) -> AssetId:
        """Read an identity that was assigned earlier."""
        return cls(value.strip())
