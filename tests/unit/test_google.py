"""FR-18 against a made-up Google that answers over HTTP like the real one."""

import json
import os
import re
import threading
import time
from base64 import urlsafe_b64encode
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, ClassVar
from unittest.mock import patch
from urllib.parse import parse_qs, parse_qsl, urlsplit
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from apps.api.google import TOGETHER
from apps.api.main import create_app
from src.adapters.google import REAL, Google
from tests.unit.test_db_foundation import ROOT
from tests.unit.test_profiles_db import AUTH, PASSWORD, AccountCase

START, FINISH, MINE = "/v1/auth/google", "/v1/auth/google/finish", "/v1/me/google"
CLIENT = "made-up.client"


def bare(raw: bytes) -> str:
    return urlsafe_b64encode(raw).rstrip(b"=").decode()


class FakeGoogle(BaseHTTPRequestHandler):
    """Knows what each code stands for, and checks what the real one checks."""

    codes: ClassVar[dict[str, dict[str, Any]]] = {}
    down = False

    def log_message(self, *_: object) -> None:
        pass

    def do_POST(self) -> None:
        raw = self.rfile.read(int(self.headers["Content-Length"])).decode()
        given = dict(parse_qsl(raw))
        known = self.codes.pop(given.get("code", ""), None)
        challenge = bare(sha256(given.get("code_verifier", "").encode()).digest())
        good = (
            known is not None
            and challenge == known["challenge"]
            and given["client_secret"] == "made-up-secret"
            and given["grant_type"] == "authorization_code"
            and given["redirect_uri"] == known["back"]
        )
        status, body = 400, {"error": "invalid_grant"}
        if good and known is not None:
            parts: list[dict[str, Any]] = [{}, known["claims"], {}]
            token = ".".join(bare(json.dumps(one).encode()) for one in parts)
            status, body = 200, {"access_token": "x", "id_token": token}
        if self.down:
            status = 502
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class GoogleTest(AccountCase):
    def setUp(self) -> None:
        super().setUp()
        FakeGoogle.codes, FakeGoogle.down = {}, False
        server = HTTPServer(("127.0.0.1", 0), FakeGoogle)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with open(os.path.join(self.socket, "google_secret"), "w") as file:
            file.write("made-up-secret\n")
        os.environ |= {
            "GOOGLE_ENABLED": "1",
            "GOOGLE_CLIENT_ID": CLIENT,
            "GOOGLE_PAGE": "https://google.example.test/auth",
            "SITE_URL": "https://testserver",
        }
        # Only names of services are allowed as an address of the exchange, so this one is put in.
        kept = Google.load.__func__  # type: ignore[attr-defined]
        port = server.server_port

        def load(cls: type[Google], environment: str) -> Google:
            made: Google = kept(cls, environment)
            return Google(
                made.client, made.secret, made.page, f"http://127.0.0.1:{port}/token", made.back
            )

        self.enterContext(patch.object(Google, "load", classmethod(load)))
        self.admin.execute("DELETE FROM tuvi.account_attempts")

    def browser(self) -> TestClient:
        return self.enterContext(TestClient(create_app(), base_url="https://testserver"))

    def away(self, client: TestClient, who: str, email: str, **changes: Any) -> dict[str, str]:
        """To Google and back: what stands in the address when the visitor returns."""
        reply = client.post(START, headers=AUTH, json={})
        self.assertEqual(reply.status_code, 200, reply.text)
        asked = {k: v[0] for k, v in parse_qs(urlsplit(reply.json()["url"]).query).items()}
        self.assertEqual(asked["code_challenge_method"], "S256")
        self.assertEqual(asked["redirect_uri"], "https://testserver/dang-nhap/google")
        code = uuid4().hex
        claims = {
            "iss": "https://accounts.google.com",
            "aud": CLIENT,
            "azp": CLIENT,
            "sub": who,
            "email": email,
            "email_verified": True,
            "nonce": asked["nonce"],
            "exp": time.time() + 3600,
        }
        FakeGoogle.codes[code] = {
            "challenge": asked["code_challenge"],
            "back": asked["redirect_uri"],
            "claims": claims | changes,
        }
        return {"code": code, "state": asked["state"]}

    def finish(self, client: TestClient, back: dict[str, str], **more: str) -> tuple[int, str]:
        reply = client.post(FINISH, headers=AUTH, json=back | more)
        data = reply.json()
        return reply.status_code, data.get("code") or data.get("email")

    def email(self) -> str:
        return f"{uuid4().hex}@example.test"

    def test_a_newcomer_gets_an_account_and_finds_it_again(self) -> None:
        sub, email = uuid4().hex, self.email()
        first = self.browser()
        self.assertEqual(self.finish(first, self.away(first, sub, email)), (200, email))
        me = first.get("/v1/me").json()
        self.assertEqual(me["email"], email)
        self.assertEqual(first.get(MINE).json(), {"linked": True})
        # The same person with another address is the same person.
        again = self.browser()
        self.assertEqual(
            self.finish(again, self.away(again, sub, self.email(), email_verified=False)),
            (200, email),
        )
        self.assertEqual(again.get("/v1/me").json(), me)
        # Somebody who is taken off the list does not come in through Google either.
        with patch.dict(os.environ, {"ACCOUNT_EMAILS": "somebody@example.test"}):
            late = self.browser()
            self.assertEqual(self.finish(late, self.away(late, sub, email)), (422, "GOOGLE_EMAIL"))
            self.assertEqual(late.get("/v1/me").status_code, 401)
        # Another person who was given that address is not.
        other = self.browser()
        self.assertEqual(
            self.finish(other, self.away(other, uuid4().hex, email)), (409, "GOOGLE_EMAIL_KNOWN")
        )
        self.assertEqual(other.get("/v1/me").status_code, 401)

    def test_accounts_are_never_joined_by_address(self) -> None:
        owner, sub = self.account(), uuid4().hex
        email = owner.get("/v1/me").json()["email"]
        stranger = self.browser()
        self.assertEqual(
            self.finish(stranger, self.away(stranger, sub, email)), (409, "GOOGLE_EMAIL_KNOWN")
        )
        # Signed in, it takes the password, and a wrong one leaves the code of Google unused.
        back = self.away(owner, sub, email)
        self.assertEqual(self.finish(owner, back), (409, "GOOGLE_SIGNED_IN"))
        self.assertEqual(
            self.finish(owner, back, password="sai mat khau roi"), (403, "REAUTH_FAILED")
        )
        self.assertEqual(owner.get(MINE).json(), {"linked": False})
        self.assertEqual(self.finish(owner, back, password=PASSWORD), (200, email))
        self.assertEqual(owner.get(MINE).json(), {"linked": True})
        # Now the same Google account opens it, and no second account can have it.
        self.assertEqual(self.finish(stranger, self.away(stranger, sub, email)), (200, email))
        second = self.account()
        self.assertEqual(
            self.finish(second, self.away(second, sub, email), password=PASSWORD),
            (409, "GOOGLE_TAKEN"),
        )
        self.assertEqual(
            self.finish(owner, self.away(owner, uuid4().hex, email), password=PASSWORD),
            (409, "GOOGLE_TAKEN"),
        )
        for password, status in (("sai mat khau roi", 403), (PASSWORD, 200)):
            reply = owner.request("DELETE", MINE, headers=AUTH, json={"password": password})
            self.assertEqual(reply.status_code, status)
        self.assertEqual(owner.get(MINE).json(), {"linked": False})
        late = self.browser()
        self.assertEqual(
            self.finish(late, self.away(late, sub, email)), (409, "GOOGLE_EMAIL_KNOWN")
        )

    def test_a_new_password_shuts_every_other_door(self) -> None:
        """Whoever knew the old password may have linked a Google account of his own."""
        owner, sub = self.account(), uuid4().hex
        email = owner.get("/v1/me").json()["email"]
        self.assertEqual(
            self.finish(owner, self.away(owner, sub, email), password=PASSWORD), (200, email)
        )
        self.assertEqual(
            owner.post("/v1/auth/recovery", headers=AUTH, json={"email": email}).status_code, 202
        )
        row = self.admin.execute(
            "SELECT m.code FROM tuvi.account_test_mail m JOIN tuvi.accounts a ON a.id=m.account_id "
            "WHERE m.purpose='reset' AND a.email=%s",
            (email,),
        ).fetchone()
        assert row is not None
        reply = owner.post(
            "/v1/auth/reset",
            headers=AUTH,
            json={"email": email, "code": row[0], "password": "mot mat khau moi tinh"},
        )
        self.assertEqual(reply.status_code, 200, reply.text)
        intruder = self.browser()
        self.assertEqual(
            self.finish(intruder, self.away(intruder, sub, email)), (409, "GOOGLE_EMAIL_KNOWN")
        )

    def test_an_address_nobody_proved_does_not_keep_its_owner_out(self) -> None:
        email = self.email()
        squatter, owner = self.browser(), self.browser()
        made = squatter.post(
            "/v1/auth/register", headers=AUTH, json={"email": email, "password": PASSWORD}
        )
        self.assertEqual(made.status_code, 202, made.text)
        # An address Google is not sure of proves nothing either.
        back = self.away(owner, uuid4().hex, email, email_verified=False)
        self.assertEqual(self.finish(owner, back), (422, "GOOGLE_EMAIL"))
        self.assertEqual(self.finish(owner, self.away(owner, uuid4().hex, email)), (200, email))
        # The password of the one who was there first opens nothing.
        reply = squatter.post(
            "/v1/sessions", headers=AUTH, json={"email": email, "password": PASSWORD}
        )
        self.assertEqual(reply.status_code, 401, reply.text)

    def test_only_the_browser_that_began_may_finish_and_only_once(self) -> None:
        mine, other = self.browser(), self.browser()
        back = self.away(mine, uuid4().hex, self.email())
        self.away(other, uuid4().hex, self.email())
        self.assertEqual(self.finish(other, back), (422, "GOOGLE_EXPIRED"))
        self.assertEqual(self.finish(self.browser(), back), (422, "GOOGLE_EXPIRED"))
        self.assertEqual(self.finish(mine, back)[0], 200)
        mine.request("DELETE", "/v1/sessions", headers=AUTH, json={})
        self.assertEqual(self.finish(mine, back), (422, "GOOGLE_EXPIRED"))
        # Another site cannot send the header.
        self.assertEqual(mine.post(START, json={}).status_code, 403)
        self.assertEqual(mine.post(FINISH, json=back).status_code, 403)

    def test_a_token_for_somebody_else_is_refused(self) -> None:
        client = self.browser()
        for wrong in (
            {"iss": "https://evil.example.test"},
            {"aud": "another.client"},
            {"azp": "another.client"},
            {"exp": time.time() - 3600},
            {"exp": None},
            {"nonce": "0" * 64},
            {"nonce": None},
            {"sub": ""},
            {"sub": 7},
        ):
            with self.subTest(wrong):
                back = self.away(client, uuid4().hex, self.email(), **dict(wrong))
                self.assertEqual(self.finish(client, back), (422, "GOOGLE_EXPIRED"))
        for email, sure in ((self.email(), False), ("nguoi@example.com", True), ("", True)):
            back = self.away(client, uuid4().hex, email, email_verified=sure)
            self.assertEqual(self.finish(client, back), (422, "GOOGLE_EMAIL"))
        with patch.dict("os.environ", {"ACCOUNT_EMAILS": "nguoi@mail.example.com"}):
            back = self.away(client, uuid4().hex, "ai.do@mail.example.com")
            self.assertEqual(self.finish(client, back), (422, "GOOGLE_EMAIL"))
            back = self.away(client, uuid4().hex, "Nguoi@mail.example.com")
            self.assertEqual(self.finish(client, back)[0], 200)
            self.assertEqual(client.get("/v1/me").json()["email"], "nguoi@mail.example.com")
            client.cookies.clear()
        FakeGoogle.down = True
        back = self.away(client, uuid4().hex, self.email())
        self.assertEqual(self.finish(client, back), (503, "GOOGLE_UNAVAILABLE"))
        self.assertEqual(client.get("/v1/me").status_code, 401)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("GOOGLE_CLIENT_ID", ""),
        ("GOOGLE_PAGE", "http://accounts.google.com/o/oauth2/v2/auth"),
        ("GOOGLE_EXCHANGE", "https://evil.example.test/token"),
        ("GOOGLE_EXCHANGE", "http://10.0.0.1/token"),
        ("SITE_URL", "http://example.test"),
    ],
)
def test_settings_are_checked_at_the_start(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    (tmp_path / "google_secret").write_text("made-up-secret\n")
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CLIENT)
    monkeypatch.setenv("SITE_URL", "https://example.test")
    assert Google.load("production").page == REAL
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name):
        Google.load("production")


def test_the_public_site_knows_only_the_real_google(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "google_secret").write_text("made-up-secret\n")
    for name, value in (
        ("SECRETS_DIR", str(tmp_path)),
        ("GOOGLE_CLIENT_ID", CLIENT),
        ("SITE_URL", "https://example.test"),
        ("GOOGLE_PAGE", "https://google.example.test/auth"),
    ):
        monkeypatch.setenv(name, value)
    assert Google.load("test").page != REAL
    with pytest.raises(ValueError, match="real Google"):
        Google.load("production")


def test_one_address_cannot_use_up_what_everybody_may_ask_google() -> None:
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    routes = (ROOT / "ops/nginx-routes.conf").read_text(encoding="utf-8")
    (rate,) = re.findall(
        r"\nlimit_req_zone \$http_cf_connecting_ip zone=google:1m rate=(\d+)r/m;", maps
    )
    body = routes.split("location = /v1/auth/google/finish {")[1].split("\n    }")[0]
    (burst,) = re.findall(r"limit_req zone=google burst=(\d+) nodelay;", body)
    assert int(burst) + 1 + 15 * int(rate) <= TOGETHER / 3
