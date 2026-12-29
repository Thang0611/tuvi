import json
import logging
import secrets
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from apps.api.main import create_app
from apps.api.settings import Settings


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    for key in ("api", "redis", "status_admin", "status_viewer"):
        (tmp_path / key).write_text(secrets.token_hex(32) + "\n")
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("BUILD_SHA", "a" * 40)
    monkeypatch.setenv("APP_ENV", "test")
    return Settings.load()


@pytest.fixture
def client(config: Settings) -> Iterator[TestClient]:
    with patch("apps.api.main.connect", return_value=AsyncMock()) as connect:
        app = create_app(config)

        @app.get("/broken")
        async def broken() -> None:
            raise RuntimeError("SECRET_EXCEPTION")

        with TestClient(app) as session:
            yield session
        connect.return_value.close.assert_awaited_once()


def test_settings(config: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    assert config.api.get_secret_value() not in repr(config)
    monkeypatch.setenv("BUILD_SHA", "invalid")
    with pytest.raises(ValueError):
        Settings.load()


def test_missing_auth_secret(config: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    (Path(os.environ["SECRETS_DIR"]) / "status_admin").unlink()
    with pytest.raises(ValueError):
        Settings.load()


def test_live(client: TestClient) -> None:
    request_id = str(uuid4())
    r = client.get("/health/live", headers={"X-Request-ID": request_id})
    assert r.status_code == 200 and r.json() == {"status": "alive"}
    assert r.headers["X-Request-ID"] == request_id
    assert r.headers["cache-control"] == "no-store"
    client.app.state.health.readiness.assert_not_called()  # type: ignore[attr-defined]


@pytest.mark.parametrize(("url", "status"), [("/broken", 500), ("/SECRET_PATH", 404)])
def test_redaction(
    client: TestClient, caplog: pytest.LogCaptureFixture, url: str, status: int
) -> None:
    caplog.set_level(logging.INFO, logger="tuvi.request")
    r = client.get(
        url + "?token=SECRET_QUERY",
        headers={
            "Authorization": "Basic SECRET_AUTH",
            "X-Request-ID": "SECRET_ID",
            "Cookie": "key=SECRET_COOKIE",
        },
    )
    assert r.status_code == status
    assert str(UUID(r.headers["x-request-id"])) == r.json()["request_id"]
    assert "SECRET" not in caplog.text + r.text
    row = json.loads(
        next(record.message for record in caplog.records if record.name == "tuvi.request")
    )
    assert row["request_id"] == r.headers["x-request-id"] and row["status_code"] == status
    assert row["duration_ms"] >= 0


def test_method(client: TestClient) -> None:
    response = client.post("/health/live")
    assert response.status_code == 405
    assert "GET" in response.headers["allow"]


@pytest.mark.parametrize("code", [None, "DEPENDENCY_UNAVAILABLE", "SCHEMA_NOT_READY"])
def test_readiness(client: TestClient, code: str | None) -> None:
    probe = client.app.state.health  # type: ignore[attr-defined]
    probe.readiness.return_value = code
    result = client.get("/health/ready")
    assert result.headers["cache-control"] == "no-store"
    if code:
        assert result.status_code == 503 and result.headers["retry-after"] == "5"
        assert result.json() == {"status": "not_ready", "code": code}
    else:
        assert result.status_code == 200 and result.json() == {"status": "ready"}
    probe.services.assert_not_called()


STATUS = "/v1/internal/status"


def test_status_contract(config: Settings, client: TestClient) -> None:
    import yaml
    from jsonschema import Draft202012Validator, FormatChecker

    spec = yaml.safe_load(Path("contracts/openapi.yaml").read_text())
    app = create_app(config)
    assert app.openapi() == spec
    assert {r.path for r in app.routes if isinstance(r, APIRoute)} == set(spec["paths"])
    probe = client.app.state.health  # type: ignore[attr-defined]
    probe.services.return_value = json.loads(Path("contracts/examples/internal.json").read_text())[
        "services"
    ]
    requests = [
        (None, 401),
        ("Basic !!!", 401),
        ("Bearer anonymous", 401),
        (basic("admin", "wrong"), 401),
        (basic("admin", config.status_viewer.get_secret_value()), 401),
        (basic("viewer", config.status_viewer.get_secret_value()), 403),
        (basic("admin", config.status_admin.get_secret_value()), 200),
    ]
    for credential, expected in requests:
        headers = {"Authorization": credential} if credential else {}
        r = client.get(STATUS, headers=headers)
        assert r.status_code == expected
        schema = spec["paths"][STATUS]["get"]["responses"][str(expected)]["content"][
            "application/json"
        ]["schema"]
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(r.json())
        if expected == 401:
            assert r.headers["www-authenticate"] == 'Basic realm="tuvi-internal"'
        if expected == 200:
            assert r.json()["build"] == {"commit": config.build, "environment": "test"}
            assert r.json()["status"] == "degraded"
    probe.services.assert_awaited_once()


def basic(name: str, password: str) -> str:
    from base64 import b64encode

    return "Basic " + b64encode(f"{name}:{password}".encode()).decode()


def test_staging_requires_https(config: Settings) -> None:
    app = create_app(config.model_copy(update={"environment": "staging"}))
    with patch("apps.api.main.connect", return_value=AsyncMock()), TestClient(app) as session:
        headers = {
            "Authorization": basic("admin", config.status_admin.get_secret_value()),
            "X-Forwarded-Proto": "https",
        }
        assert session.get(STATUS, headers=headers).status_code == 403
