"""User labels and collections.

Labels are free tags with a name and a colour. Collections are named sets of
assets. An asset can carry several labels and belong to several collections.
Auto labels stay a separate list on the insights.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass


class LabelColor(enum.StrEnum):
    """Colours that are not the gain and loss colours."""

    BLUE = "blue"
    PINK = "pink"
    YELLOW = "yellow"
    VIOLET = "violet"
    GREY = "grey"

    @classmethod
    def parse(cls, value: str) -> LabelColor:
        try:
            return cls(value)
        except ValueError as exc:
            raise ValueError("unknown label color") from exc


def mark_name(value: str) -> str:
    """Collapse whitespace and reject a blank or overlong name."""
    name = " ".join(value.split())
    if not name or len(name) > 40:
        raise ValueError("name must be 1 to 40 characters")
    return name


def new_mark_id() -> str:
    return str(uuid.uuid4())


@dataclass(frozen=True, slots=True)
class UserLabel:
    """One user-defined tag."""

    label_id: str
    name: str
    color: LabelColor


@dataclass(frozen=True, slots=True)
class Collection:
    """One named set of assets. Membership lives in storage."""

    collection_id: str
    name: str


def same_name(left: str, right: str) -> bool:
    return left.casefold() == right.casefold()
