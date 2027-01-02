"""FR-25. Guests and owners read the overview over the real API and PostgreSQL."""

import json
import os
import re
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import yaml
from fastapi.testclient import TestClient
from httpx2 import Response
from jsonschema import Draft202012Validator, FormatChecker
from sqlalchemy.exc import OperationalError

from apps.api.main import create_app
from src.domain.chart import RULES_VERSION
from src.domain.rulesets import BUILTIN
from tests.unit.test_db_foundation import ROOT
from tests.unit.test_knowledge_db import KnowledgeCase, book
from tests.unit.test_profiles_db import GUEST, PROFILES, SOLAR

CHARTS = "/v1/charts"
SPEC = yaml.safe_load((ROOT / "contracts/openapi.yaml").read_text(encoding="utf-8"))


def checked(reply: Response, path: str) -> Any:
    """The body, once it fits the contract of the path."""
    answer = SPEC["paths"][path]["get"]["responses"][str(reply.status_code)]
    if "$ref" in answer:
        answer = SPEC["components"]["responses"][answer["$ref"].rsplit("/", 1)[1]]
    schema = answer["content"]["application/json"]["schema"]
    Draft202012Validator(
        schema | {"components": SPEC["components"]}, format_checker=FormatChecker()
    ).validate(reply.json())
    for name in answer["headers"]:
        assert name in reply.headers, name
    assert reply.headers["cache-control"] == "no-store"
    return reply.json()


class OverviewTest(KnowledgeCase):
    def guest(self) -> TestClient:
        return self.enterContext(TestClient(create_app(), base_url="https://testserver"))

    def chart(self, client: TestClient) -> str:
        """The path of a new chart of this guest."""
        reply = client.post(
            CHARTS,
            headers={**GUEST, "Idempotency-Key": str(uuid4())},
            json={
                "preview_id": self.draft(client, nickname="QA_PRIVATE"),
                "expected_rules_version": RULES_VERSION,
                "confirmed": True,
            },
        )
        self.assertEqual(reply.status_code, 201, reply.text)
        return str(reply.json()["links"]["self"])

    def draft_of(self, path: str) -> str:
        row = self.admin.execute(
            "SELECT preview_id::text FROM tuvi.chart_versions WHERE chart_version_id=%s",
            (path.split("/")[-1],),
        ).fetchone()
        assert row
        return str(row[0])

    def read(self, client: TestClient, path: str, status: int = 200) -> Any:
        reply = client.get(path + "/overview")
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, CHARTS + "/{id}/overview")

    def serve(self, version: str, *packs: Any) -> None:
        idents = [
            match[0]
            for pack in packs
            if (match := re.search("[0-9a-f-]{36}", self.server("import", pack=pack)))
        ]
        self.server("publish", version, *idents)

    def test_a_guest_reads_it_with_accounts_and_staff_switched_off(self) -> None:
        for name in ("ACCOUNTS_ENABLED", "ADMIN_ENABLED"):
            os.environ[name] = "0"
        guest = self.guest()
        path = self.chart(guest)
        bare = self.read(guest, path)
        self.assertIsNone(bare["knowledge_version"])
        self.assertEqual([part["id"] for part in bare["sections"]], ["menh", "than", "menh_cuc"])
        self.assertTrue(all(part["facts"] for part in bare["sections"]))
        self.assertFalse(any(part["statements"] for part in bare["sections"]))

        self.serve("tri-thuc-1", book())
        full = self.read(guest, path)
        self.assertEqual(full["knowledge_version"], "tri-thuc-1")
        self.assertEqual([source["id"] for source in full["sources"]], ["sach-gia"])
        self.assertTrue(any(part["statements"] for part in full["sections"]))
        # Nothing that identifies the person travels with it.
        text = json.dumps(full, ensure_ascii=False)
        for private in ("QA_PRIVATE", SOLAR["date"], "pillars", "birth"):
            self.assertNotIn(private, text)
        # The chart itself is the same before and after.
        self.assertEqual(guest.get(path).status_code, 200)

    def test_what_is_served_changes_at_once_in_a_running_process(self) -> None:
        guest = self.guest()
        path = self.chart(guest)
        self.serve("tri-thuc-1", book(), book("sach-gia-hai", lineage="nguoi-khac"))

        def books() -> set[str]:
            result = self.read(guest, path)
            shown = {item["source"] for part in result["sections"] for item in part["statements"]}
            self.assertLessEqual(shown, {source["id"] for source in result["sources"]})
            return shown

        self.assertEqual(books(), {"sach-gia", "sach-gia-hai"})
        self.admin.execute("""
            UPDATE tuvi.kb_sources SET revoked_at=clock_timestamp(),revoked_reason='thử'
            WHERE id='sach-gia'; UPDATE tuvi.kb_channel SET revision=revision+1
        """)
        self.assertEqual(books(), {"sach-gia-hai"})
        self.admin.execute("""
            UPDATE tuvi.kb_sources SET revoked_at=clock_timestamp(),revoked_reason='thử'
            WHERE id='sach-gia-hai'; UPDATE tuvi.kb_channel SET revision=revision+1
        """)
        # Every book is withdrawn: the page may not say that a book is in use.
        self.assertIsNone(self.read(guest, path)["knowledge_version"])
        self.server("off")
        self.assertIsNone(self.read(guest, path)["knowledge_version"])

    def test_only_the_session_that_made_the_chart(self) -> None:
        guest, stranger = self.guest(), self.guest()
        path = self.chart(guest)
        self.chart(stranger)
        self.assertEqual(self.read(stranger, path, 404)["code"], "NOT_FOUND")
        self.assertEqual(self.read(self.guest(), path, 404)["code"], "NOT_FOUND")
        self.assertEqual(self.read(guest, f"{CHARTS}/{uuid4()}", 404)["code"], "NOT_FOUND")
        for wrong in (f"{CHARTS}/khong-phai-uuid", path.upper().replace("/V1/CHARTS", CHARTS)):
            self.assertEqual(self.read(guest, wrong, 422)["code"], "VALIDATION_ERROR")
        self.assertEqual(guest.get(path + "/overview?year=2026").status_code, 422)
        self.assertEqual(guest.post(path + "/overview", headers=GUEST).status_code, 405)
        plain = self.enterContext(TestClient(create_app(), base_url="http://testserver"))
        self.assertEqual(self.read(plain, path, 403)["code"], "FORBIDDEN")

    def test_it_expires_with_the_draft(self) -> None:
        guest = self.guest()
        path = self.chart(guest)
        self.admin.execute(
            """
            UPDATE tuvi.previews SET created_at=created_at-interval '1 day',
                expires_at=clock_timestamp()-interval '1 second' WHERE preview_id=%s
            """,
            (self.draft_of(path),),
        )
        self.assertEqual(self.read(guest, path, 410)["code"], "PREVIEW_EXPIRED")

    def test_a_broken_library_does_not_take_the_chart_away(self) -> None:
        guest = self.guest()
        path = self.chart(guest)
        fault = OperationalError("select", {}, Exception("down"))
        for broken in (fault, TimeoutError(), KeyError("options")):
            with (
                self.subTest(broken),
                patch("src.adapters.knowledge.Shelf.serving", side_effect=broken),
            ):
                reply = self.read(guest, path, 503)
                self.assertEqual(reply["code"], "OVERVIEW_UNAVAILABLE")
                self.assertEqual(guest.get(path).status_code, 200)
        self.read(guest, path)

    def test_a_guest_reads_the_map_without_any_book(self) -> None:
        guest = self.guest()
        path = self.chart(guest)
        reply = guest.get(path + "/map")
        self.assertEqual(reply.status_code, 200, reply.text)
        body = checked(reply, CHARTS + "/{id}/map")
        self.assertEqual(len(body["palaces"]), 12)
        self.assertEqual(self.guest().get(path + "/map").status_code, 404)
        self.assertEqual(guest.get(path + "/map?year=2026").status_code, 422)
        with patch("apps.api.overview.chart_map", side_effect=ValueError):
            reply = guest.get(path + "/map")
        self.assertEqual(reply.status_code, 503)
        self.assertEqual(checked(reply, CHARTS + "/{id}/map")["code"], "MAP_UNAVAILABLE")
        self.assertEqual(guest.get(path).status_code, 200)

    def test_an_owner_reads_the_map_of_a_saved_chart(self) -> None:
        owner, other = self.account(), self.account()
        self.consent(owner, True)
        path = self.chart(owner)
        saved = f"{PROFILES}/{self.claim(owner, self.draft_of(path)).json()['id']}"
        reply = owner.get(saved + "/map")
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(checked(reply, PROFILES + "/{id}/map"), owner.get(path + "/map").json())
        for client, status in ((other, 404), (self.guest(), 401)):
            reply = client.get(saved + "/map")
            self.assertEqual(reply.status_code, status)
            checked(reply, PROFILES + "/{id}/map")
        ident = self.claim(owner, self.draft(owner)).json()["id"]
        self.assertEqual(owner.get(f"{PROFILES}/{ident}/map").status_code, 404)

    def test_an_owner_reads_the_saved_chart(self) -> None:
        self.serve("tri-thuc-1", book())
        owner, other = self.account(), self.account()
        self.consent(owner, True)
        path = self.chart(owner)
        draft = self.draft_of(path)
        saved = f"{PROFILES}/{self.claim(owner, draft).json()['id']}"
        reply = owner.get(saved + "/overview")
        self.assertEqual(reply.status_code, 200, reply.text)
        body = checked(reply, PROFILES + "/{id}/overview")
        self.assertEqual(body, self.read(owner, path))
        # It outlives the guest draft.
        self.admin.execute("DELETE FROM tuvi.previews WHERE preview_id=%s", (draft,))
        self.assertEqual(owner.get(saved + "/overview").json(), body)
        for client, status in ((other, 404), (self.guest(), 401)):
            reply = client.get(saved + "/overview")
            self.assertEqual(reply.status_code, status)
            checked(reply, PROFILES + "/{id}/overview")
        self.assertEqual(owner.get(saved + "/overview?a=1").status_code, 422)
        self.assertEqual(owner.get(PROFILES + "/x/overview").status_code, 422)
        # A profile saved without a chart has nothing to read.
        ident = self.claim(owner, self.draft(owner)).json()["id"]
        self.assertEqual(owner.get(f"{PROFILES}/{ident}/overview").status_code, 404)

    def test_the_rules_of_the_chart_decide_not_the_current_ones(self) -> None:
        self.serve("tri-thuc-1", book())
        guest = self.guest()
        path = self.chart(guest)
        later = replace(BUILTIN, version="TEST-2026.12")
        with (
            patch("src.adapters.database.Database.rules", return_value=later) as rules,
            patch("apps.api.overview.overview", return_value={}) as compose,
        ):
            guest.get(path + "/overview")
        self.assertEqual(rules.call_args.args, (RULES_VERSION,))
        self.assertIs(compose.call_args.args[-1], later)


def test_the_browser_never_needs_a_secret_for_it() -> None:
    """The guest cookie is the only credential, as for the chart."""
    operation = SPEC["paths"][CHARTS + "/{id}/overview"]["get"]
    assert operation["security"] == [{"guestSession": []}]
    assert Path(ROOT / "contracts/examples/overview.json").exists()
