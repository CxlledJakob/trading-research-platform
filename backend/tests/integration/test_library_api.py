"""Strategy library: versions, clone, archive, and runs of saved versions."""

import json

from fastapi.testclient import TestClient
from test_builder_api import _PARAMETERS, _PROGRAM, _client, _run


def _create(client: TestClient, name: str = "Schwelle") -> dict:
    created = client.post(
        "/library",
        json={
            "name": name,
            "program": _PROGRAM,
            "parameters": _PARAMETERS,
            "notes": "erste",
        },
    )
    assert created.status_code == 200, created.text
    return created.json()


def _changed() -> dict:
    program = json.loads(json.dumps(_PROGRAM))
    program["body"][0]["then"][0]["price"]["right"]["value"] = "5"
    return program


def test_python_strategies_are_listed_read_only(tmp_path) -> None:
    with _client(tmp_path) as client:
        library = client.get("/library").json()

    assert {item["name"] for item in library["python"]} == {
        "sma_cross",
        "protected_entry",
    }
    assert library["strategies"] == []


def test_versions_append_and_stay_fixed(tmp_path) -> None:
    with _client(tmp_path) as client:
        created = _create(client)
        strategy_id = created["strategy_id"]
        unchanged = client.post(
            f"/library/{strategy_id}/versions",
            json={"program": _PROGRAM, "parameters": _PARAMETERS},
        )
        second = client.post(
            f"/library/{strategy_id}/versions",
            json={"program": _changed(), "parameters": _PARAMETERS, "notes": "enger"},
        ).json()
        listed = client.get("/library").json()["strategies"]

    assert created["latest_version"] == 1
    assert created["versions"][0]["program"] == _PROGRAM
    assert created["versions"][0]["parameters"][0]["name"] == "level"
    assert unchanged.status_code == 422
    assert "no change against version 1" in unchanged.text
    assert [v["version"] for v in second["versions"]] == [1, 2]
    assert second["versions"][0]["program"] == _PROGRAM
    assert second["versions"][1]["notes"] == "enger"
    assert listed[0]["latest_version"] == 2
    assert listed[0]["versions"] == []


def test_invalid_programs_are_not_saved(tmp_path) -> None:
    broken = json.loads(json.dumps(_PROGRAM))
    broken["body"][0]["condition"]["right"]["name"] = "missing"
    with _client(tmp_path) as client:
        rejected = client.post(
            "/library",
            json={"name": "Kaputt", "program": broken, "parameters": _PARAMETERS},
        )
        blank = client.post(
            "/library",
            json={"name": "  ", "program": _PROGRAM, "parameters": _PARAMETERS},
        )
        listed = client.get("/library").json()["strategies"]

    assert rejected.status_code == 422
    assert "unknown parameter: missing" in rejected.text
    assert blank.status_code == 422
    assert listed == []


def test_clone_starts_a_new_strategy(tmp_path) -> None:
    with _client(tmp_path) as client:
        original = _create(client)
        strategy_id = original["strategy_id"]
        client.post(
            f"/library/{strategy_id}/versions",
            json={"program": _changed(), "parameters": _PARAMETERS},
        )
        clone = client.post(
            f"/library/{strategy_id}/clone", json={"version": 1, "name": "Kopie"}
        ).json()
        missing = client.post(
            f"/library/{strategy_id}/clone", json={"version": 9, "name": "Nichts"}
        )

    assert clone["strategy_id"] != strategy_id
    assert clone["name"] == "Kopie"
    assert clone["latest_version"] == 1
    assert clone["versions"][0]["program"] == _PROGRAM
    assert clone["versions"][0]["notes"] == "Kopie von Schwelle v1"
    assert missing.status_code == 404


def test_archive_hides_and_restore_returns(tmp_path) -> None:
    with _client(tmp_path) as client:
        strategy_id = _create(client)["strategy_id"]
        archived = client.post(f"/library/{strategy_id}/archive").json()
        hidden = client.get("/library").json()["strategies"]
        shown = client.get("/library", params={"archived": True}).json()["strategies"]
        blocked = client.post(
            f"/library/{strategy_id}/versions",
            json={"program": _changed(), "parameters": _PARAMETERS},
        )
        restored = client.post(f"/library/{strategy_id}/restore").json()
        unknown = client.post("/library/nope/archive")

    assert archived["archived"] is True
    assert hidden == []
    assert [item["strategy_id"] for item in shown] == [strategy_id]
    assert blocked.status_code == 422
    assert restored["archived"] is False
    assert unknown.status_code == 404


def test_examples_are_added_once_and_can_be_optimized(tmp_path) -> None:
    with _client(tmp_path) as client:
        first = client.post("/library/examples").json()
        again = client.post("/library/examples").json()
        listed = client.get("/library").json()["strategies"]
        counts = {
            item["name"]: client.post(
                "/optimizations/check",
                json={
                    "strategy_id": item["strategy_id"],
                    "version": 1,
                    "asset_id": "asset-sie",
                    "data_mode": "full",
                    "metric": "net_profit",
                    "direction": "maximize",
                    "sizing": {"method": "fixed_units", "units": "1"},
                    "costs": {"preset": "zero"},
                },
            ).json()["candidates"]
            for item in listed
        }
        runs = [
            client.post(
                "/backtests",
                json={
                    "asset_id": "asset-sie",
                    "strategy": "builder",
                    "sizing": {"method": "fixed_units", "units": "1"},
                    "costs": {"preset": "zero"},
                    "library_strategy_id": item["strategy_id"],
                    "library_version": 1,
                },
            ).status_code
            for item in listed
        ]

    assert runs == [200, 200, 200]
    assert len(first["created"]) == 3
    assert again["created"] == []
    assert counts == {
        "Beispiel: SMA-Trendfolge": 140,
        "Beispiel: RSI-Rebound": 75,
        "Beispiel: MACD mit Trendfilter": 162,
    }


def test_run_of_a_saved_version_names_it(tmp_path) -> None:
    with _client(tmp_path) as client:
        strategy_id = _create(client)["strategy_id"]
        body = _run(library_strategy_id=strategy_id, library_version=1)
        del body["program"], body["builder_parameters"]
        created = client.post("/backtests", json=body)
        assert created.status_code == 200, created.text
        draft = client.post("/backtests", json=_run()).json()
        mixed = client.post(
            "/backtests", json=_run(library_strategy_id=strategy_id, library_version=1)
        )
        half = client.post(
            "/backtests",
            json={**body, "library_version": None},
        )
        unknown = client.post("/backtests", json={**body, "library_version": 7})

    run = created.json()["run"]
    assert run["library_strategy_id"] == strategy_id
    assert run["library_version"] == 1
    assert json.loads(run["strategy_source"])["program"] == _PROGRAM
    assert run["metrics"]["net_profit"] == "10"
    assert draft["run"]["library_strategy_id"] is None
    assert draft["run"]["strategy_source"] == run["strategy_source"]
    assert mixed.status_code == 422
    assert half.status_code == 422
    assert unknown.status_code == 404
