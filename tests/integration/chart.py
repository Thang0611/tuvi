"""S03 synthetic chart lifecycle via the public mTLS entrypoint of a fresh QA project."""

import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, HTTPSConnection
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from src.domain.chart import RULES_VERSION
from tests.integration.content import fixture_sql
from tests.integration.platform_edge import Edge

ROOT = Path(__file__).resolve().parents[2]
CHARTS = "/v1/charts"
PREVIEW = CHARTS + "/preview"


def exercise_chart(
    compose: Callable[..., str],
    edge: Edge,
    phase: Callable[[str], None],
    healthy: Callable[[], None],
    private: list[str],
    *,
    periods: bool = False,
) -> None:
    conn = HTTPConnection(edge.address, timeout=5)
    try:
        conn.request("GET", "/?qa-private-marker")
        response = conn.getresponse()
        assert response.status == 307
        assert response.getheader("Location") == f"https://{edge.address}/"
        assert response.getheader("Cache-Control") == "no-store"
        response.read()
        conn.request("GET", "/", headers={"Host": "example.invalid:8443"})
        response = conn.getresponse()
        assert response.status == 400 and not response.getheader("Location")
        assert json.loads(response.read()) == {"code": "HTTPS_REQUIRED"}
        conn.request("POST", CHARTS, body="{}", headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        assert response.status == 400 and not response.getheader("Location")
        assert json.loads(response.read()) == {"code": "HTTPS_REQUIRED"}
    finally:
        conn.close()

    edge.check("/", 403, role="", certificate=False)
    sql = fixture_sql(compose)
    birth = json.loads((ROOT / "contracts/examples/preview-solar.json").read_text())
    birth["nickname"] = "qa-private-marker"
    private.append(birth["date"])

    def request(
        path: str,
        expected: int,
        owner: str = "",
        data: dict[str, Any] | None = None,
        key: str = "",
    ) -> dict[str, Any]:
        headers = {"Cookie": owner}
        if key:
            headers["Idempotency-Key"] = key
        connection = HTTPSConnection(edge.address, context=edge.client, timeout=6)
        try:
            if data is None:
                connection.request("GET", path, headers=headers)
            else:
                headers.update({"Content-Type": "application/json", "X-Tuvi-Preview": "1"})
                connection.request("POST", path, json.dumps(data), headers)
            response = connection.getresponse()
            assert response.status == expected, (response.status, expected)
            assert response.getheader("Cache-Control") == "no-store"
            raw = response.read()
            assert b"qa-private-marker" not in raw
            result: dict[str, Any] = json.loads(raw)
            if expected >= 400:
                assert result["request_id"] == response.getheader("X-Request-ID")
            if path == PREVIEW and expected == 200 and not owner:
                jar = SimpleCookie()
                jar.load(response.getheader("Set-Cookie", ""))
                guest = jar["tuvi_guest"]
                assert guest["path"] == CHARTS and guest["secure"] and guest["httponly"]
                assert guest["samesite"].lower() == "strict"
                private.append(guest.value)
                result["cookie"] = "tuvi_guest=" + guest.value
            return result
        finally:
            connection.close()

    count = "SELECT count(*) FROM tuvi.chart_versions"
    assert sql(count) == "0"
    edge.check(CHARTS, 405, role="")
    for invalid_id in ("abc", "a.b", "foo~bar", "x%3Fy", "xx@yy"):
        invalid = request(CHARTS + "/" + invalid_id, 422)
        assert invalid["code"] == "VALIDATION_ERROR" and invalid["field"] == "body"
    a = request(PREVIEW, 200, data=birth)
    b = request(PREVIEW, 200, data=birth)
    owner = a.pop("cookie")
    other = b.pop("cookie")
    assert owner != other and a["can_create"] and a["rules_version"] == RULES_VERSION
    key = str(uuid4())
    private.extend([a["preview_id"], b["preview_id"], key])
    command = dict(
        preview_id=a["preview_id"], expected_rules_version=a["rules_version"], confirmed=True
    )
    request(CHARTS, 404, other, command, key)
    request(CHARTS, 422, owner, command)
    request(CHARTS, 422, owner, dict(command, confirmed=False), key)
    changed = dict(command, expected_rules_version="stale")
    assert request(CHARTS, 409, owner, changed, key)["code"] == "RULES_CHANGED"
    unknown = request(PREVIEW, 200, owner, dict(birth, time={"kind": "unknown"}))
    assert not unknown["can_create"]
    blocked = dict(
        command, preview_id=unknown["preview_id"], expected_rules_version=unknown["rules_version"]
    )
    assert request(CHARTS, 422, owner, blocked, key)["code"] == "RULE_PENDING"
    assert sql(count) == "0"

    def submit(_: int) -> dict[str, Any]:
        return request(CHARTS, 201, owner, command, key)

    with ThreadPoolExecutor(max_workers=4) as pool:
        created, *replays = pool.map(submit, range(4))
    assert all(copy == created for copy in replays)
    assert request(CHARTS, 201, owner, command, str(uuid4())) == created
    assert sql(count) == "1"
    ident = str(UUID(created["chart_version_id"]))
    private.append(ident)
    path = CHARTS + "/" + ident
    assert created == {"chart_version_id": ident, "links": {"self": path}, "status": "ready"}
    request(path, 404)
    request(path, 404, other)
    chart = request(path, 200, owner)
    assert chart["is_example"] is False and chart["chart_version_id"] == ident
    assert chart["status"] == "unverified" and chart["birth"]["solar"] == birth["date"]
    assert chart["rules_version"] == a["rules_version"]
    assert chart["calendar_version"] == a["calendar_version"]
    assert "nickname" not in chart and len(chart["palaces"]) == 12
    assert sql(count + " WHERE position('palaces'::bytea in encrypted_facts)=0") == "1"
    assert sql("SELECT has_table_privilege('tuvi_api','tuvi.chart_versions','UPDATE')") == "f"
    second = request(PREVIEW, 200, owner, birth)
    conflict = dict(command, preview_id=second["preview_id"])
    assert request(CHARTS, 409, owner, conflict, key)["code"] == "IDEMPOTENCY_CONFLICT"
    assert sql(count) == "1"
    if periods:
        period_path = path + "/periods"
        layer = period_path + "?year=2027"
        request(layer, 404, other)
        request(layer, 404)
        for query in ("", "?year=1899", "?year=2027&year=2028", "?year=2027&nickname=ignored"):
            assert request(period_path + query, 422, owner)["code"] == "VALIDATION_ERROR"
        # The chart was born in the lunar year 2023.
        assert request(period_path + "?year=2022", 422, owner)["code"] == "YEAR_OUT_OF_RANGE"
        assert request(period_path + "?year=2090", 200, owner)["age"] == 68
        assert request(layer, 200, owner)["chart_version_id"] == ident
        private.append("qa-export-private")
    phase("chart-period-form" if periods else "chart-form")
    compose("stop", "postgres")
    assert request(path, 503, owner)["code"] == "CHART_UNAVAILABLE"
    if periods:
        request(layer, 503, owner)
    phase("chart-down")
    compose("up", "-d", "--wait", "--no-deps", "postgres")
    healthy()
    assert request(path, 200, owner) == chart
    phase("chart-period-reader" if periods else "chart-reader")
    assert sql(count) == "2"
    phase("chart-discard")
    assert sql(count) == "1"
    request(PREVIEW + "/delete", 200, owner, {"preview_id": a["preview_id"]})
    request(path, 404, owner)
    assert sql(count) == "0"
    expired = request(CHARTS, 201, owner, conflict, str(uuid4()))["links"]["self"]
    sql("""UPDATE tuvi.previews SET created_at=now()-interval '25 hours',
        expires_at=now()-interval '1 hour'""")
    request(expired, 410, owner)
    if periods:
        request(expired + "/periods?year=2027", 410, owner)
    request(expired, 404, other)
    request(CHARTS, 410, owner, conflict, str(uuid4()))
