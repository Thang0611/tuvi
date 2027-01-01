from typing import Any

import pytest
from fastapi.testclient import TestClient

from apps.api.main import create_app
from apps.api.settings import Settings
from src.domain.tool_error import ToolError
from src.domain.tools import TOOLS
from tests.unit.test_api import config  # noqa: F401

HEADERS = {"X-Tuvi-Preview": "1", "X-Forwarded-Proto": "https"}


def echo(payload: dict[str, Any]) -> dict[str, Any]:
    if "bad" in payload:
        raise ToolError("Sửa ô này.", "bad")
    return payload


def test_a_tool_answers_refuses_and_is_not_there(
    config: Settings,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(TOOLS, "thu", echo)
    client = TestClient(create_app(config))
    assert client.post("/v1/tools/thu", json={"a": 1}, headers=HEADERS).json() == {"a": 1}
    refused = client.post("/v1/tools/thu", json={"bad": 1}, headers=HEADERS)
    assert refused.status_code == 422
    assert (refused.json()["field"], refused.json()["message"]) == ("bad", "Sửa ô này.")
    assert client.post("/v1/tools/khac", json={}, headers=HEADERS).status_code == 404
    assert client.post("/v1/tools/thu", json=[1], headers=HEADERS).status_code == 422
    # Another site cannot send the header, and plain HTTP is turned away.
    assert client.post("/v1/tools/thu", json={}).status_code == 403
