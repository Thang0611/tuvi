"""S05 account and profile lifecycle against a disposable mTLS project."""

import json
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPSConnection
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any
from uuid import UUID

from tests.integration.content import fixture_sql
from tests.integration.platform_edge import Edge

ROOT = Path(__file__).resolve().parents[2]
EMAIL = "primary@example.test"
OTHER = "second@example.test"
PASSWORD = "Mat-khau-QA-2026"
RESET_PASSWORD = "Mat-khau-QA-2027"
PRIVATE_NAME = "Hồ sơ QA Ánh"


class Client:
    def __init__(self, edge: Edge):
        self.edge = edge
        self.cookies: dict[str, str] = {}

    def request(
        self,
        method: str,
        path: str,
        expected: int,
        payload: dict[str, Any] | None = None,
        *,
        accept: bool = True,
        key: str = "",
    ) -> dict[str, Any]:
        conn = HTTPSConnection(self.edge.address, context=self.edge.client, timeout=8)
        headers = {"Cookie": "; ".join(f"{key}={value}" for key, value in self.cookies.items())}
        if payload is not None:
            headers.update(
                {
                    "Content-Type": "application/json",
                    "X-Tuvi-Account": "1",
                    "X-Tuvi-Preview": "1",
                }
            )
        if key:
            headers["Idempotency-Key"] = key
        try:
            conn.request(method, path, None if payload is None else json.dumps(payload), headers)
            response = conn.getresponse()
            body = json.loads(response.read())
            assert response.status == expected, (
                method,
                expected,
                response.status,
                body.get("code"),
            )
            assert response.getheader("Cache-Control") == "no-store"
            for key, value in response.getheaders():
                if key.lower() != "set-cookie" or not accept:
                    continue
                jar = SimpleCookie()
                jar.load(value)
                for name, item in jar.items():
                    if item["path"] != "/v1":
                        continue
                    assert (
                        item["secure"] and item["httponly"] and item["samesite"].lower() == "strict"
                    )
                    if item.value:
                        self.cookies[name] = item.value
                    else:
                        self.cookies.pop(name, None)
            if path.endswith("/export") and expected == 200:
                assert (
                    response.getheader("Content-Disposition")
                    == 'attachment; filename="tu-vi-ho-so.json"'
                )
            data: dict[str, Any] = body
            return data
        finally:
            conn.close()


def mail_code(sql: Callable[[str], str], email: str, purpose: str, private: list[str]) -> str:
    result = sql(
        "SELECT m.code FROM tuvi.account_test_mail m "
        "JOIN tuvi.accounts a ON a.id=m.account_id "
        f"WHERE a.email='{email}' AND m.purpose='{purpose}' AND m.expires_at>clock_timestamp()"
    )
    assert len(result) == 32
    private.append(result)
    return result


def sign_up(
    client: Client,
    sql: Callable[[str], str],
    email: str,
    private: list[str],
    posted: Callable[[str], str] | None = None,
) -> None:
    """posted: where mail is on, the code that arrived for an address."""
    credentials = {"email": email, "password": PASSWORD}
    assert client.request("POST", "/v1/auth/register", 202, credentials) == {"accepted": True}
    verification = posted(email) if posted else mail_code(sql, email, "verify", private)
    assert client.request(
        "POST", "/v1/auth/verify", 200, {"email": email, "code": verification}
    ) == {"ok": True}
    assert client.request("POST", "/v1/sessions", 200, credentials)["email"] == email
    private.append(client.cookies["tuvi_session"])


def exercise_accounts(
    compose: Callable[..., str],
    edge: Edge,
    phase: Callable[[str], None],
    private: list[str],
) -> None:
    sql = fixture_sql(compose)
    owner, other = Client(edge), Client(edge)
    private.extend([EMAIL, OTHER, PASSWORD, RESET_PASSWORD, PRIVATE_NAME])

    sign_up(owner, sql, EMAIL, private)
    sign_up(other, sql, OTHER, private)

    assert owner.request("GET", "/v1/me/history", 200)["items"] == []
    choice = owner.request(
        "PUT", "/v1/me/consents", 200, {"purpose": "profile_storage", "granted": True}
    )
    assert choice["choices"] == {
        "profile_storage": True,
        "ai_processing": False,
        "marketing": False,
    }
    other.request("PUT", "/v1/me/consents", 200, {"purpose": "profile_storage", "granted": True})

    birth = json.loads((ROOT / "contracts/examples/preview-solar.json").read_text())
    private.append(birth["date"])
    preview = owner.request("POST", "/v1/charts/preview", 200, birth)
    private.extend([preview["preview_id"], owner.cookies["tuvi_guest"]])
    claim = {"preview_id": preview["preview_id"], "name": PRIVATE_NAME}
    other.request("POST", "/v1/profiles/claim", 404, claim)
    with ThreadPoolExecutor(max_workers=2) as pool:
        copies = list(
            pool.map(
                lambda _: owner.request("POST", "/v1/profiles/claim", 200, claim, accept=False),
                range(2),
            )
        )
    assert copies[0] == copies[1]
    ident = str(UUID(copies[0]["id"]))
    private.append(ident)
    profile = f"/v1/profiles/{ident}"
    other.request("GET", profile, 404)
    assert owner.request("GET", profile, 200)["name"] == PRIVATE_NAME
    assert owner.request("GET", "/v1/me/history", 200)["items"] == copies[:1]
    search = {"search": "A\u0301NH", "sort": "name", "page": 1}
    assert owner.request("POST", "/v1/me/history/search", 200, search)["items"] == copies[:1]
    assert other.request("POST", "/v1/me/history/search", 200, search)["items"] == []
    impact = {"readings": 0, "chat": 0, "pairs": 0, "pdfs": 0, "paid": 0}
    assert owner.request("GET", profile + "/impact", 200) == impact
    exported = owner.request("POST", profile + "/export", 200, {"password": PASSWORD})
    assert exported["id"] == ident and exported["name"] == PRIVATE_NAME
    assert not {"password", "session", "password_hash"} & exported.keys()

    compose("stop", "worker")
    assert owner.request("DELETE", profile, 202, {"password": PASSWORD}) == {
        "id": ident,
        "status": "pending",
    }
    owner.request("GET", profile, 404)
    owner.request("POST", profile + "/export", 404, {"password": PASSWORD})
    other.request("GET", profile + "/deletion", 404)
    assert owner.request("GET", profile + "/deletion", 200)["status"] == "pending"
    compose("up", "-d", "--wait", "--no-deps", "worker")
    deadline = time.monotonic() + 20
    while owner.request("GET", profile + "/deletion", 200)["status"] != "completed":
        assert time.monotonic() < deadline
        time.sleep(0.5)
    assert sql("SELECT count(*) FROM tuvi.profiles") == "0"
    assert sql("SELECT has_table_privilege('tuvi_worker','tuvi.profiles','SELECT')") == "f"
    phase("account-ui")
    # The browser signed in, granted this consent by keyboard and signed out again.
    assert owner.request("GET", "/v1/me/consents", 200)["choices"] == {
        "profile_storage": True,
        "ai_processing": False,
        "marketing": True,
    }

    assert owner.request("POST", "/v1/auth/recovery", 202, {"email": EMAIL}) == {"accepted": True}
    reset = {
        "email": EMAIL,
        "password": RESET_PASSWORD,
        "code": mail_code(sql, EMAIL, "reset", private),
    }
    assert owner.request("POST", "/v1/auth/reset", 200, reset) == {"ok": True}
    owner.request("POST", "/v1/auth/reset", 422, reset)
    owner.request("GET", "/v1/me", 401)
    owner.request("POST", "/v1/sessions", 200, {"email": EMAIL, "password": RESET_PASSWORD})
    assert owner.request("DELETE", "/v1/sessions", 200, {}) == {"ok": True}
    owner.request("GET", "/v1/me", 401)
