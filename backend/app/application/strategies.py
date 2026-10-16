"""Named Python strategies the API can run.

The HTTP request selects a name and passes parameters. It does not send
strategy code. Further strategies are added by registering a builder here.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.application.errors import InvalidRequest
from app.domain.decimals import to_decimal
from app.domain.money import Currency, Money
from app.domain.portfolio.sizing import Sizing, SizingMethod
from app.domain.quantity import Quantity
from app.domain.strategy.api import Strategy
from app.domain.strategy.examples import ProtectedEntry, SmaCross


@dataclass(frozen=True, slots=True)
class StrategyInfo:
    """A strategy name and the parameters a request may set."""

    name: str
    description: str
    parameters: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BuiltStrategy:
    """A strategy instance plus the parameters to store with the run."""

    strategy: Strategy
    version: str
    period: int | None
    stop: Money | None
    target: Money | None
    trail: Decimal | None
    target_quantity: Quantity | None


@dataclass(frozen=True, slots=True)
class SizingInput:
    """Sizing fields from a request, still as text."""

    method: str
    compounding: bool
    units: str | None
    amount: str | None
    percent: str | None
    stop: str | None


@dataclass(frozen=True, slots=True)
class CostInput:
    """Either a preset name or explicit cost fields."""

    preset: str | None
    fixed: str | None
    percent: str | None
    minimum: str | None
    maximum: str | None
    free_threshold: str | None
    spread: str | None
    slippage: str | None


@dataclass(frozen=True, slots=True)
class StrategyInput:
    """Parameter fields for the registered strategies."""

    period: int | None
    stop: str | None
    target: str | None
    trail: str | None
    target_quantity: str | None


_STRATEGIES = (
    StrategyInfo(
        "sma_cross",
        "Buy a cross above the SMA and sell a cross below it.",
        ("period",),
    ),
    StrategyInfo(
        "protected_entry",
        "Buy once with a stop and an optional target and trail.",
        ("stop", "target", "trail", "target_quantity"),
    ),
)


def strategy_infos() -> tuple[StrategyInfo, ...]:
    """Return the strategies a request can name."""
    return _STRATEGIES


def build_sizing(data: SizingInput, currency: Currency) -> Sizing:
    """Turn request fields into one sizing instruction."""
    try:
        method = SizingMethod(data.method)
    except ValueError as exc:
        raise InvalidRequest("unknown sizing method") from exc
    try:
        return Sizing(
            method,
            compounding=data.compounding,
            units=_quantity(data.units),
            amount=_money(data.amount, currency),
            percent=_decimal(data.percent),
            stop=_money(data.stop, currency),
        )
    except (TypeError, ValueError) as exc:
        raise InvalidRequest(str(exc)) from exc


def build_strategy(
    name: str,
    currency: Currency,
    sizing: Sizing,
    parameters: StrategyInput,
) -> BuiltStrategy:
    """Build one registered strategy."""
    if name == "sma_cross":
        return _sma(sizing, parameters)
    if name == "protected_entry":
        return _protected(currency, sizing, parameters)
    raise InvalidRequest("unknown strategy")


def _sma(sizing: Sizing, parameters: StrategyInput) -> BuiltStrategy:
    _reject_unused(
        parameters,
        target=parameters.target,
        trail=parameters.trail,
        target_quantity=parameters.target_quantity,
        stop=parameters.stop,
    )
    period = 50 if parameters.period is None else parameters.period
    try:
        strategy = SmaCross(sizing, period)
    except (TypeError, ValueError) as exc:
        raise InvalidRequest(str(exc)) from exc
    return BuiltStrategy(strategy, strategy.version, period, None, None, None, None)


def _protected(
    currency: Currency, sizing: Sizing, parameters: StrategyInput
) -> BuiltStrategy:
    if parameters.period is not None:
        raise InvalidRequest("protected_entry does not take a period")
    if parameters.stop is None:
        raise InvalidRequest("protected_entry requires a stop")
    try:
        stop = _required_money(parameters.stop, currency)
        target = _money(parameters.target, currency)
        trail = _decimal(parameters.trail)
        target_quantity = _quantity(parameters.target_quantity)
        strategy = ProtectedEntry(
            sizing,
            stop,
            target=target,
            trail=trail,
            target_quantity=target_quantity,
        )
    except (TypeError, ValueError) as exc:
        raise InvalidRequest(str(exc)) from exc
    return BuiltStrategy(
        strategy,
        strategy.version,
        None,
        stop,
        target,
        trail,
        target_quantity,
    )


def _reject_unused(parameters: StrategyInput, **unused: object) -> None:
    del parameters
    names = [name for name, value in unused.items() if value is not None]
    if names:
        raise InvalidRequest(f"sma_cross does not take {', '.join(names)}")


def _money(value: str | None, currency: Currency) -> Money | None:
    if value is None:
        return None
    return Money.of(value, currency.code)


def _required_money(value: str, currency: Currency) -> Money:
    return Money.of(value, currency.code)


def _quantity(value: str | None) -> Quantity | None:
    if value is None:
        return None
    return Quantity.of(value)


def _decimal(value: str | None) -> Decimal | None:
    if value is None:
        return None
    return to_decimal(value)
