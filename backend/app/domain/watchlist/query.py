"""A watchlist filter.

Clauses run from left to right. AND and OR have the same rank, and NOT
applies only to its own clause. A missing number makes that clause fail
before NOT is applied.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum

from app.domain.assets.asset import AssetType
from app.domain.watchlist.insights import AutoLabel

_LIMIT = 20


class Join(StrEnum):
    AND = "and"
    OR = "or"


class FilterField(StrEnum):
    TYPE = "type"
    EXCHANGE = "exchange"
    COUNTRY = "country"
    SECTOR = "sector"
    INDUSTRY = "industry"
    USER_LABEL = "user_label"
    AUTO_LABEL = "auto_label"
    COLLECTION = "collection"
    RSI = "rsi"
    PERFORMANCE = "performance"


class FilterOp(StrEnum):
    IS = "is"
    ABOVE = "above"
    BELOW = "below"


_TEXT = frozenset(
    {
        FilterField.EXCHANGE,
        FilterField.COUNTRY,
        FilterField.SECTOR,
        FilterField.INDUSTRY,
    }
)
_NUMBER = frozenset({FilterField.RSI, FilterField.PERFORMANCE})
_IS = frozenset({FilterOp.IS})
_THRESHOLD = frozenset({FilterOp.ABOVE, FilterOp.BELOW})


@dataclass(frozen=True, slots=True)
class Clause:
    """One row of a filter. ``link`` joins it to the rows above."""

    field: FilterField
    operator: FilterOp
    value: str
    negated: bool
    link: Join


@dataclass(frozen=True, slots=True)
class WatchFacts:
    """The values one tile can be filtered on."""

    asset_type: str
    exchange: str
    country: str
    sector: str
    industry: str
    label_ids: frozenset[str]
    auto_labels: frozenset[str]
    collection_ids: frozenset[str]
    rsi: Decimal | None
    change: Decimal | None


def parse_clauses(raw: list[dict[str, object]]) -> tuple[Clause, ...]:
    """Read a filter. An empty list keeps every asset."""
    if len(raw) > _LIMIT:
        raise ValueError("a filter can have at most 20 rows")
    return tuple(_clause(item) for item in raw)


def matches(facts: WatchFacts, clauses: tuple[Clause, ...]) -> bool:
    """True when the facts pass the filter, read from left to right."""
    if not clauses:
        return True
    result = _holds(facts, clauses[0])
    for clause in clauses[1:]:
        current = _holds(facts, clause)
        if clause.link is Join.OR:
            result = result or current
        else:
            result = result and current
    return result


def _clause(raw: dict[str, object]) -> Clause:
    try:
        field = FilterField(str(raw["field"]))
        operator = FilterOp(str(raw["op"]))
        link = Join(str(raw["link"]))
    except (KeyError, ValueError) as exc:
        raise ValueError("unknown filter row") from exc
    allowed = _THRESHOLD if field in _NUMBER else _IS
    if operator not in allowed:
        raise ValueError("this comparison does not fit the field")
    negated = raw.get("negated", False)
    if not isinstance(negated, bool):
        raise ValueError("unknown filter row")
    return Clause(field, operator, _value(field, raw.get("value")), negated, link)


def _value(field: FilterField, raw: object) -> str:
    if not isinstance(raw, str):
        raise ValueError("unknown filter row")
    if field is FilterField.TYPE:
        try:
            return AssetType(raw.strip()).value
        except ValueError as exc:
            raise ValueError("unknown asset type") from exc
    if field is FilterField.AUTO_LABEL:
        try:
            return AutoLabel(raw.strip()).value
        except ValueError as exc:
            raise ValueError("unknown auto label") from exc
    if field in _NUMBER:
        return _number(raw)
    if field in (FilterField.USER_LABEL, FilterField.COLLECTION):
        token = raw.strip()
        if not token or len(token) > 128:
            kind = "label" if field is FilterField.USER_LABEL else "collection"
            raise ValueError(f"unknown {kind}")
        return token
    text = " ".join(raw.split())
    if not text or len(text) > 80:
        raise ValueError("the value must be 1 to 80 characters")
    return text


def _number(raw: str) -> str:
    try:
        number = Decimal(raw.strip().replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError("the threshold must be a number") from exc
    if not number.is_finite():
        raise ValueError("the threshold must be a number")
    return format(number, "f")


def _holds(facts: WatchFacts, clause: Clause) -> bool:
    if clause.field in _NUMBER:
        passed = _threshold(facts, clause)
    elif clause.field is FilterField.USER_LABEL:
        passed = clause.value in facts.label_ids
    elif clause.field is FilterField.AUTO_LABEL:
        passed = clause.value in facts.auto_labels
    elif clause.field is FilterField.COLLECTION:
        passed = clause.value in facts.collection_ids
    else:
        passed = _text(facts, clause).casefold() == clause.value.casefold()
    return not passed if clause.negated else passed


def _text(facts: WatchFacts, clause: Clause) -> str:
    if clause.field is FilterField.TYPE:
        return facts.asset_type
    if clause.field is FilterField.EXCHANGE:
        return facts.exchange
    if clause.field is FilterField.COUNTRY:
        return facts.country
    if clause.field is FilterField.SECTOR:
        return facts.sector
    return facts.industry


def _threshold(facts: WatchFacts, clause: Clause) -> bool:
    actual = facts.rsi if clause.field is FilterField.RSI else facts.change
    if actual is None:
        return False
    if clause.field is FilterField.PERFORMANCE:
        actual *= 100
    limit = Decimal(clause.value)
    if clause.operator is FilterOp.ABOVE:
        return actual > limit
    return actual < limit
