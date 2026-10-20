"""Builder endpoints: catalog, program check, and a stored builder run."""

import json
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.domain.assets.asset import Asset, AssetType
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.storage import open_storage

_ASSET = Asset(
    asset_id=AssetId.parse("asset-sie"),
    symbol="SIE",
    name="Siemens",
    asset_type=AssetType.STOCK,
    currency=Currency.parse("EUR"),
)

_CLOSE = {"type": "price", "field": "close", "offset": 0}
_PROGRAM = {
    "ir_version": 1,
    "body": [
        {
            "type": "if",
            "condition": {
                "type": "compare",
                "op": ">",
                "left": _CLOSE,
                "right": {"type": "param", "name": "level"},
            },
            "then": [
                {
                    "type": "set_stop",
                    "price": {
                        "type": "arith",
                        "op": "-",
                        "left": _CLOSE,
                        "right": {"type": "const", "value": "10"},
                    },
                    "trail": None,
                },
                {"type": "buy"},
            ],
            "else": [],
        }
    ],
}
_PARAMETERS = [
    {
        "name": "level",
        "kind": "decimal",
        "default": "95",
        "minimum": "50",
        "maximum": "150",
        "step": "5",
    }
]


def _bar(day: int, close: str) -> Bar:
    return Bar(
        asset_id=_ASSET.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2024, 1, day, tzinfo=timezone.utc),
        open=Money.of("100", "EUR"),
        high=Money.of("110", "EUR"),
        low=Money.of("100", "EUR"),
        close=Money.of(close, "EUR"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.SPLIT,
        source="synthetic",
    )


def _client(tmp_path) -> TestClient:
    storage = open_storage(tmp_path)
    storage.assets.insert(_ASSET)
    storage.write_bars((_bar(1, "100"), _bar(2, "110")))
    return TestClient(create_app(storage))


def _run(**changes) -> dict:
    body = {
        "asset_id": "asset-sie",
        "strategy": "builder",
        "sizing": {"method": "fixed_units", "units": "1"},
        "costs": {"preset": "zero"},
        "program": _PROGRAM,
        "builder_parameters": _PARAMETERS,
    }
    body.update(changes)
    return body


def test_catalog_lists_the_building_blocks(tmp_path) -> None:
    with _client(tmp_path) as client:
        catalog = client.get("/builder/catalog").json()

    assert catalog["price_fields"] == ["open", "high", "low", "close"]
    macd = next(item for item in catalog["indicators"] if item["kind"] == "macd")
    assert [arg["name"] for arg in macd["args"]] == ["fast", "slow", "signal"]
    assert ">" in catalog["compare_ops"]


def test_check_returns_the_canonical_text(tmp_path) -> None:
    with _client(tmp_path) as client:
        result = client.post(
            "/builder/check", json={"program": _PROGRAM, "parameters": _PARAMETERS}
        ).json()

    assert result["valid"] is True
    assert result["problems"] == []
    assert json.loads(result["text"]) == _PROGRAM


def test_check_reports_problems_with_paths(tmp_path) -> None:
    program = json.loads(json.dumps(_PROGRAM))
    program["body"][0]["then"][0]["price"]["right"]["value"] = "0"
    program["body"][0]["then"][0]["price"]["op"] = "/"
    parameters = [*_PARAMETERS, {"name": "unused", "kind": "boolean", "default": "x"}]
    with _client(tmp_path) as client:
        result = client.post(
            "/builder/check", json={"program": program, "parameters": parameters}
        ).json()
        broken = client.post(
            "/builder/check", json={"program": {"ir_version": 1, "body": [{}]}}
        ).json()

    assert result["valid"] is False
    assert {
        "path": "parameters[1]",
        "message": "a boolean default is true or false",
    } in (result["problems"])
    assert broken["valid"] is False
    assert broken["text"] is None
    assert broken["problems"][0]["path"] == "program"


def test_check_finds_ir_problems_in_a_valid_space(tmp_path) -> None:
    program = json.loads(json.dumps(_PROGRAM))
    program["body"][0]["then"][0]["price"]["op"] = "/"
    program["body"][0]["then"][0]["price"]["right"]["value"] = "0"
    with _client(tmp_path) as client:
        result = client.post(
            "/builder/check", json={"program": program, "parameters": _PARAMETERS}
        ).json()

    paths = {problem["path"] for problem in result["problems"]}
    assert result["valid"] is False
    assert any(path.startswith("body[0].then[0].price") for path in paths)


def test_builder_run_is_stored_with_its_program(tmp_path) -> None:
    with _client(tmp_path) as client:
        created = client.post("/backtests", json=_run())
        assert created.status_code == 200, created.text
        body = created.json()
        listed = client.get("/backtests").json()

    run = body["run"]
    assert run["strategy_name"] == "builder"
    assert run["strategy_version"].startswith("ir1-")
    assert run["sizing_stop"] is None
    assert run["protection_stop"] is None
    assert run["metrics"]["net_profit"] == "10"
    source = json.loads(run["strategy_source"])
    assert source["parameters"] == {"level": "95"}
    assert source["program"] == _PROGRAM
    assert listed[0]["strategy_source"] == run["strategy_source"]


def test_builder_run_rejects_invalid_requests(tmp_path) -> None:
    broken = json.loads(json.dumps(_PROGRAM))
    broken["body"][0]["condition"]["right"]["name"] = "missing"
    with _client(tmp_path) as client:
        with_stop = client.post(
            "/backtests",
            json=_run(sizing={"method": "fixed_units", "units": "1", "stop": "90"}),
        )
        invalid = client.post("/backtests", json=_run(program=broken))
        no_program = client.post("/backtests", json=_run(program=None))
        v1_with_program = client.post(
            "/backtests",
            json=_run(strategy="protected_entry", parameters={"stop": "90"}),
        )

    assert with_stop.status_code == 422
    assert invalid.status_code == 422
    assert "unknown parameter: missing" in invalid.text
    assert no_program.status_code == 422
    assert v1_with_program.status_code == 422


def test_v1_runs_keep_an_empty_source(tmp_path) -> None:
    with _client(tmp_path) as client:
        created = client.post(
            "/backtests",
            json={
                "asset_id": "asset-sie",
                "strategy": "protected_entry",
                "parameters": {"stop": "90"},
                "sizing": {"method": "fixed_units", "units": "1"},
                "costs": {"preset": "zero"},
            },
        ).json()

    assert created["run"]["strategy_source"] is None
