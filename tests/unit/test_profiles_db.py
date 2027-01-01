"""FR-19/20/22/23. Two test identities through real transactions and a private socket."""

import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from httpx2 import Response

from apps.api.main import create_app
from src.application.profiles import NOTICES
from src.application.report import mail_key
from src.domain.chart import RULES_VERSION
from tests.unit.test_db_foundation import ROOT, TemporaryPostgres

SOLAR = json.loads((ROOT / "contracts/examples/preview-solar.json").read_text())
AUTH = {"X-Tuvi-Account": "1"}
GUEST = {"X-Tuvi-Preview": "1"}
PASSWORD = "Mat khau tong hop - 05"
PROFILES = "/v1/profiles"
CONSENTS = "/v1/me/consents"
HISTORY = "/v1/me/history"


class AccountCase(TemporaryPostgres):
    """Signed-in customers for every suite that needs an account."""

    def setUp(self) -> None:
        for role in ("status_admin", "status_viewer", "redis", "profile_key"):
            (Path(self.socket) / role).write_text(secrets.token_hex(32))
        self.enterContext(
            patch.dict(
                os.environ,
                dict(
                    self.env,
                    APP_ENV="test",
                    SECRETS_DIR=self.socket,
                    BUILD_SHA="b" * 40,
                    DB_HOST=self.socket,
                    CHART_ENABLED="1",
                    ACCOUNTS_ENABLED="1",
                ),
                clear=True,
            )
        )
        self.admin = self.enterContext(self.connect("bootstrap"))

    def account(self) -> TestClient:
        client = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
        email = f"{uuid4().hex}@example.test"
        credentials = {"email": email, "password": PASSWORD}
        self.assertEqual(
            client.post("/v1/auth/register", headers=AUTH, json=credentials).status_code, 202
        )
        if os.environ.get("MAIL_ENABLED") == "1":
            # The code is in a letter, and in clear nowhere.
            letters = mail_key((Path(self.socket) / "profile_key").read_text())
            row = self.admin.execute(
                """
                DELETE FROM tuvi.mails m USING tuvi.accounts a
                WHERE a.id=m.owner_id AND a.email=%s AND m.kind='verify'
                RETURNING split_part(tuvi.profile_decrypt(m.encrypted_to,%s), ' ', 2)
                """,
                (email, letters),
            ).fetchone()
        else:
            row = self.admin.execute(
                """
                SELECT m.code FROM tuvi.account_test_mail m
                JOIN tuvi.accounts a ON a.id=m.account_id
                WHERE a.email=%s AND m.purpose='verify' AND m.expires_at>clock_timestamp()
                """,
                (email,),
            ).fetchone()
        assert row is not None
        self.assertEqual(
            client.post(
                "/v1/auth/verify", headers=AUTH, json={"email": email, "code": row[0]}
            ).status_code,
            200,
        )
        self.assertEqual(
            client.post("/v1/sessions", headers=AUTH, json=credentials).status_code, 200
        )
        return client

    def consent(self, client: TestClient, value: bool) -> Response:
        return client.put(
            CONSENTS, headers=AUTH, json={"purpose": "profile_storage", "granted": value}
        )

    def draft(self, client: TestClient, **changes: Any) -> str:
        result = client.post("/v1/charts/preview", headers=GUEST, json={**SOLAR, **changes})
        self.assertEqual(result.status_code, 200)
        return str(result.json()["preview_id"])

    def claim(self, client: TestClient, ident: str, name: str = "Hồ sơ mẫu") -> Response:
        return client.post(
            PROFILES + "/claim", headers=AUTH, json={"preview_id": ident, "name": name}
        )


class ProfileTest(AccountCase):
    def test_claim_serialization_and_expiry_do_not_destroy_independent_profile(self) -> None:
        owner, other = self.account(), self.account()
        draft = self.draft(owner, context={"work": "other"}, nickname="Ignored")
        self.draft(other)
        self.assertEqual(self.claim(owner, draft).status_code, 403)
        self.assertEqual(self.consent(owner, True).status_code, 200)
        self.assertEqual(self.consent(other, True).status_code, 200)
        self.assertEqual(self.claim(other, draft).status_code, 404)
        original = owner.post(
            "/v1/charts",
            headers={**GUEST, "Idempotency-Key": str(uuid4())},
            json={
                "preview_id": draft,
                "expected_rules_version": RULES_VERSION,
                "confirmed": True,
            },
        )
        self.assertEqual(original.status_code, 201)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda _: self.claim(owner, draft), range(2)))
        self.assertEqual([r.status_code for r in replies], [200, 200])
        self.assertEqual(replies[0].json(), replies[1].json())
        path = PROFILES + "/" + replies[0].json()["id"]

        detail = owner.get(path)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.headers["cache-control"], "no-store")
        self.assertEqual(
            detail.json()["chart"],
            owner.get(original.json()["links"]["self"]).json(),
        )
        self.assertNotIn("Ignored", detail.text)
        self.assertEqual(other.get(path).status_code, 404)
        self.admin.execute("DELETE FROM tuvi.previews WHERE preview_id=%s", (draft,))
        self.assertEqual(owner.get(path).json(), detail.json())
        # A draft without a birth hour has no chart to keep with the profile.
        outsider = self.draft(other, time={"kind": "unknown"})
        self.assertEqual(self.claim(other, outsider).status_code, 422)
        male = self.claim(other, self.draft(other, sex="male"))
        self.assertEqual(male.status_code, 200)
        # No chart was created from this draft, so the profile keeps the birth data only.
        self.assertIsNone(other.get(PROFILES + "/" + male.json()["id"]).json()["chart"])

    def test_owner_search_consent_and_no_private_url(self) -> None:
        owner, other = self.account(), self.account()
        self.assertEqual(self.consent(owner, False).json()["choices"]["profile_storage"], False)
        self.assertEqual(
            self.admin.execute(
                """
                SELECT granted, notice_version FROM tuvi.profile_consents c JOIN tuvi.accounts a
                    ON a.id=c.owner_id WHERE a.id=%s
                """,
                (owner.get("/v1/me").json()["id"],),
            ).fetchall(),
            [(False, "fixture-s05-v1")],
        )
        self.consent(owner, True)
        state = owner.get(CONSENTS).json()
        self.assertEqual(state["notice_versions"], NOTICES)
        self.assertEqual(state["notice_versions"]["profile_storage"], "fixture-s05-v1")
        item = self.claim(owner, self.draft(owner), "Nguyễn Ánh").json()
        self.assertEqual(owner.get(HISTORY + "?search=private").status_code, 422)
        self.assertEqual(owner.get(HISTORY + "?page=1&page=2").status_code, 422)
        for search in ("nguye\u0302\u0303n", SOLAR["date"]):
            body = {"search": search, "sort": "name", "page": 1}
            found = owner.post(HISTORY + "/search", json=body, headers=AUTH)
            self.assertEqual(
                found.json(), {"items": [item], "has_more": False, "page": 1, "groups": []}
            )
            self.assertEqual(
                other.post(HISTORY + "/search", json=body, headers=AUTH).json()["items"], []
            )
        self.assertEqual(self.consent(owner, False).status_code, 200)
        self.assertEqual(self.claim(owner, self.draft(owner)).status_code, 403)
        path = PROFILES + "/" + item["id"]
        self.assertEqual(owner.get(path).json()["name"], "Nguyễn Ánh")
        self.assertEqual(other.patch(path, headers=AUTH, json={"name": "Other"}).status_code, 404)
        self.assertEqual(
            owner.patch(path, headers=AUTH, json={"name": "Mẫu sau đổi"}).json()["name"],
            "Mẫu sau đổi",
        )
        self.assertEqual(owner.get(HISTORY).json()["items"][0]["name"], "Mẫu sau đổi")

    def test_a_new_notice_asks_again_for_its_own_purpose_only(self) -> None:
        """What the customer agreed to is the text of that day, not whatever it says later."""
        owner = self.account()
        for purpose in NOTICES:
            body = {"purpose": purpose, "granted": True}
            self.assertEqual(owner.put(CONSENTS, headers=AUTH, json=body).status_code, 200)
        self.assertEqual(set(owner.get(CONSENTS).json()["choices"].values()), {True})
        with patch.dict(NOTICES, ai_processing="mot-ban-khac"):
            state = owner.get(CONSENTS).json()
            self.assertEqual(
                state["choices"],
                {"profile_storage": True, "ai_processing": False, "marketing": True},
            )
            self.assertEqual(state["notice_versions"]["ai_processing"], "mot-ban-khac")
        # Before S07 the box said nothing about what is sent to a model.
        self.assertNotEqual(NOTICES["ai_processing"], "fixture-s05-v1")

    def test_export_owner_reauth_revoke_and_worker_atomicity(self) -> None:
        owner, other = self.account(), self.account()
        self.consent(owner, True)
        draft = self.draft(owner)
        path = PROFILES + "/" + self.claim(owner, draft).json()["id"]
        self.assertEqual(
            owner.get(path + "/impact").json(),
            {"readings": 0, "chat": 0, "pairs": 0, "pdfs": 0, "paid": 0},
        )
        password = {"password": PASSWORD}
        self.assertEqual(
            owner.post(path + "/export", headers=AUTH, json={"password": "wrong"}).status_code, 403
        )
        self.assertEqual(other.post(path + "/export", headers=AUTH, json=password).status_code, 404)
        result = owner.post(path + "/export", headers=AUTH, json=password)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(
            result.headers["content-disposition"], 'attachment; filename="tu-vi-ho-so.json"'
        )
        self.assertEqual(
            set(result.json()),
            {"id", "name", "birth_date", "created_at", "pinned", "group", "chart", "birth"}
            | {"readings", "readings_hidden"},
        )
        self.assertEqual(result.json()["birth"], SOLAR)
        self.assertEqual(
            other.request("DELETE", path, headers=AUTH, json=password).status_code, 404
        )
        deletion = owner.request("DELETE", path, headers=AUTH, json=password)
        self.assertEqual(deletion.status_code, 202)
        self.assertEqual(deletion.json()["status"], "pending")
        self.assertEqual(owner.get(path).status_code, 404)
        self.assertEqual(owner.get(HISTORY).json()["items"], [])
        self.assertEqual(owner.post(path + "/export", headers=AUTH, json=password).status_code, 404)
        self.assertEqual(other.get(path + "/deletion").status_code, 404)
        self.assertEqual(
            owner.request("DELETE", path, headers=AUTH, json=password).json(), deletion.json()
        )
        worker = self.enterContext(self.connect("tuvi_worker"))
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            worker.execute("SELECT encrypted_data FROM tuvi.profiles")
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            self.admin.execute("SET ROLE tuvi_api")
            try:
                self.admin.execute("SELECT tuvi.purge_profile_batch()")
            finally:
                self.admin.execute("RESET ROLE")
        worker.execute("BEGIN")
        self.assertEqual(worker.execute("SELECT tuvi.purge_profile_batch()").fetchone(), (1,))
        worker.execute("ROLLBACK")
        self.assertEqual(owner.get(path + "/deletion").json(), deletion.json())
        self.assertEqual(worker.execute("SELECT tuvi.purge_profile_batch()").fetchone(), (1,))
        self.assertEqual(worker.execute("SELECT tuvi.purge_profile_batch()").fetchone(), (0,))
        self.assertEqual(owner.get(path + "/deletion").json()["status"], "completed")
        self.assertEqual(self.claim(owner, draft).status_code, 404)
        self.assertEqual(
            self.admin.execute(
                "SELECT count(*) FROM tuvi.profiles WHERE id=%s", (deletion.json()["id"],)
            ).fetchone(),
            (0,),
        )
        self.assertEqual(
            owner.request("DELETE", "/v1/sessions", headers=AUTH, json={}).status_code, 200
        )
        self.assertEqual(owner.get(path + "/deletion").status_code, 401)
