"""Grid optimizer: preview, limits, jobs, ranking, and opening a candidate."""

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from test_builder_api import _ASSET, _PARAMETERS, _PROGRAM

from app.api.app import create_app
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import open_storage
from app.infrastructure.storage.optimizations import StoredJob

_CLOSES = ("100", "110", "90", "120", "130", "95", "140", "150", "100", "160")
_TICK = timedelta(microseconds=1)


def _day(day: int) -> datetime:
    return datetime(2024, 1, day, tzinfo=timezone.utc)


def _bar(day: int, close: str) -> Bar:
    price = Decimal(close)
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=_day(day),
        open=Money.of(close, "EUR"),
        high=Money.of(price + 5, "EUR"),
        low=Money.of(price - 5, "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def _client(
    tmp_path, workers: int = 1, closes: tuple[str, ...] = _CLOSES
) -> TestClient:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    storage.write_bars(
        tuple(_bar(day, close) for day, close in enumerate(closes, start=1))
    )
    return TestClient(create_app(storage, optimizer_workers=workers))


def _strategy(
    client: TestClient, parameters: list | None = None, program: dict | None = None
) -> str:
    created = client.post(
        "/library",
        json={
            "name": "Schwelle",
            "program": _PROGRAM if program is None else program,
            "parameters": _PARAMETERS if parameters is None else parameters,
        },
    )
    assert created.status_code == 200, created.text
    return created.json()["strategy_id"]


def _term(metric: str, direction: str = "maximize", weight: str = "1") -> dict:
    return {"metric": metric, "direction": direction, "weight": weight}


def _grid(strategy_id: str, **changes) -> dict:
    body = {
        "strategy_id": strategy_id,
        "version": 1,
        "asset_id": "asset-sie",
        "data_mode": "train",
        "ranges": [],
        "objective": [_term("net_profit")],
        "sizing": {"method": "fixed_units", "units": "1"},
        "costs": {"preset": "zero"},
    }
    body.update(changes)
    return body


def _finished(client: TestClient, job_id: str) -> dict:
    assert client.app.state.optimizer.wait_idle(120)
    return client.get(f"/optimizations/{job_id}").json()


def test_check_reports_candidates_and_the_period(tmp_path) -> None:
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        train = client.post("/optimizations/check", json=_grid(strategy_id)).json()
        full = client.post(
            "/optimizations/check", json=_grid(strategy_id, data_mode="full")
        ).json()
        narrowed = client.post(
            "/optimizations/check",
            json=_grid(
                strategy_id,
                ranges=[
                    {"name": "level", "minimum": "90", "maximum": "120", "step": "10"}
                ],
            ),
        ).json()

    assert train["candidates"] == 21
    assert train["limit"] == 5000
    assert train["daily_bars"] == 6
    assert datetime.fromisoformat(train["period_start"]) == _day(1)
    assert datetime.fromisoformat(train["period_end"]) == _day(7) - _TICK
    assert datetime.fromisoformat(train["holdout_start"]) == _day(7)
    assert full["daily_bars"] == 10
    assert datetime.fromisoformat(full["period_end"]) == _day(11) - _TICK
    assert full["holdout_start"] is None
    assert narrowed["candidates"] == 4


def test_check_rejects_ranges_outside_the_version_and_the_limit(tmp_path) -> None:
    wide = [
        {
            "name": "level",
            "kind": "decimal",
            "default": "95",
            "minimum": "0",
            "maximum": "6000",
            "step": "1",
        }
    ]
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        wide_id = _strategy(client, wide)
        off_grid = client.post(
            "/optimizations/check",
            json=_grid(strategy_id, ranges=[{"name": "level", "step": "2.5"}]),
        )
        single = client.post(
            "/optimizations/check",
            json=_grid(strategy_id, ranges=[{"name": "level", "enabled": False}]),
        )
        too_many = client.post("/optimizations/check", json=_grid(wide_id))
        metric = client.post(
            "/optimizations/check", json=_grid(strategy_id, objective=[_term("luck")])
        )
        version = client.post(
            "/optimizations/check", json=_grid(strategy_id, version=3)
        )
        jobs = client.get("/optimizations").json()

    assert off_grid.status_code == 422
    assert "leave the grid" in off_grid.text
    assert single.status_code == 422
    assert "at least two candidates" in single.text
    assert too_many.status_code == 422
    assert "6001 candidates exceed the limit of 5000" in too_many.text
    assert metric.status_code == 422
    assert version.status_code == 404
    assert jobs == []


def test_job_ranks_candidates_and_opens_one_as_backtest(tmp_path) -> None:
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        started = client.post("/optimizations", json=_grid(strategy_id))
        assert started.status_code == 200, started.text
        job = _finished(client, started.json()["job_id"])
        best = job["top"][0]
        opened = client.post(
            f"/optimizations/{job['job_id']}/candidates/{best['candidate']}/backtest"
        )
        missing = client.post(f"/optimizations/{job['job_id']}/candidates/99/backtest")
        listed = client.get("/optimizations").json()

    assert job["status"] == "done"
    assert job["total"] == job["done"] == 21
    assert job["strategy_name"] == "Schwelle"
    assert job["failed_candidates"] == 0
    assert len(job["top"]) == 5
    profits = [Decimal(c["metrics"]["net_profit"]) for c in job["top"]]
    assert profits == sorted(profits, reverse=True)
    assert set(best["metrics"]) >= {"net_profit", "sharpe", "max_drawdown"}
    assert opened.status_code == 200, opened.text
    run = opened.json()["run"]
    assert Decimal(run["metrics"]["net_profit"]) == profits[0]
    assert run["library_strategy_id"] == strategy_id
    assert run["library_version"] == 1
    assert json.loads(run["strategy_source"])["parameters"] == best["values"]
    assert datetime.fromisoformat(run["period_end"]) < _day(7)
    assert missing.status_code == 404
    assert [item["job_id"] for item in listed] == [job["job_id"]]
    assert listed[0]["top"] == []


def test_minimize_reverses_the_ranking(tmp_path) -> None:
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        started = client.post(
            "/optimizations",
            json=_grid(
                strategy_id,
                data_mode="full",
                objective=[_term("net_profit", "minimize")],
            ),
        ).json()
        job = _finished(client, started["job_id"])

    profits = [Decimal(c["metrics"]["net_profit"]) for c in job["top"]]
    assert profits == sorted(profits)
    assert job["data_mode"] == "full"
    assert job["split"] is None
    assert job["recommendation"]["basis"] == "plateau"


def test_worker_processes_match_the_inline_result(tmp_path) -> None:
    ranges = [{"name": "level", "minimum": "90", "maximum": "120", "step": "10"}]
    results = []
    for workers, folder in ((1, "inline"), (2, "pool")):
        with _client(tmp_path / folder, workers) as client:
            strategy_id = _strategy(client)
            started = client.post(
                "/optimizations", json=_grid(strategy_id, ranges=ranges)
            ).json()
            job = _finished(client, started["job_id"])
        assert job["status"] == "done", job["error"]
        results.append(
            sorted((c["candidate"], c["values"], c["metrics"]) for c in job["top"])
        )

    assert results[0] == results[1]
    assert len(results[0]) == 4


def _searched(client: TestClient, job_id: str) -> list[tuple[int, str]]:
    rows = client.app.state.storage.optimizations.candidates(job_id)
    return [(row.candidate, row.parameters) for row in rows]


def test_tpe_runs_the_budget_reproducibly(tmp_path) -> None:
    body_changes = {"algorithm": "tpe", "budget": 12, "seed": 5}
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        preview = client.post(
            "/optimizations/check", json=_grid(strategy_id, **body_changes)
        ).json()
        first = client.post(
            "/optimizations", json=_grid(strategy_id, **body_changes)
        ).json()
        second = client.post(
            "/optimizations", json=_grid(strategy_id, **body_changes)
        ).json()
        job = _finished(client, first["job_id"])
        searched = _searched(client, first["job_id"])
        repeated = _searched(client, second["job_id"])

    assert preview["algorithm"] == "tpe"
    assert preview["candidates"] == 12
    assert preview["grid_size"] == 21
    assert job["status"] == "done"
    assert job["total"] == job["done"] == 12
    assert job["algorithm"] == "tpe"
    assert job["seed"] == 5
    assert job["random_seed"] is False
    assert len({parameters for _, parameters in searched}) == 12
    assert searched == repeated


def test_tpe_with_a_random_seed_stores_it(tmp_path) -> None:
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        started = client.post(
            "/optimizations",
            json=_grid(strategy_id, algorithm="tpe", budget=10, seed=None),
        ).json()
        job = _finished(client, started["job_id"])

    assert job["random_seed"] is True
    assert isinstance(job["seed"], int)
    assert job["done"] == 10


def test_a_budget_covering_the_grid_runs_the_grid(tmp_path) -> None:
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        preview = client.post(
            "/optimizations/check",
            json=_grid(strategy_id, algorithm="tpe", budget=30, seed=0),
        ).json()
        too_small = client.post(
            "/optimizations/check",
            json=_grid(strategy_id, algorithm="tpe", budget=1),
        )
        grid_budget = client.post(
            "/optimizations/check", json=_grid(strategy_id, budget=10)
        )

    assert preview["algorithm"] == "grid"
    assert preview["requested_algorithm"] == "tpe"
    assert preview["candidates"] == 21
    assert too_small.status_code == 422
    assert "between 2 and 5000" in too_small.text
    assert grid_budget.status_code == 422


def test_tpe_does_not_depend_on_the_worker_count(tmp_path) -> None:
    body = {"algorithm": "tpe", "budget": 12, "seed": 9}
    results = []
    for workers, folder in ((1, "inline"), (2, "pool")):
        with _client(tmp_path / folder, workers) as client:
            strategy_id = _strategy(client)
            started = client.post(
                "/optimizations", json=_grid(strategy_id, **body)
            ).json()
            job = _finished(client, started["job_id"])
            results.append(_searched(client, started["job_id"]))
        assert job["status"] == "done", job["error"]

    assert results[0] == results[1]


def test_objective_and_constraints_rank_and_recommend(tmp_path) -> None:
    objective = [_term("net_profit", weight="2"), _term("max_drawdown", "minimize")]
    constraints = [{"metric": "trade_count", "bound": ">=", "limit": "1"}]
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        started = client.post(
            "/optimizations",
            json=_grid(strategy_id, objective=objective, constraints=constraints),
        )
        assert started.status_code == 200, started.text
        job = _finished(client, started.json()["job_id"])
        stored = client.app.state.storage.optimizations.get(job["job_id"])

    top = job["top"]
    scores = [Decimal(item["score"]) for item in top]
    valid = [item["valid"] for item in top]
    assert job["objective"] == [
        {"metric": "net_profit", "direction": "maximize", "weight": "2"},
        {"metric": "max_drawdown", "direction": "minimize", "weight": "1"},
    ]
    assert job["constraints"] == [
        {"metric": "trade_count", "bound": ">=", "limit": "1"}
    ]
    assert valid == sorted(valid, reverse=True)
    for flag in (True, False):
        part = [s for s, v in zip(scores, valid, strict=True) if v is flag]
        assert part == sorted(part, reverse=True)
    assert all(Decimal(0) <= s <= Decimal(1) for s in scores)
    for item in top:
        trades = Decimal(item["metrics"]["trade_count"])
        assert item["constraints"] == ["satisfied" if trades >= 1 else "violated"]
    assert job["valid_candidates"] >= 1
    recommended = job["recommendation"]
    assert recommended["basis"] == "validation"
    assert recommended["candidate"] in [
        item["candidate"] for item in top if item["valid"]
    ]
    assert all(item["validation_metrics"] is not None for item in top)
    assert job["split"]["train_bars"] == 6
    assert job["split"]["validation_bars"] == 2
    assert job["split"]["test_bars"] == 2
    assert json.loads(stored.config)["objective"][0]["weight"] == "2"


def test_no_valid_candidate_gives_no_recommendation(tmp_path) -> None:
    impossible = [{"metric": "trade_count", "bound": ">=", "limit": "1000"}]
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        started = client.post(
            "/optimizations", json=_grid(strategy_id, constraints=impossible)
        ).json()
        job = _finished(client, started["job_id"])

    assert len(job["top"]) == 5
    assert not any(item["valid"] for item in job["top"])
    assert job["valid_candidates"] == 0
    assert job["recommendation"] is None


def test_bad_objectives_and_constraints_are_rejected(tmp_path) -> None:
    twice = [
        {"metric": "trade_count", "bound": ">=", "limit": "1"},
        {"metric": "trade_count", "bound": ">=", "limit": "2"},
    ]
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        answers = [
            client.post("/optimizations/check", json=_grid(strategy_id, **change))
            for change in (
                {"objective": []},
                {"objective": [_term("sharpe", weight="0")]},
                {"objective": [_term("sharpe", weight="viel")]},
                {"objective": [_term("sharpe"), _term("sharpe", "minimize")]},
                {"constraints": twice},
                {"constraints": [{"metric": "luck", "bound": "<=", "limit": "1"}]},
                {"constraints": [{"metric": "sharpe", "bound": "<=", "limit": "x"}]},
            )
        ]

    assert [answer.status_code for answer in answers] == [422] * 7
    assert "at least one term" in answers[0].text
    assert "positive" in answers[1].text
    assert "once" in answers[3].text
    assert "at most one bound" in answers[4].text


def test_candidate_points_follow_the_score(tmp_path) -> None:
    ranges = [{"name": "level", "minimum": "90", "maximum": "120", "step": "10"}]
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        started = client.post(
            "/optimizations", json=_grid(strategy_id, ranges=ranges)
        ).json()
        job = _finished(client, started["job_id"])
        points = client.get(f"/optimizations/{job['job_id']}/candidates").json()
        missing = client.get("/optimizations/missing/candidates")

    order = [
        (Decimal(point["score"]), point["valid"], point["candidate"])
        for point in points
    ]
    assert len(points) == 4
    assert order == sorted(order, key=lambda item: (not item[1], -item[0], item[2]))
    assert points[0]["candidate"] == job["top"][0]["candidate"]
    assert points[0]["valid"] is True
    assert "level" in points[0]["values"]
    assert missing.status_code == 404


def test_holdout_opens_once_for_the_recommendation(tmp_path) -> None:
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        started = client.post("/optimizations", json=_grid(strategy_id)).json()
        job = _finished(client, started["job_id"])
        early = client.post(f"/optimizations/{job['job_id']}/holdout")
        assert early.status_code == 200, early.text
        again = client.post(f"/optimizations/{job['job_id']}/holdout").json()
        full = client.post(
            "/optimizations", json=_grid(strategy_id, data_mode="full")
        ).json()
        full_job = _finished(client, full["job_id"])
        blocked = client.post(f"/optimizations/{full_job['job_id']}/holdout")

    opened = early.json()
    assert opened["oos"]["candidate"] == job["recommendation"]["candidate"]
    assert opened["oos"]["error"] is None
    assert "net_profit" in opened["oos"]["metrics"]
    assert again["oos"] == opened["oos"]
    assert blocked.status_code == 422
    assert "no locked holdout" in blocked.text
    assert datetime.fromisoformat(job["split"]["test_start"]) == _day(9)


def test_unfinished_jobs_fail_after_a_restart(tmp_path) -> None:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    with TestClient(create_app(storage, optimizer_workers=1)) as client:
        strategy_id = _strategy(client)
    storage = open_storage(tmp_path)
    storage.optimizations.insert(
        StoredJob(
            job_id="job-1",
            strategy_id=strategy_id,
            strategy_version=1,
            asset_id="asset-sie",
            data_mode="train",
            period_start=_day(1),
            period_end=_day(7),
            config=json.dumps(
                {"direction": "maximize", "metric": "net_profit", "ranges": []}
            ),
            status="running",
            total=21,
            done=3,
            error=None,
            created_at=_day(1),
            finished_at=None,
        )
    )
    with TestClient(create_app(storage, optimizer_workers=1)) as client:
        job = client.get("/optimizations/job-1").json()

    assert job["status"] == "failed"
    assert job["error"] == "interrupted by a restart"
    assert job["done"] == 3
    assert job["objective"] == [
        {"metric": "net_profit", "direction": "maximize", "weight": "1"}
    ]
    assert job["constraints"] == []
    assert job["walk_forward"] is None
    assert job["monte_carlo"] is None
    assert job["edge"] is None


def test_walk_forward_stays_outside_the_locked_test(tmp_path) -> None:
    closes = tuple(str(100 + day) for day in range(15))
    ranges = [{"name": "level", "minimum": "90", "maximum": "120", "step": "10"}]
    with _client(tmp_path, closes=closes) as client:
        strategy_id = _strategy(client)
        started = client.post(
            "/optimizations", json=_grid(strategy_id, ranges=ranges)
        ).json()
        job = _finished(client, started["job_id"])
        missing = client.post("/optimizations/missing/walk-forward")
        opened = client.post(f"/optimizations/{job['job_id']}/walk-forward")
        assert opened.status_code == 200, opened.text
        done = _finished(client, job["job_id"])
        again = client.post(f"/optimizations/{job['job_id']}/walk-forward").json()
        points = client.get(f"/optimizations/{job['job_id']}/candidates").json()

    walk = done["walk_forward"]
    assert missing.status_code == 404
    assert walk["status"] == "done"
    assert (walk["train_bars"], walk["oos_bars"]) == (6, 2)
    assert len(walk["folds"]) == 3
    holdout = datetime.fromisoformat(job["split"]["test_start"])
    scores: list[Decimal] = []
    previous_end = None
    for fold in walk["folds"]:
        assert fold["error"] is None
        assert fold["oos_error"] is None
        assert "level" in fold["values"]
        assert fold["oos_metrics"]["net_profit"] is not None
        start = datetime.fromisoformat(fold["test_start"])
        end = datetime.fromisoformat(fold["test_end"])
        assert end < holdout
        if previous_end is not None:
            assert previous_end + _TICK == start
        previous_end = end
        scores.append(Decimal(fold["oos_score"]))
    mean = sum(scores, Decimal(0)) / len(scores)
    assert Decimal(walk["mean_oos_score"]) == mean.quantize(Decimal("0.0001"))
    assert again["walk_forward"] == walk
    assert len(points) == 4


def test_walk_forward_rejects_a_short_section(tmp_path) -> None:
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        started = client.post("/optimizations", json=_grid(strategy_id)).json()
        job = _finished(client, started["job_id"])
        blocked = client.post(f"/optimizations/{job['job_id']}/walk-forward")

    assert blocked.status_code == 422
    assert "at least 10" in blocked.text


def test_walk_forward_reruns_tpe_on_the_full_period(tmp_path) -> None:
    ranges = [{"name": "level", "minimum": "50", "maximum": "150", "step": "5"}]
    with _client(tmp_path) as client:
        strategy_id = _strategy(client)
        started = client.post(
            "/optimizations",
            json=_grid(
                strategy_id,
                data_mode="full",
                algorithm="tpe",
                budget=4,
                seed=7,
                ranges=ranges,
            ),
        ).json()
        job = _finished(client, started["job_id"])
        opened = client.post(f"/optimizations/{job['job_id']}/walk-forward")
        assert opened.status_code == 200, opened.text
        done = _finished(client, job["job_id"])
        points = client.get(f"/optimizations/{job['job_id']}/candidates").json()

    walk = done["walk_forward"]
    assert job["algorithm"] == "tpe"
    assert job["total"] == 4
    assert walk["status"] == "done"
    assert (walk["train_bars"], walk["oos_bars"]) == (4, 2)
    assert [fold["error"] for fold in walk["folds"]] == [None, None, None]
    assert len(points) == 4


_ROUND_TRIP = {
    "ir_version": 1,
    "body": [
        {
            "type": "if",
            "condition": {
                "type": "compare",
                "op": ">",
                "left": {"type": "price", "field": "close", "offset": 0},
                "right": {"type": "param", "name": "level"},
            },
            "then": [{"type": "buy"}],
            "else": [{"type": "close"}],
        }
    ],
}


def test_monte_carlo_bootstraps_the_recommended_candidate(tmp_path) -> None:
    ranges = [{"name": "level", "minimum": "100", "maximum": "110", "step": "10"}]
    with _client(tmp_path) as client:
        strategy_id = _strategy(client, program=_ROUND_TRIP)
        started = client.post(
            "/optimizations",
            json=_grid(strategy_id, data_mode="full", ranges=ranges),
        ).json()
        job = _finished(client, started["job_id"])
        before = client.get("/backtests").json()
        missing = client.post("/optimizations/missing/monte-carlo")
        opened = client.post(f"/optimizations/{job['job_id']}/monte-carlo")
        assert opened.status_code == 200, opened.text
        done = client.get(f"/optimizations/{job['job_id']}").json()
        again = client.post(f"/optimizations/{job['job_id']}/monte-carlo").json()
        after = client.get("/backtests").json()

    monte = done["monte_carlo"]
    ending = monte["ending"]
    assert missing.status_code == 404
    assert monte["candidate"] == job["recommendation"]["candidate"]
    assert monte["error"] is None
    assert monte["simulations"] == 5000
    assert monte["trades"] >= 2
    assert Decimal(ending["minimum"]) <= Decimal(ending["p05"])
    assert Decimal(ending["p05"]) <= Decimal(ending["p50"])
    assert Decimal(ending["p50"]) <= Decimal(ending["p95"])
    assert Decimal(ending["p95"]) <= Decimal(ending["maximum"])
    assert Decimal(0) <= Decimal(monte["loss_probability"]) <= Decimal(1)
    assert sum(item["count"] for item in monte["bins"]) == 5000
    assert again["monte_carlo"] == monte
    assert after == before


def test_edge_randomizes_the_signs_of_the_recommended_candidate(tmp_path) -> None:
    ranges = [{"name": "level", "minimum": "100", "maximum": "110", "step": "10"}]
    with _client(tmp_path) as client:
        strategy_id = _strategy(client, program=_ROUND_TRIP)
        started = client.post(
            "/optimizations",
            json=_grid(strategy_id, data_mode="full", ranges=ranges),
        ).json()
        job = _finished(client, started["job_id"])
        before = client.get("/backtests").json()
        missing = client.post("/optimizations/missing/edge")
        opened = client.post(f"/optimizations/{job['job_id']}/edge")
        assert opened.status_code == 200, opened.text
        done = client.get(f"/optimizations/{job['job_id']}").json()
        again = client.post(f"/optimizations/{job['job_id']}/edge").json()
        after = client.get("/backtests").json()

    edge = done["edge"]
    null_ending = edge["null_ending"]
    assert missing.status_code == 404
    assert edge["candidate"] == job["recommendation"]["candidate"]
    assert edge["error"] is None
    assert edge["simulations"] == 5000
    assert edge["trades"] >= 2
    Decimal(edge["observed"])
    assert Decimal(null_ending["minimum"]) <= Decimal(null_ending["p50"])
    assert Decimal(null_ending["p50"]) <= Decimal(null_ending["maximum"])
    assert Decimal(0) <= Decimal(edge["at_least_as_good"]) <= Decimal(1)
    assert sum(item["count"] for item in edge["bins"]) == 5000
    assert again["edge"] == edge
    assert after == before


def test_a_finished_run_can_be_saved_once_as_an_experiment(tmp_path) -> None:
    ranges = [{"name": "level", "minimum": "100", "maximum": "110", "step": "10"}]
    with _client(tmp_path) as client:
        strategy_id = _strategy(client, program=_ROUND_TRIP)
        started = client.post(
            "/optimizations",
            json=_grid(strategy_id, data_mode="full", ranges=ranges),
        ).json()
        job = _finished(client, started["job_id"])
        before = client.get("/backtests").json()
        missing = client.post("/experiments", json={"job_id": "missing"})
        saved = client.post("/experiments", json={"job_id": job["job_id"]})
        assert saved.status_code == 200, saved.text
        body = saved.json()
        again = client.post("/experiments", json={"job_id": job["job_id"]})
        listed = client.get("/experiments").json()
        updated = client.post(
            f"/experiments/{body['experiment_id']}",
            json={"name": body["name"], "notes": "Notiz", "tags": ["spaeter"]},
        )
        assert updated.status_code == 200, updated.text
        loaded = client.get(f"/experiments/{body['experiment_id']}").json()
        after = client.get("/backtests").json()

    assert missing.status_code == 404
    assert body["data_mode"] == "full"
    assert body["split_policy"] == "full_period"
    assert body["benchmark"] == "buy_and_hold"
    assert body["candidate"] == job["recommendation"]["candidate"]
    assert body["monte_loss"] is None
    assert body["edge_share"] is None
    assert body["walk_mean"] is None
    assert body["name"] == "Schwelle"
    assert again.status_code == 422
    assert any(item["experiment_id"] == body["experiment_id"] for item in listed)
    assert loaded["notes"] == "Notiz"
    assert loaded["tags"] == ["spaeter"]
    assert loaded["candidate"] == body["candidate"]
    assert loaded["score"] == body["score"]
    assert after == before
