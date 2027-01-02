import json
import logging
import secrets
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from apps.api.main import create_app, own_key
from apps.api.settings import Settings
from src.domain.chart import RULES_VERSION


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    for key in ("api", "redis", "status_admin", "status_viewer"):
        (tmp_path / key).write_text(secrets.token_hex(32) + "\n")
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("BUILD_SHA", "a" * 40)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.delenv("CHART_ENABLED", raising=False)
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


def test_status_contract(
    config: Settings, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    import yaml
    from jsonschema import Draft202012Validator, FormatChecker

    def routes(application: Any) -> set[str]:
        return {r.path for r in application.routes if isinstance(r, APIRoute)}

    spec = yaml.safe_load(Path("contracts/openapi.yaml").read_text())
    app = create_app(config)
    assert app.openapi() == spec
    # The contract documents the routes of accounts, staff, tickets and the shop, registered only on
    # opt-in.
    account = {
        path
        for path in spec["paths"]
        if path.startswith(
            (
                "/v1/auth/",
                "/v1/sessions",
                "/v1/me",
                "/v1/profiles",
                "/v1/readings",
                "/v1/admin/",
                "/v1/tickets",
                "/v1/threads",
                "/v1/products",
                "/v1/quotes",
                "/v1/orders",
                "/v1/grants/",
                "/v1/wallet",
                "/v1/payments/",
                "/v1/reports",
                "/v1/shares",
                "/v1/circles",
                "/v1/invitations/",
                "/v1/report-templates",
            )
        )
    }
    assert len(account) == 89
    # The tools need no account, so they answer here; they come from a router of their own.
    tools = {"/v1/tools/{tool}"}
    assert routes(app) == set(spec["paths"]) - account - tools
    assert client.post("/v1/tools/lich", json={}).status_code != 404
    calls = [
        (method.upper(), path.replace("{id}", str(uuid4())))
        for path in sorted(account)
        for method in spec["paths"][path]
        if method in {"get", "post", "put", "patch", "delete"}
    ]
    assert len(calls) == 105
    for method, path in calls:
        assert client.request(method, path).status_code == 404, (method, path)
    for name in ("profile_key", "ticket_key", "sepay_webhook"):
        (Path(os.environ["SECRETS_DIR"]) / name).write_text(secrets.token_hex(32) + "\n")
    (Path(os.environ["SECRETS_DIR"]) / "google_secret").write_text("made-up-secret\n")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "made-up.client")
    monkeypatch.setenv("SITE_URL", "https://example.test")
    monkeypatch.setenv("GOOGLE_ENABLED", "1")
    with pytest.raises(ValueError, match="GOOGLE_ENABLED"):
        create_app(config)
    monkeypatch.setenv("TICKETS_ENABLED", "1")
    monkeypatch.setenv("ACCOUNTS_ENABLED", "1")
    monkeypatch.setenv("ADMIN_ENABLED", "1")
    monkeypatch.setenv("SHOP_ACCOUNT_NUMBER", "0000000001")
    monkeypatch.setenv("SHOP_ACCOUNT_HOLDER", "TUVI THU NGHIEM")
    monkeypatch.setenv("SHOP_BANK_BIN", "970400")
    monkeypatch.setenv("SHOP_BANK_NAME", "Ngân hàng thử")
    with (
        patch("apps.api.main.connect", return_value=AsyncMock()),
        patch("apps.api.accounts.cleanup", new=AsyncMock()),
        patch("apps.api.tickets.cleanup", new=AsyncMock()),
        patch("apps.api.main.Usage.flush", new=AsyncMock()),
        TestClient(
            create_app(config.model_copy(update={"shop_enabled": True, "reports_enabled": True}))
        ) as enabled,
    ):
        # Registered, and refused over plain HTTP before a handler touches the database.
        # Only the prices and the templates are for everybody, like the sample chart.
        calls.remove(("GET", "/v1/products"))
        calls.remove(("GET", "/v1/report-templates"))
        for method, path in calls:
            # A shop where money is real has no button that counts as paying.
            expected = 404 if path.endswith("/pretend-payment") else 403
            assert enabled.request(method, path).status_code == expected, (method, path)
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


def test_production_requires_https(config: Settings) -> None:
    app = create_app(config.model_copy(update={"environment": "production"}))
    with patch("apps.api.main.connect", return_value=AsyncMock()), TestClient(app) as session:
        headers = {
            "Authorization": basic("admin", config.status_admin.get_secret_value()),
            "X-Forwarded-Proto": "https",
        }
        assert session.get(STATUS, headers=headers).status_code == 403


@pytest.mark.parametrize("slug", ["default", "unknown", "rieng-tu!"])
def test_unknown_page_is_not_an_example(client: TestClient, slug: str) -> None:
    r = client.get(f"/v1/pages/{slug}")
    assert r.status_code == 404
    assert r.json() == {"code": "NOT_FOUND", "request_id": r.headers["x-request-id"]}
    client.app.state.health.db.published.assert_not_awaited()  # type: ignore[attr-defined]


@pytest.mark.parametrize("slug", ["default", "rieng-tu"])
def test_published_only(client: TestClient, slug: str) -> None:
    path = "/v1/examples/default" if slug == "default" else "/v1/pages/" + slug
    store = client.app.state.health.db.published  # type: ignore[attr-defined]
    store.return_value = None
    assert client.get(path).status_code == 404
    palaces = [{"name": f"Cung {number}", "stars": []} for number in range(12)]
    payload = {"palaces": palaces} if slug == "default" else {"title": "Mẫu", "body": "Nội dung"}
    store.return_value = (2, payload)
    r = client.get(path + "?version=1")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    fields = {"is_example": True} if slug == "default" else {"slug": slug}
    assert r.json() == {**fields, **payload, "version": 2}
    store.assert_awaited_with(slug)
    assert client.post(path).status_code == 405
    for bad in [
        {**payload, "private": "SECRET"},
        {"palaces": palaces[:-1]},
        {"palaces": [palaces[0]] * 12},
        {"palaces": [*palaces[1:], {**palaces[0], "dob": "SECRET"}]},
        {"title": " ", "body": "SECRET"},
    ]:
        store.return_value = (2, bad)
        r = client.get(path)
        assert r.status_code == 503
        assert r.json() == {"code": "CONTENT_UNAVAILABLE", "request_id": r.headers["x-request-id"]}
        assert r.headers["retry-after"] == "5"
    store.side_effect = OSError("SECRET")
    r = client.get(path)
    assert r.status_code == 503 and "SECRET" not in r.text


@pytest.mark.parametrize("slug", ["default", "huong-dan"])
def test_public_response_matches_openapi(client: TestClient, slug: str) -> None:
    import yaml
    from jsonschema import Draft202012Validator, FormatChecker
    from sqlalchemy.exc import OperationalError

    root = Path("contracts")
    spec = yaml.safe_load((root / "openapi.yaml").read_text())
    path = "/v1/examples/default" if slug == "default" else "/v1/pages/{slug}"
    responses = spec["paths"][path]["get"]["responses"]
    fixture = responses["200"]["content"]["application/json"]["examples"]
    filename = next(iter(fixture.values()))["externalValue"]
    expected = json.loads((root / filename).read_text())
    payload = {k: v for k, v in expected.items() if k not in {"version", "slug", "is_example"}}
    store = client.app.state.health.db.published  # type: ignore[attr-defined]
    store.side_effect = [
        (expected["version"], payload),
        None,
        OperationalError(None, None, Exception("SECRET")),
        TimeoutError("SECRET"),
        (1, payload),
    ]
    for status in (200, 404, 503, 503, 200):
        r = client.get(path.format(slug=slug))
        assert r.status_code == status
        assert r.headers["cache-control"] == "no-store"
        assert "SECRET" not in r.text
        if status == 200:
            assert r.json() == expected
        else:
            assert r.json()["request_id"] == r.headers["x-request-id"]
        schema = responses[str(status)]["content"]["application/json"]["schema"]
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(r.json())


def test_public_content_limits(client: TestClient) -> None:
    store = client.app.state.health.db.published  # type: ignore[attr-defined]
    page = {"title": "T" * 200, "body": "ệ" * 20_000}
    label = "S" * 80
    palaces = [{"name": str(i), "stars": []} for i in range(11)]
    cases: list[tuple[str, dict[str, Any], list[dict[str, Any]]]] = [
        (
            "/v1/pages/don-vi",
            page,
            [
                {**page, "title": "T" * 201},
                {**page, "body": "ệ" * 20_001},
                {**page, "slug": "don-vi"},
            ],
        ),
        (
            "/v1/examples/default",
            {"palaces": [*palaces, {"name": label, "stars": [label] * 100}]},
            [
                {"palaces": [*palaces, {"name": label, "stars": stars}]}
                for stars in [[label] * 101, [label + "T"], ["  "], [9]]
            ],
        ),
    ]
    for url, valid, invalid in cases:
        for bad_version in [True, "1", 0, 2_147_483_648]:
            store.return_value = (bad_version, valid)
            assert client.get(url).status_code == 503
        for bad in [*invalid, {**valid, "version": 2}, {**valid, "is_example": False}]:
            store.return_value = (1, bad)
            assert client.get(url).status_code == 503
        store.return_value = (2_147_483_647, valid)
        assert client.get(url).status_code == 200


@pytest.mark.parametrize(
    "alias", [" Mệnh ", "Me\u0323\u0302nh", "Tài   Bạch", "Mệnh\ufeff", "Mệnh\u0085"]
)
def test_duplicate_display_name(client: TestClient, alias: str) -> None:
    names = ["Mệnh", "Tài Bạch", alias, *(f"Cung {i}" for i in range(4, 13))]
    store = client.app.state.health.db.published  # type: ignore[attr-defined]
    store.return_value = (1, {"palaces": [{"name": name, "stars": []} for name in names]})
    response = client.get("/v1/examples/default")
    assert response.status_code == 503
    assert response.json()["code"] == "CONTENT_UNAVAILABLE"


PREVIEW = "/v1/charts/preview"
HEADERS = {"X-Tuvi-Preview": "1", "X-Forwarded-Proto": "https"}
SOLAR = {
    "calendar": "solar",
    "date": "2023-01-22",
    "is_leap_month": False,
    "time": {"kind": "exact", "local": "01:00"},
    "zone": "Asia/Ho_Chi_Minh",
    "sex": "female",
    "target_year": 2027,
    "system": "tuvi",
}


@pytest.mark.parametrize(
    ("patch_fields", "field", "code"),
    [
        ({"date": "2023-04-31"}, "date", "INVALID_DATE"),
        ({"date": "1900-01-30"}, "date", "UNSUPPORTED_DATE"),
        ({"date": "2101-01-01"}, "date", "UNSUPPORTED_DATE"),
        ({"target_year": 2022}, "target_year", "VALIDATION_ERROR"),
        ({"time": {"kind": "estimated", "local": "24:00"}}, "time", "INVALID_TIME"),
        ({"time": {"kind": "unknown", "extra": 0}}, "time", "INVALID_TIME"),
        ({"zone": "UTC"}, "zone", "VALIDATION_ERROR"),
        ({"target_year": "2027"}, "target_year", "VALIDATION_ERROR"),
        ({"nickname": None}, "nickname", "VALIDATION_ERROR"),
        ({"nickname": "X" * 61}, "nickname", "VALIDATION_ERROR"),
        ({"nickname": " "}, "nickname", "VALIDATION_ERROR"),
        ({"context": {"work": "private"}}, "context", "VALIDATION_ERROR"),
        ({"context": {"extra": True}}, "context", "VALIDATION_ERROR"),
        ({"owner_id": "PRIVATE"}, "body", "VALIDATION_ERROR"),
    ],
)
def test_preview_invalid(
    client: TestClient, patch_fields: dict[str, Any], field: str, code: str
) -> None:
    result = client.post(PREVIEW, headers=HEADERS, json={**SOLAR, **patch_fields})
    assert result.status_code == 422
    assert result.json()["field"] == field and result.json()["code"] == code
    assert result.json()["request_id"] == result.headers["x-request-id"]
    assert "PRIVATE" not in result.text and "set-cookie" not in result.headers
    client.app.state.health.db.save_preview.assert_not_awaited()  # type: ignore[attr-defined]


def test_preview_headers_and_body(client: TestClient) -> None:
    for path in (PREVIEW, PREVIEW + "/delete"):
        for headers in (
            {},
            {"X-Tuvi-Preview": "1"},
            {"X-Forwarded-Proto": "https"},
            {**HEADERS, "Content-Type": "text/plain"},
        ):
            r = client.post(path, headers=headers, json=SOLAR)
            assert r.status_code == 403 and r.json()["code"] == "FORBIDDEN"
        for body in ("{", '{"a":1,"a":2}', "[]", " " * 9000):
            r = client.post(
                path, headers={**HEADERS, "Content-Type": "application/json"}, content=body
            )
            assert r.status_code == 422 and r.json()["field"] == "body"
        assert client.get(path).status_code == 405


def test_preview_content_and_expiry(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    from datetime import UTC, datetime

    db = client.app.state.health.db  # type: ignore[attr-defined]
    ident = uuid4()
    db.save_preview.return_value = (ident, datetime(2030, 1, 1, tzinfo=UTC), True)
    context = {"work": "other", "relationship": "single"}
    result = client.post(
        PREVIEW, headers=HEADERS, json={**SOLAR, "nickname": "QA_PRIVATE", "context": context}
    )
    assert result.status_code == 200 and "QA_PRIVATE" not in result.text
    assert result.json()["preview_id"] == str(ident) and result.json()["can_create"] is True
    assert result.json()["rules_version"] == RULES_VERSION
    assert result.json()["lunar"] == {"year": 2023, "month": 1, "day": 1, "is_leap_month": False}
    assert (
        result.json()["hour_branch"] == "suu"
        and result.json()["expires_at"] == "2030-01-01T00:00:00Z"
    )
    assert result.headers["cache-control"] == "no-store"
    cookie = result.headers["set-cookie"]
    assert all(
        token in cookie for token in ("HttpOnly", "Secure", "SameSite=strict", "Path=/v1/charts;")
    )
    key = result.cookies["tuvi_guest"]
    assert (
        len(bytes.fromhex(key)) == 32 and key not in caplog.text and "QA_PRIVATE" not in caplog.text
    )
    previous, fresh, data, nick, optional = db.save_preview.await_args.args
    assert previous is None and fresh == key and data["input"] == SOLAR
    assert data["result"]["hour_branch"] == "suu" and optional == context and nick == "QA_PRIVATE"
    url = PREVIEW + "/delete"
    payload = {"preview_id": str(ident)}
    assert client.post(url, headers=HEADERS, json=payload).status_code == 404
    db.delete_preview.assert_not_awaited()
    headers = {**HEADERS, "Cookie": "tuvi_guest=" + key}
    for state, status in [("missing", 404), ("expired", 410), ("deleted", 200)]:
        db.delete_preview.return_value = state
        r = client.post(url, headers=headers, json=payload)
        assert r.status_code == status
        db.delete_preview.assert_awaited_with(key, ident)
    assert r.json() == {"deleted": True}
    db.save_preview.side_effect = OSError("QA_PRIVATE")
    r = client.post(PREVIEW, headers=headers, json=SOLAR)
    assert r.status_code == 503 and r.headers["retry-after"] == "5"
    assert r.json()["code"] == "PREVIEW_UNAVAILABLE" and "QA_PRIVATE" not in r.text


def test_production_serves_guests_over_https_only(config: Settings) -> None:
    """The public site: previews work behind the TLS edge, nothing made for development does."""
    from datetime import UTC, datetime

    health = AsyncMock()
    health.db.save_preview.return_value = (uuid4(), datetime(2030, 1, 1, tzinfo=UTC), True)
    app = create_app(config.model_copy(update={"environment": "production"}))
    with patch("apps.api.main.connect", return_value=health), TestClient(app) as session:
        r = session.post(PREVIEW, headers=HEADERS, json=SOLAR)
        assert r.status_code == 200 and r.json()["can_create"] is True
        assert "Secure" in r.headers["set-cookie"]
        for scheme in ({}, {"X-Forwarded-Proto": "http"}):
            headers = {"X-Tuvi-Preview": "1", **scheme}
            for url in (PREVIEW, PREVIEW + "/delete"):
                assert session.post(url, headers=headers, json=SOLAR).status_code == 403
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert session.get(path).status_code == 404
        # Nobody else removes the drafts of guests once they expire.
        health.db.purge_previews.assert_awaited()


@pytest.mark.parametrize(
    ("flag", "message"),
    [("ACCOUNTS_ENABLED", "ACCOUNT_EMAILS"), ("DEV_HTTP_ENABLED", "DEV_HTTP_ENABLED")],
)
def test_production_refuses_what_is_only_for_trying_out(
    config: Settings, monkeypatch: pytest.MonkeyPatch, flag: str, message: str
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    create_app()
    monkeypatch.setenv(flag, "1")
    with pytest.raises(ValueError, match=message):
        create_app()


def test_the_contract_names_the_same_environments(
    config: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    import yaml

    spec = yaml.safe_load(Path("contracts/openapi.yaml").read_text())
    report = spec["paths"][STATUS]["get"]["responses"]["200"]["content"]["application/json"]
    names = report["schema"]["properties"]["build"]["properties"]["environment"]["enum"]
    assert names == ["local", "test", "production"]
    for name in names:
        monkeypatch.setenv("APP_ENV", name)
        assert Settings.load().environment == name
    monkeypatch.setenv("APP_ENV", "staging")
    with pytest.raises(ValueError):
        Settings.load()


def test_the_word_of_the_payment_gateway_may_be_its_own(
    config: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    drawn = "whsec_" + "aB3x" * 8
    for name, value, good in (
        ("sepay_webhook", "5e" * 32, True),
        ("sepay_webhook", drawn, True),
        ("sepay_webhook", drawn[:-1], False),
        ("sepay_webhook", drawn + " ", False),
        ("sepay_webhook", "aB3x" * 8, False),
        # No other key is anything but what we draw.
        ("profile_key", drawn, False),
    ):
        (tmp_path / name).write_text(value + "\n")
        if good:
            assert own_key(config, name) == value
            continue
        with pytest.raises(ValueError, match=f"^Invalid secret: {name}$") as caught:
            own_key(config, name)
        assert value not in str(caught.value)
