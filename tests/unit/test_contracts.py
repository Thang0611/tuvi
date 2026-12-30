import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate

ROOT = Path(__file__).resolve().parents[2] / "contracts"


def schema(name: str) -> dict[str, Any]:
    return dict(yaml.safe_load((ROOT / name).read_text()))


def test_openapi() -> None:
    spec = schema("openapi.yaml")
    validate(spec)
    preview = "/v1/charts/preview"
    charts = "/v1/charts"
    expected = {
        charts: {"201", "403", "404", "409", "410", "422", "503"},
        charts + "/{id}": {"200", "403", "404", "410", "422", "503"},
        charts + "/{id}/periods": {"200", "403", "404", "410", "422", "503"},
        preview: {"200", "403", "422", "503"},
        preview + "/delete": {"200", "403", "404", "410", "422", "503"},
        "/v1/examples/default": {"200", "404", "503"},
        "/v1/pages/{slug}": {"200", "404", "503"},
        "/health/live": {"200"},
        "/health/ready": {"200", "503"},
        "/v1/internal/status": {"200", "401", "403"},
    }
    assert set(spec["paths"]) == set(expected)
    for path, codes in expected.items():
        post = path.startswith(preview) or path == charts
        op = spec["paths"][path]["post" if post else "get"]
        assert bool(op["security"]) == path.startswith(("/v1/internal", charts))
        if path == charts:
            assert op["security"] == [{"previewHeader": [], "guestSession": []}]
            assert op["parameters"][0]["name"] == "Idempotency-Key"
            assert op["parameters"][0]["required"]
        if path in {charts + "/{id}", charts + "/{id}/periods"}:
            assert op["security"] == [{"guestSession": []}]
        if path == charts + "/{id}/periods":
            assert op["parameters"][1] == {
                "name": "year",
                "in": "query",
                "required": True,
                "schema": {"type": "integer", "enum": [2026, 2027, 2028]},
            }
        if post:
            inputs = op["requestBody"]["content"]["application/json"]
            check = Draft202012Validator(inputs["schema"], format_checker=FormatChecker())
            for item in inputs["examples"].values():
                example = json.loads((ROOT / item["externalValue"]).read_text())
                check.validate(example)
                assert not check.is_valid({**example, "owner_id": "unknown"})
        assert set(op["responses"]) == codes
        for code, response in op["responses"].items():
            headers = response["headers"]
            assert {"Cache-Control", "X-Request-ID"} <= headers.keys()
            if code == "503":
                assert headers["Retry-After"]["schema"]["const"] == 5
            body = response["content"]["application/json"]
            validator = Draft202012Validator(body["schema"], format_checker=FormatChecker())
            examples = body["examples"]
            for item in examples.values():
                data = json.loads((ROOT / item["externalValue"]).read_text())
                validator.validate(data)
                assert not validator.is_valid({**data, "dsn": "must not be exposed"})
                assert not validator.is_valid({})
            if code == "503" and path == "/health/ready":
                assert set(examples) == {"database", "schema"}


def test_probe() -> None:
    doc = schema("events/worker-probe.v1.json")
    Draft202012Validator.check_schema(doc)
    validator = Draft202012Validator(doc, format_checker=FormatChecker())
    event = doc["examples"][0]
    validator.validate(event)
    for invalid in (
        {"id": "bad"},
        {"sent_at": "today"},
        {"ttl_seconds": 0},
        {"type": "worker.probe.v2"},
        {"dob": "private"},
    ):
        assert not validator.is_valid({**event, **invalid})


@pytest.mark.parametrize("missing", ["api", "database", "redis", "worker"])
def test_internal_status_requires_all_services(missing: str) -> None:
    status = schema("openapi.yaml")["paths"]["/v1/internal/status"]
    body = status["get"]["responses"]["200"]["content"]["application/json"]
    data = json.loads((ROOT / "examples/internal.json").read_text())
    del data["services"][missing]
    assert not Draft202012Validator(body["schema"]).is_valid(data)
