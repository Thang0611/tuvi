"""S02. Synthetic requests through mTLS, API and PostgreSQL."""

import json
from collections.abc import Callable
from http.client import HTTPSConnection
from http.cookies import SimpleCookie
from typing import Any

from tests.integration.content import fixture_sql
from tests.integration.platform_edge import Edge


def exercise_preview(
    compose: Callable[..., str],
    edge: Edge,
    phase: Callable[[str], None],
    healthy: Callable[[], None],
) -> None:
    sql = fixture_sql(compose)
    path = "/v1/charts/preview"
    birth = dict(
        calendar="solar",
        date="2023-03-22",
        is_leap_month=False,
        time={"kind": "exact", "local": "22:59"},
        zone="Asia/Ho_Chi_Minh",
        sex="female",
        system="tuvi",
        target_year=2027,
        nickname="qa-private-marker",
        context={"work": "studying", "relationship": "single"},
    )

    def post(
        payload: dict[str, Any],
        expected: int,
        cookie: str = "",
        url: str = path,
        tagged: bool = True,
    ) -> tuple[dict[str, Any], str]:
        headers = {"Content-Type": "application/json", "Cookie": cookie}
        if tagged:
            headers["X-Tuvi-Preview"] = "1"
        conn = HTTPSConnection(edge.address, context=edge.client, timeout=6)
        try:
            conn.request("POST", url, json.dumps(payload), headers)
            response = conn.getresponse()
            assert response.status == expected, (response.status, expected)
            assert response.getheader("Cache-Control") == "no-store"
            data = json.loads(response.read())
            if expected == 200 and url == path and not cookie:
                jar = SimpleCookie()
                jar.load(response.getheader("Set-Cookie", ""))
                guest = jar["tuvi_guest"]
                assert guest["secure"] and guest["httponly"]
                assert guest["samesite"].lower() == "strict" and guest["path"] == "/v1/charts"
                cookie = "tuvi_guest=" + guest.value
            return data, cookie
        finally:
            conn.close()

    count = "SELECT count(*) FROM tuvi.previews"
    assert sql(count) == "0"
    post(birth, 403, tagged=False)
    post(birth, 405, url="/health/live")
    edge.check(path, 405, role="")
    assert post(dict(birth, date="2023-04-31"), 422)[0]["field"] == "date"
    assert sql(count) == "0"
    first, owner = post(birth, 200)
    second, _ = post(birth, 200, owner)
    # The S02 stack runs with CHART_ENABLED=0: a preview is confirmed but no chart may be cast.
    assert first["preview_id"] != second["preview_id"] and not first["can_create"]
    assert first["lunar"] == {"year": 2023, "month": 2, "day": 1, "is_leap_month": True}
    assert (
        sql(
            count
            + """ WHERE position('qa-private-marker'::bytea in encrypted_nickname)=0
             AND position('2023-03-22'::bytea in encrypted_input)=0
             AND position('studying'::bytea in encrypted_context)=0"""
        )
        == "2"
    )
    delete = path + "/delete"
    target = {"preview_id": first["preview_id"]}
    post(target, 404, "tuvi_guest=" + "a" * 64, delete)
    assert post(target, 200, owner, delete)[0] == {"deleted": True}
    assert sql(count) == "1"
    sql("""UPDATE tuvi.previews SET created_at=now()-interval '25 hours',
        expires_at=now()-interval '1 hour'""")
    assert (
        post({"preview_id": second["preview_id"]}, 410, owner, delete)[0]["code"]
        == "PREVIEW_EXPIRED"
    )
    phase("preview-form")
    compose("stop", "postgres")
    assert post(birth, 503)[0]["code"] == "PREVIEW_UNAVAILABLE"
    phase("preview-down")
    compose("up", "-d", "--wait", "--no-deps", "postgres")
    healthy()
    phase("preview-retry")
    assert sql(count) == "0"
