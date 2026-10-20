"""The comparison cases shared by both engines.

A case is a short daily series, optionally built from six 4H bars per day,
and a script of decisions at daily closes. Each case states whether both
engines should agree and, if not, which semantic difference explains it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

Ohlc = tuple[str, str, str, str]

START = datetime(2024, 1, 1, tzinfo=timezone.utc)
UNITS = 10


@dataclass(frozen=True, slots=True)
class Step:
    """Decision at one daily close, filled from the next daily open."""

    enter: bool = False
    stop: str | None = None
    target: str | None = None
    trail: str | None = None
    exit: bool = False


@dataclass(frozen=True, slots=True)
class Costs:
    """One cost setting, expressed the way the V1 cost profile takes it."""

    fixed: str
    percent: str
    minimum: str
    maximum: str | None
    spread: str
    slippage: str


@dataclass(frozen=True, slots=True)
class Case:
    key: str
    group: str
    title: str
    days: tuple[tuple[Ohlc, ...], ...]
    steps: dict[int, Step]
    expected_equal: bool
    reason: str
    use_4h: bool = False
    costs: Costs | None = None
    backtrader_slippage_defaults: bool = False


def flat(price: str) -> tuple[Ohlc, ...]:
    return ((price, price, price, price),)


def flat_4h(price: str) -> tuple[Ohlc, ...]:
    return tuple((price, price, price, price) for _ in range(6))


def daily_bar(day: tuple[Ohlc, ...]) -> Ohlc:
    """Aggregate one day. A single tuple is already the daily bar."""
    if len(day) == 1:
        return day[0]
    return (
        day[0][0],
        max(day, key=lambda bar: float(bar[1]))[1],
        min(day, key=lambda bar: float(bar[2]))[2],
        day[-1][3],
    )


def day_start(index: int) -> datetime:
    return START + timedelta(days=index)


def four_hour_start(index: int, slot: int) -> datetime:
    return day_start(index) + timedelta(hours=4 * slot)


_PROTECTED = Step(enter=True, stop="90", target="120")

_BUY_SELL_DAYS = (
    flat("100"),
    (("102", "104", "101", "103"),),
    (("105", "106", "104", "105"),),
    (("107", "108", "106", "107"),),
    flat("108"),
)

_STOP_DAYS = (
    flat("100"),
    (("100", "101", "99", "100"),),
    (("98", "99", "89", "92"),),
    flat("92"),
)

_TARGET_DAYS = (
    flat("100"),
    (("100", "101", "99", "100"),),
    (("105", "121", "104", "118"),),
    flat("118"),
)

_COSTS = Costs(
    fixed="1",
    percent="0.001",
    minimum="2",
    maximum="20",
    spread="0.0005",
    slippage="0.0005",
)

_INTRABAR_DAYS = (
    flat_4h("100"),
    flat_4h("100"),
    (
        ("100", "101", "99", "100"),
        ("100", "100", "100", "100"),
        ("100", "112", "100", "111"),
        ("111", "111", "85", "88"),
        ("88", "89", "87", "88"),
        ("88", "88", "88", "88"),
    ),
    flat_4h("88"),
)
_INTRABAR_ENTRY = Step(enter=True, stop="90", target="110")

CASES: tuple[Case, ...] = (
    Case(
        key="1",
        group="Buy/Sell",
        title="Kauf und Verkauf am nächsten Open",
        days=_BUY_SELL_DAYS,
        steps={0: Step(enter=True), 2: Step(exit=True)},
        expected_equal=True,
        reason="Beide füllen eine Market-Order nach dem Schluss zum nächsten Open.",
    ),
    Case(
        key="2a",
        group="SL/TP",
        title="Stop innerhalb der Kerze",
        days=_STOP_DAYS,
        steps={0: _PROTECTED},
        expected_equal=True,
        reason="Beide füllen zum Stop-Preis, wenn das Tief ihn erreicht.",
    ),
    Case(
        key="2b",
        group="SL/TP",
        title="Ziel innerhalb der Kerze",
        days=_TARGET_DAYS,
        steps={0: _PROTECTED},
        expected_equal=True,
        reason="Beide füllen zum Zielpreis, wenn das Hoch ihn erreicht.",
    ),
    Case(
        key="2c",
        group="SL/TP",
        title="Gap durch den Stop",
        days=(
            flat("100"),
            (("100", "101", "99", "100"),),
            (("85", "87", "80", "86"),),
            flat("86"),
        ),
        steps={0: _PROTECTED},
        expected_equal=False,
        reason=(
            "V1 füllt einen Gap zum Stop-Preis (90). Backtrader füllt zum "
            "Open (85), also schlechter und realistischer."
        ),
    ),
    Case(
        key="2d",
        group="SL/TP",
        title="Stop und Ziel in derselben Tageskerze",
        days=(
            flat("100"),
            (("100", "101", "99", "100"),),
            (("100", "125", "85", "100"),),
            flat("100"),
        ),
        steps={0: _PROTECTED},
        expected_equal=True,
        reason=(
            "Gleiches Ergebnis aus verschiedenen Gründen: V1 wählt nach Regel "
            "den Stop, Backtrader prüft die Orders in Einreichungsreihenfolge, "
            "und der Stop wurde vor dem Ziel eingereicht."
        ),
    ),
    Case(
        key="2e",
        group="SL/TP",
        title="Stop schon in der Einstiegskerze erreicht",
        days=(
            flat("100"),
            (("100", "101", "88", "95"),),
            flat("95"),
            flat("95"),
            flat("95"),
        ),
        steps={0: _PROTECTED, 2: Step(exit=True)},
        expected_equal=False,
        reason=(
            "V1 prüft SL/TP ab dem Einstieg in derselben Kerze. Backtrader "
            "aktiviert die Bracket-Kinder erst mit der nächsten Kerze."
        ),
    ),
    Case(
        key="3",
        group="Trailing",
        title="Trailing Stop mit Abstand 5",
        days=(
            flat("100"),
            (("100", "104", "99", "103"),),
            (("103", "107", "102", "104"),),
            (("104", "105", "100", "101"),),
            (("101", "102", "96", "97"),),
            flat("97"),
        ),
        steps={0: Step(enter=True, trail="5")},
        expected_equal=False,
        reason=(
            "V1 zieht nach dem Tageshoch nach und startet beim Einstiegs-Open. "
            "Backtrader zieht nach dem Schlusskurs nach und startet beim "
            "Schluss der Einstiegskerze. V1 stoppt deshalb früher und höher."
        ),
    ),
    Case(
        key="4a",
        group="4H-Intrabar",
        title="Ziel vor Stop, auf 4H-Kerzen aufgelöst",
        days=_INTRABAR_DAYS,
        steps={0: _INTRABAR_ENTRY},
        use_4h=True,
        expected_equal=True,
        reason=(
            "V1 löst die Tageskerze über 4H auf. Backtrader läuft direkt auf "
            "4H und entscheidet an der letzten 4H-Kerze des Tages. Beide sehen "
            "das Ziel um 08:00 vor dem Stop um 12:00."
        ),
    ),
    Case(
        key="4b",
        group="4H-Intrabar",
        title="Dieselbe Situation nur mit Tageskerzen",
        days=_INTRABAR_DAYS,
        steps={0: _INTRABAR_ENTRY},
        expected_equal=True,
        reason=(
            "Ohne 4H wählen beide den Stop: V1 nach der konservativen Regel, "
            "Backtrader nach der Einreichungsreihenfolge. Das Ergebnis "
            "unterscheidet sich von 4a."
        ),
    ),
    Case(
        key="5a",
        group="Commission/Slippage",
        title="Kosten auf Market-Orders, Backtrader angeglichen",
        days=_BUY_SELL_DAYS,
        steps={0: Step(enter=True), 2: Step(exit=True)},
        costs=_COSTS,
        expected_equal=True,
        reason=(
            "Mit eigener CommInfo und Slippage auf das Open "
            "(slip_open, slip_out) rechnen beide gleich. Backtrader kennt "
            "keinen Spread; er wird der Slippage zugeschlagen."
        ),
    ),
    Case(
        key="5b",
        group="Commission/Slippage",
        title="Kosten auf einem Stop",
        days=_STOP_DAYS,
        steps={0: _PROTECTED},
        costs=_COSTS,
        expected_equal=True,
        reason="Beide verschlechtern den Stop-Preis um Spread und Slippage.",
    ),
    Case(
        key="5c",
        group="Commission/Slippage",
        title="Kosten auf einem Ziel",
        days=_TARGET_DAYS,
        steps={0: _PROTECTED},
        costs=_COSTS,
        expected_equal=False,
        reason=(
            "V1 verschlechtert auch den Zielpreis um Spread und Slippage. "
            "Backtrader füllt eine Limit-Order innerhalb der Kerze ohne "
            "Slippage."
        ),
    ),
    Case(
        key="5d",
        group="Commission/Slippage",
        title="Kosten auf Market-Orders, Backtrader-Standard",
        days=(
            flat("100"),
            (("102", "102", "101", "101.5"),),
            (("105", "106", "104", "105"),),
            (("107", "108", "107", "107.5"),),
            flat("108"),
        ),
        steps={0: Step(enter=True), 2: Step(exit=True)},
        costs=_COSTS,
        backtrader_slippage_defaults=True,
        expected_equal=False,
        reason=(
            "Mit dem Standard slip_out=False begrenzt Backtrader die Slippage "
            "auf Hoch und Tief der Kerze. Ist das Open zugleich das Hoch "
            "(Kauf) oder das Tief (Verkauf), entfällt sie. V1 rechnet sie "
            "immer voll."
        ),
    ),
)
