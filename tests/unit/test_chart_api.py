"""Chart guest routes. Never include user input or object identifiers in diagnostics."""

import json
import secrets
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from apps.api.main import create_app
from apps.api.settings import Settings
from src.domain.chart import RULES_VERSION
from tests.unit import test_api as api

client = api.client
config = api.config
SOLAR = api.SOLAR

CHARTS = "/v1/charts"
POST = {"X-Tuvi-Preview": "1", "Idempotency-Key": str(uuid4())}
CREATE = {
    "preview_id": str(uuid4()),
    "expected_rules_version": RULES_VERSION,
    "confirmed": True,
}


def test_setting(config: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    # Charts are on by default while the product is in development.
    assert config.chart_enabled
    monkeypatch.setenv("CHART_ENABLED", "0")
    assert not Settings.load().chart_enabled
    monkeypatch.setenv("CHART_ENABLED", "1")
    assert Settings.load().chart_enabled
    monkeypatch.setenv("CHART_ENABLED", "true")
    with pytest.raises(ValueError):
        Settings.load()


@pytest.mark.parametrize("enabled", [True, False])
def test_chart_preview_switch(config: Settings, enabled: bool) -> None:
    from unittest.mock import AsyncMock, patch

    health = AsyncMock()
    health.db.save_preview.return_value = (uuid4(), datetime(2030, 1, 1, tzinfo=UTC), True)
    settings = config.model_copy(update={"chart_enabled": enabled})
    changes: tuple[dict[str, Any], ...] = (
        {},
        {"sex": "male"},
        {"target_year": 2026},
        {"date": "1968-02-29", "target_year": 2026},
        {"time": {"kind": "estimated", "local": "00:00"}},
        {"time": {"kind": "branch", "branch": "ty_late"}},
        {"time": {"kind": "unknown"}},
    )
    with (
        patch("apps.api.main.connect", return_value=health),
        TestClient(create_app(settings), base_url="https://testserver") as guest,
    ):
        for change in changes:
            r = guest.post(CHARTS + "/preview", headers=POST, json={**SOLAR, **change})
            assert r.status_code == 200
            # Only a missing birth hour, or the switch, stops a chart from being created.
            known_hour = change.get("time", {}).get("kind") != "unknown"
            assert r.json()["can_create"] is (enabled and known_hour)
            assert r.json()["rules_version"] == RULES_VERSION
            assert "chưa được chuyên gia đối chứng" in r.json()["warnings"][0]


def test_guest_boundary(client: TestClient) -> None:
    path = CHARTS + "/" + str(uuid4())
    assert client.get(path).status_code == 403
    assert client.post(CHARTS, headers=POST, json=CREATE).status_code == 403
    client.base_url = "https://testserver"
    for headers in ({"Idempotency-Key": str(uuid4())}, {**POST, "Content-Type": "text/plain"}):
        assert client.post(CHARTS, headers=headers, json=CREATE).status_code == 403
    for response in (client.get(path), client.post(CHARTS, headers=POST, json=CREATE)):
        assert response.status_code == 404 and response.json()["code"] == "NOT_FOUND"
        assert response.json()["request_id"] == response.headers["x-request-id"]
        assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "change",
    [
        {"confirmed": False},
        {"confirmed": 1},
        {"confirmed": "true"},
        {"preview_id": uuid4().hex},
        {"preview_id": 123},
        {"owner_id": "private"},
        {"expected_rules_version": []},
        {"expected_rules_version": ""},
    ],
)
def test_strict_creation(client: TestClient, change: dict[str, Any]) -> None:
    r = client.post("https://testserver" + CHARTS, headers=POST, json={**CREATE, **change})
    assert r.status_code == 422 and r.json()["code"] == "VALIDATION_ERROR"
    assert "private" not in r.text


def test_strict_ids(client: TestClient) -> None:
    client.base_url = "https://testserver"
    assert client.get(CHARTS + "/" + uuid4().hex).status_code == 422
    for headers in (
        [("X-Tuvi-Preview", "1")],
        [("X-Tuvi-Preview", "1"), ("Idempotency-Key", uuid4().hex)],
        [*POST.items(), ("Idempotency-Key", str(uuid4()))],
    ):
        assert client.post(CHARTS, headers=headers, json=CREATE).status_code == 422


def test_chart_failure_and_logs(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    client.base_url = "https://testserver"
    db = client.app.state.health.db  # type: ignore[attr-defined]
    db.read_chart.side_effect = TimeoutError("PRIVATE")
    db.create_chart.side_effect = OSError("PRIVATE")
    key = secrets.token_hex(32)
    client.cookies.set("tuvi_guest", key)
    ident = str(uuid4())
    for response in (
        client.get(CHARTS + "/" + ident),
        client.post(CHARTS, headers=POST, json=CREATE),
    ):
        assert response.status_code == 503 and response.headers["retry-after"] == "5"
        assert response.json()["code"] == "CHART_UNAVAILABLE"
        assert "PRIVATE" not in response.text
    logs = [r.message for r in caplog.records if r.name == "tuvi.request"]
    assert {json.loads(msg)["route"] for msg in logs} >= {CHARTS, CHARTS + "/{id}"}
    for marker in (key, ident, CREATE["preview_id"], POST["Idempotency-Key"], "PRIVATE"):
        assert str(marker) not in "".join(logs)


def test_production_serves_guest_charts_over_https_only(config: Settings) -> None:
    from unittest.mock import AsyncMock, patch

    settings = config.model_copy(update={"environment": "production"})
    path = CHARTS + "/" + str(uuid4())
    with (
        patch("apps.api.main.connect", return_value=AsyncMock()),
        TestClient(create_app(settings), base_url="https://testserver") as guest,
    ):
        # Past the gate, a visitor without a session is told that nothing is there.
        for scheme, status in (("https", 404), ("http", 403)):
            guest.base_url = f"{scheme}://testserver"
            assert guest.post(CHARTS, headers=POST, json=CREATE).status_code == status
            for part in ("", "/periods?year=2026", "/overview"):
                assert guest.get(path + part).status_code == status, (scheme, part)


def test_upgrade_expires_s02_cookie(client: TestClient) -> None:
    client.base_url = "https://testserver"
    client.cookies.set(
        "tuvi_guest", secrets.token_hex(32), domain="testserver.local", path=CHARTS + "/preview"
    )
    db = client.app.state.health.db  # type: ignore[attr-defined]
    db.save_preview.return_value = (uuid4(), datetime(2030, 1, 1, tzinfo=UTC), True)
    response = client.post(CHARTS + "/preview", headers=POST, json=SOLAR)
    assert response.status_code == 200
    assert [c.path for c in client.cookies.jar if c.name == "tuvi_guest"] == [CHARTS]


def test_local_http_is_opt_in_and_issues_a_dev_cookie(config: Settings) -> None:
    from unittest.mock import AsyncMock, patch

    health = AsyncMock()
    health.db.save_preview.return_value = (uuid4(), datetime(2030, 1, 1, tzinfo=UTC), True)
    for environment, flag, status in (
        ("local", False, 403),
        ("local", True, 200),
        ("test", True, 403),
        ("production", True, 403),
    ):
        settings = config.model_copy(update={"environment": environment, "dev_http_enabled": flag})
        with (
            patch("apps.api.main.connect", return_value=health),
            TestClient(create_app(settings), base_url="http://127.0.0.1") as browser,
        ):
            assert browser.post(CHARTS + "/preview", headers=POST, json=SOLAR).status_code == 403
            response = browser.post(
                CHARTS + "/preview",
                headers={**POST, "X-Forwarded-Proto": "http"},
                json=SOLAR,
            )
            assert response.status_code == status
            if status == 200:
                cookie = response.headers["set-cookie"]
                assert "HttpOnly" in cookie and "SameSite=strict" in cookie
                assert "Secure" not in cookie
