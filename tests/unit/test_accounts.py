"""FR-17 local/test accounts over a private PostgreSQL socket."""

import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from apps.api.accounts import router
from apps.api.observability import RequestLog
from apps.api.settings import Settings
from src.adapters.database import Database
from src.application import accounts as auth
from tests.unit.test_db_foundation import TemporaryPostgres

HEADER = {"X-Tuvi-Account": "1"}
AUTH = "/v1/auth/"
SESSIONS = "/v1/sessions"
ME = "/v1/me"
COOKIE = "tuvi_session"
PASSWORD = "Bản thử qa password 42"
NEW_PASSWORD = "Mật khẩu thử thay thế 83"
EMAIL = "account-qa@example.test"


class AccountTest(TemporaryPostgres):
    def setUp(self) -> None:
        self.admin = self.enterContext(self.connect("bootstrap"))
        # The last one goes first.
        for table in ("accounts", "account_attempts", "mails"):
            self.addCleanup(self.admin.execute, f"DELETE FROM tuvi.{table}")
        self.client = self.browser()

    def browser(self, url: str = "https://testserver", letters: str | None = None) -> TestClient:
        config = Settings(
            environment="test",
            build="b" * 40,
            db_host=self.socket,
            redis_host="redis",
            pool_size=2,
            max_overflow=2,
            timeout=2,
            api=SecretStr((Path(self.socket) / "api").read_text().strip()),
            redis=SecretStr(secrets.token_hex(32)),
            status_admin=SecretStr(secrets.token_hex(32)),
            status_viewer=SecretStr(secrets.token_hex(32)),
        )
        db = Database(config.db_host, config.api.get_secret_value(), 2, 2, 2)
        app = FastAPI()
        app.add_middleware(RequestLog, config=config)
        app.state.health = SimpleNamespace(db=db)
        app.include_router(router(config, letters))
        client = self.enterContext(TestClient(app, base_url=url))
        self.addCleanup(client.portal.call, db.close)  # type: ignore[union-attr]
        return client

    def post(self, path: str, **data: Any) -> Any:
        reply = self.client.post(path, json=data, headers=HEADER)
        self.assertEqual(reply.headers["cache-control"], "no-store")
        return reply

    def mail(self, purpose: str, email: str = EMAIL) -> str:
        row = self.admin.execute(
            """
            SELECT m.code FROM tuvi.account_test_mail m JOIN tuvi.accounts a ON a.id=m.account_id
            WHERE a.email=%s AND m.purpose=%s AND m.expires_at>clock_timestamp()
            """,
            (email.lower(), purpose),
        ).fetchone()
        assert row is not None
        return str(row[0])

    def register(self, email: str = EMAIL) -> str:
        response = self.post(AUTH + "register", email=email, password=PASSWORD)
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json(), {"accepted": True})
        return self.mail("verify", email)

    def check(self, code: str, password: str = PASSWORD) -> Any:
        return self.post(AUTH + "verify", email=EMAIL, code=code, password=password)

    def verified(self) -> None:
        code = self.register()
        self.assertEqual(self.check(code).status_code, 200)

    def test_register_verify_login_and_logout_revoke(self) -> None:
        code = self.register(EMAIL.upper())
        self.assertEqual(self.post(SESSIONS, email=EMAIL, password=PASSWORD).status_code, 401)
        self.assertEqual(self.check(code).status_code, 200)
        self.assertEqual(self.check(code).status_code, 422)
        signed_in = self.post(SESSIONS, email=EMAIL, password=PASSWORD)
        self.assertEqual(signed_in.status_code, 200)
        for attr in ("HttpOnly", "Secure", "SameSite=strict", "Path=/v1"):
            self.assertIn(attr, signed_in.headers["set-cookie"])
        token = self.client.cookies[COOKIE]
        self.assertEqual(self.client.get(ME).json(), signed_in.json())
        self.assertEqual(self.client.delete(SESSIONS).status_code, 403)
        logged_out = self.client.request("DELETE", SESSIONS, json={}, headers=HEADER)
        self.assertEqual(logged_out.status_code, 200)
        self.assertEqual(
            self.client.get(ME, headers={"Cookie": f"{COOKIE}={token}"}).status_code, 401
        )
        self.assertIsNone(self.admin.execute("SELECT 1 FROM tuvi.account_test_mail").fetchone())

    def test_with_a_key_codes_go_out_as_letters_only(self) -> None:
        self.client = self.browser(letters="7c" * 32)
        for _ in range(2):
            reply = self.post(AUTH + "register", email=EMAIL, password=PASSWORD)
            self.assertEqual(reply.status_code, 202)
        self.assertIsNone(self.admin.execute("SELECT 1 FROM tuvi.account_test_mail").fetchone())
        rows = self.admin.execute(
            "SELECT state, kind, tuvi.profile_decrypt(encrypted_to,%s) FROM tuvi.mails"
            " ORDER BY created_at",
            ("7c" * 32,),
        ).fetchall()
        # A new code makes the one before it useless, so its letter stays here.
        self.assertEqual([row[:2] for row in rows], [("canceled", "verify"), ("queued", "verify")])
        address, code = rows[1][2].split(" ")
        self.assertEqual(address, EMAIL)
        self.assertEqual(self.check(code).status_code, 200)
        # An account that nobody verified goes after a day, whatever is left in the queue.
        self.post(AUTH + "register", email="late@example.test", password=PASSWORD)
        self.admin.execute(
            "UPDATE tuvi.accounts SET created_at=created_at-interval '25 hours'"
            " WHERE email='late@example.test'"
        )
        self.admin.execute("SELECT tuvi.purge_account_state()")
        left = self.admin.execute("SELECT email FROM tuvi.accounts").fetchall()
        self.assertEqual(left, [(EMAIL,)])

    def test_whoever_asks_first_for_an_address_does_not_get_it(self) -> None:
        theirs = "Mật khẩu của người lạ 1"
        self.post(AUTH + "register", email=EMAIL, password=theirs)
        letter = self.mail("verify")
        # The owner holds the letter and does not know that password.
        self.assertEqual(self.check(letter).status_code, 422)
        # Signing up sends a letter, and the one before is of no use any more.
        code = self.register()
        self.assertEqual(self.check(letter, theirs).status_code, 422)
        self.assertEqual(self.check(code, theirs).status_code, 422)
        self.assertEqual(self.check(code).status_code, 200)
        self.assertEqual(self.post(SESSIONS, email=EMAIL, password=theirs).status_code, 401)
        # From here on signing up again changes nothing.
        self.assertEqual(
            self.post(AUTH + "register", email=EMAIL, password=theirs).status_code, 202
        )
        self.assertEqual(self.post(SESSIONS, email=EMAIL, password=PASSWORD).status_code, 200)

    def test_nobody_learns_who_is_on_the_list(self) -> None:
        for path, more in (
            ("register", {"password": PASSWORD}),
            ("recovery", {}),
            ("verify", {"code": "0" * 32, "password": PASSWORD}),
            ("reset", {"code": "0" * 32, "password": PASSWORD}),
            ("login", {"password": PASSWORD}),
        ):
            where = SESSIONS if path == "login" else AUTH + path
            known, stranger = (
                self.post(where, email=email, **more)
                for email in ("listed@example.test", "person@example.com")
            )
            with self.subTest(path):
                self.assertEqual(known.status_code, stranger.status_code)
                self.assertEqual(known.json().get("code"), stranger.json().get("code"))
        rows = self.admin.execute("SELECT email FROM tuvi.accounts").fetchall()
        self.assertEqual(rows, [("listed@example.test",)])

    def test_one_address_does_not_use_up_the_tries_of_all(self) -> None:
        for _ in range(20):
            self.post(SESSIONS, email=EMAIL, password=PASSWORD)
        most = self.admin.execute("SELECT max(tries) FROM tuvi.account_attempts").fetchone()
        self.assertEqual(most, (7,))

    def test_who_is_taken_off_the_list_is_out_at_once(self) -> None:
        self.verified()
        self.assertEqual(self.post(SESSIONS, email=EMAIL, password=PASSWORD).status_code, 200)
        self.assertEqual(self.client.get(ME).status_code, 200)
        with patch.dict(os.environ, {"ACCOUNT_EMAILS": "somebody@example.test"}):
            self.assertEqual(self.client.get(ME).status_code, 401)
            self.assertEqual(self.post(SESSIONS, email=EMAIL, password=PASSWORD).status_code, 401)
        self.assertEqual(self.client.get(ME).status_code, 200)

    def test_recovery_is_generic_and_resets_all_sessions_once(self) -> None:
        self.verified()
        self.assertEqual(self.post(SESSIONS, email=EMAIL, password=PASSWORD).status_code, 200)
        two = self.browser()
        self.assertEqual(
            two.post(
                SESSIONS, headers=HEADER, json={"email": EMAIL, "password": PASSWORD}
            ).status_code,
            200,
        )
        existing = self.post(AUTH + "recovery", email=EMAIL)
        absent = self.post(AUTH + "recovery", email="absent@example.test")
        self.assertEqual((existing.status_code, absent.status_code), (202, 202))
        self.assertEqual(existing.json(), absent.json())
        code = self.mail("reset")
        command = {"email": EMAIL, "code": code, "password": NEW_PASSWORD}

        def redeem(_: int) -> int:
            return self.client.post(AUTH + "reset", headers=HEADER, json=command).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(redeem, range(2)), [200, 422])
        self.assertEqual(self.client.get(ME).status_code, 401)
        self.assertEqual(two.get(ME).status_code, 401)
        self.assertEqual(self.post(SESSIONS, email=EMAIL, password=PASSWORD).status_code, 401)
        self.assertEqual(self.post(SESSIONS, email=EMAIL, password=NEW_PASSWORD).status_code, 200)

    def test_boundary_attempt_limits_expiry_and_mail_permissions(self) -> None:
        self.assertEqual(
            self.browser("http://testserver")
            .post(AUTH + "register", headers=HEADER, json={"email": EMAIL, "password": PASSWORD})
            .status_code,
            403,
        )
        for wrong in ("person@", "a b@example.test"):
            reply = self.post(AUTH + "register", email=wrong, password=PASSWORD)
            self.assertEqual(reply.status_code, 422)
        code = self.register()
        self.admin.execute("UPDATE tuvi.account_challenges SET expires_at=now()-interval '1 hour'")
        self.assertEqual(self.check(code).status_code, 422)
        for _ in range(7):
            self.assertEqual(self.post(SESSIONS, email=EMAIL, password=PASSWORD).status_code, 401)
        limit = self.post(SESSIONS, email=EMAIL, password=PASSWORD)
        self.assertEqual(limit.status_code, 429)
        self.assertIn("retry-after", limit.headers)
        for role in ("tuvi_api", "tuvi_backup", "tuvi_worker"):
            with self.connect(role) as db, self.assertRaises(psycopg.errors.InsufficientPrivilege):
                db.execute("SELECT code FROM tuvi.account_test_mail")

    def test_rotation_expiry_and_cleanup(self) -> None:
        self.verified()
        self.assertEqual(self.post(SESSIONS, email=EMAIL, password=PASSWORD).status_code, 200)
        prior = self.client.cookies[COOKIE]
        self.assertEqual(self.post(SESSIONS, email=EMAIL, password=PASSWORD).status_code, 200)
        self.assertNotEqual(prior, self.client.cookies[COOKIE])
        self.assertEqual(
            self.client.get(ME, headers={"Cookie": f"{COOKIE}={prior}"}).status_code,
            401,
        )
        self.assertEqual(self.client.get(ME).status_code, 200)
        self.admin.execute("UPDATE tuvi.account_sessions SET expires_at=clock_timestamp()")
        self.assertEqual(self.client.get(ME).status_code, 401)

        self.register("unclaimed@example.test")
        self.admin.execute("""
            UPDATE tuvi.accounts SET created_at=now()-interval '25 hours'
            WHERE verified_at IS NULL
        """)
        self.assertEqual(self.post(AUTH + "recovery", email=EMAIL).status_code, 202)
        self.admin.execute("UPDATE tuvi.account_challenges SET expires_at=clock_timestamp()")
        self.admin.execute("UPDATE tuvi.account_attempts SET expires_at=clock_timestamp()")
        with self.connect("tuvi_api") as db:
            db.execute("SELECT tuvi.purge_account_state()")
        for table in (
            "account_sessions",
            "account_test_mail",
            "account_challenges",
            "account_attempts",
        ):
            self.assertIsNone(self.admin.execute(f"SELECT 1 FROM tuvi.{table}").fetchone())
        self.assertEqual(
            self.admin.execute("SELECT email FROM tuvi.accounts").fetchall(), [(EMAIL,)]
        )


@pytest.mark.parametrize(
    ("invited", "taken", "refused"),
    [
        (None, ["a@example.test"], ["a@example.com", "a@sub.example.test"]),
        ("", [], ["a@example.test"]),
        ("An@Example.com", ["an@example.com", " AN@example.com "], ["b@example.com"]),
        ("example.org,a@b.example.com", ["x@example.org", "a@b.example.com"], ["x@a.example.org"]),
        (
            "example.org",
            [],
            ["a..b@example.org", "@example.org", "a@example.org\nb", "á@example.org"],
        ),
    ],
)
def test_who_may_have_an_account(
    monkeypatch: pytest.MonkeyPatch, invited: str | None, taken: list[str], refused: list[str]
) -> None:
    if invited is None:
        monkeypatch.delenv("ACCOUNT_EMAILS", raising=False)
    else:
        monkeypatch.setenv("ACCOUNT_EMAILS", invited)
    for address in taken:
        assert auth.email(address) == address.strip().lower()
    for address in refused:
        with pytest.raises(ValueError):
            auth.email(address)


@pytest.mark.parametrize("wrong", ["*", "@example.com", "a b@example.com", "com", "a@", "x;y.com"])
def test_a_wrong_list_of_addresses_stops_the_start(
    monkeypatch: pytest.MonkeyPatch, wrong: str
) -> None:
    monkeypatch.setenv("ACCOUNT_EMAILS", wrong)
    with pytest.raises(ValueError, match="ACCOUNT_EMAILS"):
        auth.invited()
