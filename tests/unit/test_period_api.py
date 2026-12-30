"""S04 guest period requests with synthetic snapshots and opaque errors."""

import json
import logging
import secrets
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

from apps.api.main import create_app
from apps.api.settings import Settings
from src.application.charts import ChartError
from tests.unit import test_api as api

client = api.client
config = api.config

CHART = "/v1/charts/" + str(uuid4())
PERIODS = CHART + "/periods"


@pytest.mark.parametrize(
    "query",
    [
        "",
        "?year=",
        "?year=1899",
        "?year=2101",
        "?year=02027",
        "?year=2027.0",
        "?year=2027&year=2028",
        "?year=2027&x=PRIVATE",
    ],
)
def test_period_year_is_strict(client: TestClient, query: str) -> None:
    response = client.get("https://testserver" + PERIODS + query)
    assert response.status_code == 422 and response.json()["code"] == "VALIDATION_ERROR"
    assert "PRIVATE" not in response.text
    client.app.state.health.db.read_chart.assert_not_called()  # type: ignore[attr-defined]


def test_period_guest_transport_and_id(client: TestClient) -> None:
    query = "?year=2027"
    assert client.get(PERIODS + query).status_code == 403
    client.base_url = "https://testserver"
    assert client.get(PERIODS + query).status_code == 404
    assert client.get("/v1/charts/invalid/periods" + query).status_code == 422
    client.app.state.health.db.read_chart.assert_not_called()  # type: ignore[attr-defined]


def test_period_access_and_recovery(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="tuvi.request")
    client.base_url = "https://testserver"
    token = secrets.token_hex(32)
    client.cookies.set("tuvi_guest", token)
    db = client.app.state.health.db  # type: ignore[attr-defined]
    chart = json.loads(Path("contracts/examples/chart.json").read_text())
    del chart["chart_version_id"]
    db.read_chart.side_effect = [
        ChartError("NOT_FOUND"),
        ChartError("PREVIEW_EXPIRED"),
        TimeoutError("PRIVATE"),
        chart,
        chart,
        chart,
        chart,
        chart,
    ]
    for status, code in [(404, "NOT_FOUND"), (410, "PREVIEW_EXPIRED"), (503, "CHART_UNAVAILABLE")]:
        response = client.get(PERIODS + "?year=2027")
        assert response.status_code == status
        assert response.json()["code"] == code
        assert response.json()["request_id"] == response.headers["x-request-id"]
        assert response.headers["cache-control"] == "no-store"
        if status == 503:
            assert response.headers["retry-after"] == "5"
        assert "PRIVATE" not in response.text

    spec = client.app.openapi()  # type: ignore[attr-defined]
    schema = spec["paths"]["/v1/charts/{id}/periods"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    year_ids = set()
    for year in (2026, 2027, 2028):
        response = client.get(PERIODS, params={"year": year})
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        data = response.json()
        validator.validate(data)
        assert data["chart_version_id"] == CHART.split("/")[-1] and data["year"] == year
        year_ids.add(data["period_id"])
        secret, chart_id = db.read_chart.await_args.args
        assert secret == token and str(chart_id) == CHART.split("/")[-1]
    # The example was born in the lunar year 2023: other years are outside its life span.
    for year in (2022, 1990):
        response = client.get(PERIODS, params={"year": year})
        assert response.status_code == 422 and response.json()["code"] == "YEAR_OUT_OF_RANGE"
        assert response.headers["cache-control"] == "no-store"
    assert len(year_ids) == 3 and db.read_chart.await_count == 8
    assert {json.loads(row.message)["route"] for row in caplog.records} >= {
        "/v1/charts/{id}/periods"
    }
    assert token not in caplog.text and CHART not in caplog.text and "PRIVATE" not in caplog.text


def test_period_flag_keeps_chart_reads(config: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHART_PERIODS_ENABLED", "0")
    health = AsyncMock()
    health.db.read_chart.return_value = {}
    with (
        patch("apps.api.main.connect", return_value=health),
        TestClient(create_app(config), base_url="https://testserver") as guest,
    ):
        guest.cookies.set("tuvi_guest", secrets.token_hex(32))
        response = guest.get(PERIODS + "?year=2027")
        assert response.status_code == 403 and response.json()["code"] == "FORBIDDEN"
        health.db.read_chart.assert_not_called()
        assert guest.get(CHART).status_code == 200
