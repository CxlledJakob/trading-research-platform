"""TPE over a finite grid: reproducible, new candidates, and better than chance."""

from decimal import Decimal

from app.domain.research.parameters import Parameter, ParameterSet, ParameterSpace
from app.domain.research.tpe import TpeSampler, good_count


def _space() -> ParameterSpace:
    return ParameterSpace(
        (
            Parameter.integer("fast", 10, 1, 50),
            Parameter.decimal("level", "0.5", "0", "5", "0.1"),
            Parameter.boolean("filter", True),
            Parameter.integer("fixed", 3, 1, 9, optimizer_enabled=False),
        )
    )


def _loss(values: ParameterSet) -> float:
    """Best at fast = 37, level = 3.3, filter = False."""
    data = values.as_dict()
    penalty = 0.0 if data["filter"] is False else 25.0
    return (
        (data["fast"] - 37) ** 2
        + 100 * float(data["level"] - Decimal("3.3")) ** 2
        + (penalty)
    )


def _run(seed: int, budget: int, batch: int = 8) -> list[tuple[ParameterSet, float]]:
    sampler = TpeSampler(_space(), seed)
    history: list[tuple[ParameterSet, float | None]] = []
    taken: list[ParameterSet] = []
    while len(taken) < budget:
        proposals = sampler.propose(history, taken, min(batch, budget - len(taken)))
        taken.extend(proposals)
        history.extend((values, _loss(values)) for values in proposals)
    return [(values, loss) for values, loss in history if loss is not None]


def test_good_group_follows_optuna_default() -> None:
    assert [good_count(n) for n in (1, 10, 11, 100, 400)] == [1, 1, 2, 10, 25]


def test_same_seed_gives_the_same_search() -> None:
    first = [values for values, _ in _run(7, 40)]
    again = [values for values, _ in _run(7, 40)]
    other = [values for values, _ in _run(8, 40)]

    assert first == again
    assert first != other


def test_candidates_are_new_and_on_the_grid() -> None:
    space = _space()
    found = [values for values, _ in _run(3, 120)]

    assert len(set(found)) == 120
    for values in found:
        space.validate(values)
        assert values.as_dict()["fixed"] == 3


def test_search_beats_random_sampling() -> None:
    searched = [min(loss for _, loss in _run(seed, 120)) for seed in range(5)]
    random_only = []
    for seed in range(5):
        sampler = TpeSampler(_space(), seed, startup=10_000)
        taken: list[ParameterSet] = []
        taken.extend(sampler.propose([], taken, 120))
        random_only.append(min(_loss(values) for values in taken))

    assert sorted(searched)[2] < sorted(random_only)[2]
    assert min(searched) < 5


def test_a_nearly_full_space_still_finds_new_candidates() -> None:
    space = ParameterSpace(
        (Parameter.integer("a", 1, 1, 4), Parameter.boolean("b", True))
    )
    sampler = TpeSampler(space, 0, startup=2)
    history: list[tuple[ParameterSet, float | None]] = []
    taken: list[ParameterSet] = []
    for _ in range(8):
        proposal = sampler.propose(history, taken, 1)[0]
        taken.append(proposal)
        history.append((proposal, None))

    assert set(taken) == set(space.candidates())
