"""FR-73/74/79. Staff boundary and rule releases through the real API and PostgreSQL."""

import os
import re
import time
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import psycopg
import yaml
from fastapi.testclient import TestClient
from httpx2 import Response
from jsonschema import Draft202012Validator, FormatChecker

from apps.api.main import create_app
from apps.worker.rule_check import step
from db.staff import grant
from src.adapters import releases
from src.application.staff import totp
from src.domain.rulesets import BUILTIN
from tests.unit import test_profiles_db as base
from tests.unit.test_profiles_db import AUTH, GUEST, PASSWORD, SOLAR

ADMIN = "/v1/admin"
RELEASES = ADMIN + "/releases"
NHAM = ["Thiên Lương", "Tử Vi", "Tả Phù", "Vũ Khúc"]
DOCUMENT = {"options": {"tu_hoa": "vn", "hoa_linh": "vn"}, "tables": {"tu_hoa": {"Nhâm": NHAM}}}
BUILD = "b" * 40
SPEC = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "contracts/openapi.yaml").read_text(encoding="utf-8")
)
_request = TestClient.request


def _checked_request(self: TestClient, method: str, url: Any, **options: Any) -> Response:
    """Send the request, then hold every staff reply against the published contract."""
    reply = _request(self, method, url, **options)
    path = str(url).split("?")[0]
    if path.startswith(ADMIN):
        found = path if path in SPEC["paths"] else re.sub("/[a-f0-9-]{36}(?=/|$)", "/{id}", path)
        answers = SPEC["paths"][found][method.lower()]["responses"]
        answer = answers[str(reply.status_code)]
        if "$ref" in answer:
            answer = SPEC["components"]["responses"][answer["$ref"].rsplit("/", 1)[1]]
        schema = answer["content"]["application/json"]["schema"]
        Draft202012Validator(
            schema | {"components": SPEC["components"]}, format_checker=FormatChecker()
        ).validate(reply.json())
    return reply


class AdminTest(base.ProfileTest):
    # Only the helpers of ProfileTest are wanted here, not its cases again.
    test_claim_serialization_and_expiry_do_not_destroy_independent_profile = None  # type: ignore[assignment]

    def setUp(self) -> None:
        super().setUp()
        self.enterContext(patch.dict(os.environ, {"ADMIN_ENABLED": "1"}))
        self.enterContext(patch.object(TestClient, "request", _checked_request))
        self.admin.execute("UPDATE tuvi.rule_channel SET stable=NULL,candidate=NULL,percent=0")

    def email(self, client: TestClient) -> str:
        return str(client.get("/v1/me").json()["email"])

    def member(self, *roles: str) -> TestClient:
        """A signed-in staff member with a confirmed device."""
        client = self.account()
        for role in roles:
            self.admin.execute(
                "INSERT INTO tuvi.staff_roles(account_id,role) "
                "SELECT id,%s FROM tuvi.accounts WHERE email=%s",
                (role, self.email(client)),
            )
        reply = self.post(client, "/mfa/enrolment", {"password": PASSWORD})
        self.assertEqual(reply.status_code, 200)
        code = totp(reply.json()["secret"], int(time.time()) // 30)
        self.assertEqual(self.post(client, "/mfa", {"code": code}).status_code, 200)
        return client

    def post(self, client: TestClient, path: str, body: dict[str, Any]) -> Response:
        return client.post(ADMIN + path, headers=AUTH, json=body)

    def draft_release(self, editor: TestClient, document: Any = None) -> dict[str, Any]:
        reply = self.post(
            editor,
            "/releases",
            {
                "version": "sach-" + uuid4().hex[:8],
                "document": document or DOCUMENT,
                "source": "Dữ liệu thử, chưa phải sách",
            },
        )
        self.assertEqual(reply.status_code, 201, reply.text)
        return dict(reply.json())

    def run_checks(self, build: str = BUILD) -> None:
        with self.connect("tuvi_worker") as worker:
            while step(worker, build):
                pass

    def approve(self, reviewer: TestClient, release: dict[str, Any], **other: str) -> Response:
        body = {
            "digest": release["digest"],
            "compared_with": release["compared_with"],
            "reason": "Đã đối chiếu",
        }
        return self.post(reviewer, f"/releases/{release['id']}/approve", body | other)

    def ready_release(
        self, editor: TestClient, reviewer: TestClient, document: Any = None
    ) -> dict[str, Any]:
        release = self.draft_release(editor, document)
        self.run_checks()
        reply = self.approve(reviewer, release)
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(reply.json()["state"], "approved")
        return release

    def publish(self, admin: TestClient, release: dict[str, Any], percent: int) -> Response:
        revision = admin.get(RELEASES).json()["channel"]["revision"]
        return self.post(
            admin,
            f"/releases/{release['id']}/publish",
            {"percent": percent, "revision": revision, "reason": "Phát hành thử"},
        )

    def rollback(self, admin: TestClient, version: str) -> Response:
        revision = admin.get(RELEASES).json()["channel"]["revision"]
        body = {"version": version, "revision": revision, "reason": "Quay lui thử"}
        return self.post(admin, "/releases/rollback", body)

    def test_role_matrix_over_http(self) -> None:
        missing = str(uuid4())
        body = {"reason": "x", "digest": "0" * 64, "compared_with": "x"}
        publish = {"percent": 100, "revision": 1, "reason": "x"}
        calls: dict[str, tuple[str, str, dict[str, Any] | None, set[str]]] = {
            "list": ("GET", "/releases", None, {"editor", "reviewer", "admin"}),
            "tables": ("GET", "/releases/tables", None, {"editor", "reviewer", "admin"}),
            "create": ("POST", "/releases", {"version": "!", "document": {}, "source": "x"},
                       {"editor"}),
            "check": ("POST", f"/releases/{missing}/check", {}, {"editor"}),
            "approve": ("POST", f"/releases/{missing}/approve", body, {"reviewer"}),
            "publish": ("POST", f"/releases/{missing}/publish", publish, {"admin"}),
            "rollback": ("POST", "/releases/rollback",
                         {"version": "none", "revision": 1, "reason": "x"}, {"admin"}),
            "metrics": ("GET", "/metrics", None, {"finance", "admin"}),
            "audit": ("GET", "/audit", None, {"admin"}),
            "staff": ("GET", "/staff", None, {"admin"}),
            "deletion": ("GET", f"/deletions/{missing}", None, {"support", "admin"}),
        }  # fmt: skip
        for role in ("editor", "reviewer", "support", "finance", "admin"):
            client = self.member(role)
            for name, (method, path, data, allowed) in calls.items():
                with self.subTest(role=role, call=name):
                    reply = client.request(method, ADMIN + path, headers=AUTH, json=data)
                    if role in allowed:
                        self.assertNotEqual(reply.status_code, 403, reply.text)
                        self.assertLess(reply.status_code, 500)
                    else:
                        self.assertEqual(
                            (reply.status_code, reply.json()["code"]), (403, "FORBIDDEN")
                        )

    def test_session_role_and_code_are_all_needed(self) -> None:
        stranger = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
        self.assertEqual(stranger.get(ADMIN + "/me").status_code, 401)
        customer = self.account()
        self.assertEqual(customer.get(ADMIN + "/me").status_code, 403)

        person = self.account()
        grant(self.email(person), host=self.socket, secret=Path(self.socket) / "migrator")
        me = person.get(ADMIN + "/me").json()
        self.assertEqual((me["roles"], me["mfa"], me["permissions"]), (["admin"], "enrol", []))
        self.assertEqual(person.get(RELEASES).json()["code"], "MFA_REQUIRED")
        wrong = self.post(person, "/mfa/enrolment", {"password": "Sai mat khau 0000"})
        self.assertEqual(wrong.json()["code"], "REAUTH_FAILED")
        secret = self.post(person, "/mfa/enrolment", {"password": PASSWORD}).json()["secret"]
        stored = self.admin.execute(
            "SELECT encrypted_secret FROM tuvi.staff_totp t JOIN tuvi.accounts a "
            "ON a.id=t.account_id WHERE a.email=%s",
            (self.email(person),),
        ).fetchone()
        assert stored is not None
        self.assertNotIn(secret.encode(), bytes(stored[0]))

        code = totp(secret, int(time.time()) // 30)
        bad = f"{(int(code) + 1) % 10**6:06d}"
        self.assertEqual(self.post(person, "/mfa", {"code": bad}).json()["code"], "INVALID_CODE")
        self.assertEqual(self.post(person, "/mfa", {"code": code}).status_code, 200)
        self.assertEqual(person.get(RELEASES).status_code, 200)
        # The same code cannot open a second session, and a confirmed device is not replaced.
        other = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
        credentials = {"email": self.email(person), "password": PASSWORD}
        other.post("/v1/sessions", headers=AUTH, json=credentials)
        self.assertEqual(other.get(RELEASES).json()["code"], "MFA_REQUIRED")
        self.assertEqual(self.post(other, "/mfa", {"code": code}).json()["code"], "INVALID_CODE")
        self.assertEqual(
            self.post(other, "/mfa/enrolment", {"password": PASSWORD}).json()["code"],
            "ALREADY_ENROLLED",
        )
        for _ in range(8):
            last = self.post(other, "/mfa", {"code": "000000"})
        self.assertEqual((last.status_code, last.json()["code"]), (429, "RATE_LIMITED"))
        # Commands need the header that a cross-site form cannot set.
        self.assertEqual(person.post(RELEASES, json={}).status_code, 403)

    def test_roles_are_live_and_nobody_changes_their_own(self) -> None:
        admin, editor = self.member("admin"), self.member("editor")
        change = {"email": self.email(admin), "roles": ["admin", "reviewer"], "reason": "x"}
        reply = admin.put(ADMIN + "/staff", headers=AUTH, json=change)
        self.assertEqual((reply.status_code, reply.json()["code"]), (403, "OWN_ROLES"))
        self.assertEqual(editor.get(RELEASES).status_code, 200)
        removal = {"email": self.email(editor), "roles": [], "reason": "Rời nhóm"}
        self.assertEqual(admin.put(ADMIN + "/staff", headers=AUTH, json=removal).status_code, 200)
        # Same session, next request.
        self.assertEqual(editor.get(RELEASES).status_code, 403)
        unknown = removal | {"email": "nobody@example.test"}
        self.assertEqual(admin.put(ADMIN + "/staff", headers=AUTH, json=unknown).status_code, 404)
        first = admin.get(ADMIN + "/audit").json()["items"][0]
        self.assertEqual((first["action"], first["reason"]), ("staff.roles", "Rời nhóm"))
        self.assertEqual(first["actor"], self.email(admin))
        with (
            self.connect("tuvi_api") as api,
            self.assertRaises(psycopg.errors.InsufficientPrivilege),
        ):
            api.execute("DELETE FROM tuvi.audit_log")

    def test_draft_check_and_refusals(self) -> None:
        editor = self.member("editor")
        for document, field in (
            ({"options": DOCUMENT["options"]}, "document"),
            (DOCUMENT | {"tables": {"tu_hoa": {"Nhâm": NHAM[:3]}}}, "tables.tu_hoa.Nhâm"),
        ):
            reply = self.post(
                editor, "/releases", {"version": "sach-x", "document": document, "source": "x"}
            )
            self.assertEqual((reply.status_code, reply.json()["field"]), (422, field))
        same = {"version": "sach-x", "document": DOCUMENT | {"tables": {}}, "source": "x"}
        self.assertEqual(self.post(editor, "/releases", same).json()["code"], "NO_CHANGES")
        release = self.draft_release(editor)
        self.assertEqual(release["state"], "checking")
        self.assertEqual([c["row"] for c in release["changes"]], ["Nhâm"])
        again = {"version": release["version"], "document": DOCUMENT, "source": "x"}
        self.assertEqual(self.post(editor, "/releases", again).json()["code"], "VERSION_EXISTS")

        with self.connect("tuvi_worker") as worker:
            self.assertEqual(step(worker, BUILD), "running")
            self.assertEqual(editor.get(f"{RELEASES}/{release['id']}").json()["check"]["done"], 60)
            self.assertEqual(
                self.post(editor, f"/releases/{release['id']}/check", {}).json()["code"],
                "CHECK_RUNNING",
            )
            # A worker with other code starts over instead of finishing a mixed run.
            self.assertEqual(step(worker, "c" * 40), "running")
            self.assertEqual(editor.get(f"{RELEASES}/{release['id']}").json()["check"]["done"], 60)
        self.run_checks("c" * 40)
        self.assertEqual(editor.get(f"{RELEASES}/{release['id']}").json()["state"], "recheck")
        self.assertEqual(self.post(editor, f"/releases/{release['id']}/check", {}).status_code, 202)
        self.run_checks()
        detail = editor.get(f"{RELEASES}/{release['id']}").json()
        self.assertEqual((detail["state"], detail["check"]["done"]), ("checked", 240))
        self.assertEqual(detail["check"]["changed"], 240)
        self.assertEqual(detail["check"]["approved"], 0)

    def test_approval_needs_another_person_and_the_same_document(self) -> None:
        both, reviewer, admin = (
            self.member("editor", "reviewer"), self.member("reviewer"), self.member("admin")
        )  # fmt: skip
        release = self.draft_release(both)
        self.assertEqual(self.approve(reviewer, release).json()["code"], "RELEASE_NOT_READY")
        self.assertEqual(self.publish(admin, release, 100).json()["code"], "RELEASE_NOT_READY")
        self.run_checks()
        self.assertEqual(self.approve(both, release).json()["code"], "SELF_APPROVAL")
        with self.connect("tuvi_api") as api, self.assertRaises(psycopg.errors.CheckViolation):
            api.execute(
                "INSERT INTO tuvi.rule_approvals(release_id,digest,baseline,approver,reason) "
                "SELECT id,digest,'x',author,'x' FROM tuvi.rule_releases WHERE id=%s",
                (release["id"],),
            )
        for other in ({"digest": "0" * 64}, {"compared_with": "sach-khac"}):
            reply = self.approve(reviewer, release, **other)
            self.assertEqual(reply.json()["code"], "RELEASE_CHANGED")
        self.assertEqual(self.approve(reviewer, release).status_code, 200)
        # The approval stops counting when the reviewer loses the role.
        gone = {"email": self.email(reviewer), "roles": ["support"], "reason": "Đổi việc"}
        self.assertEqual(admin.put(ADMIN + "/staff", headers=AUTH, json=gone).status_code, 200)
        self.assertEqual(admin.get(f"{RELEASES}/{release['id']}").json()["state"], "approval_void")
        self.assertEqual(self.publish(admin, release, 100).json()["code"], "RELEASE_NOT_READY")

    def test_failed_sample_blocks_the_release(self) -> None:
        editor, reviewer = self.member("editor"), self.member("reviewer")
        release = self.draft_release(editor)
        wrong = {"id": "A1", "input": SOLAR, "expected": {"heaven": {"cuc": "?"}}}
        with (
            patch("apps.worker.rule_check.SAMPLES", (wrong,)),
            patch("src.domain.rule_samples.run.__defaults__", ((wrong,),)),
        ):
            self.run_checks()
        detail = editor.get(f"{RELEASES}/{release['id']}").json()
        self.assertEqual(detail["state"], "failed")
        self.assertEqual(detail["check"]["failures"], [{"id": "A1", "fields": ["heaven.cuc"]}])
        self.assertEqual(self.approve(reviewer, release).json()["code"], "RELEASE_NOT_READY")

    def chart(self, client: TestClient, version: str, draft: str) -> Response:
        return client.post(
            "/v1/charts",
            headers={**GUEST, "Idempotency-Key": str(uuid4())},
            json={"preview_id": draft, "expected_rules_version": version, "confirmed": True},
        )

    def test_publish_serve_and_roll_back(self) -> None:
        editor, reviewer, admin = (
            self.member("editor"), self.member("reviewer"), self.member("admin")
        )  # fmt: skip
        visitor = self.enterContext(TestClient(create_app(), base_url="https://testserver"))

        def preview() -> tuple[str, str]:
            reply = visitor.post("/v1/charts/preview", headers=GUEST, json=SOLAR).json()
            return reply["rules_version"], reply["preview_id"]

        self.assertEqual(preview()[0], BUILTIN.version)
        release = self.ready_release(editor, reviewer)
        stale = {"percent": 100, "revision": 99999, "reason": "x"}
        self.assertEqual(
            self.post(admin, f"/releases/{release['id']}/publish", stale).json()["code"],
            "CHANNEL_CHANGED",
        )
        self.assertEqual(self.publish(admin, release, 100).json()["state"], "stable")
        version, draft = preview()
        self.assertEqual(version, release["version"])
        created = self.chart(visitor, version, draft)
        self.assertEqual(created.status_code, 201, created.text)
        path = created.json()["links"]["self"]
        facts = visitor.get(path).json()
        self.assertEqual(facts["rules_version"], version)
        layer = visitor.get(path + "/periods?year=2032").json()
        self.assertIn("Tả Phù", [item["star"] for item in layer["hoa"]])

        waiting = preview()[1]
        self.assertEqual(self.rollback(admin, "sach-khong-co").status_code, 404)
        reply = self.rollback(admin, BUILTIN.version).json()
        self.assertEqual(reply["channel"]["stable"], BUILTIN.version)
        self.assertEqual(self.rollback(admin, BUILTIN.version).json()["code"], "ALREADY_STABLE")
        # The old chart and its yearly layer read exactly as before. A draft on the withdrawn
        # version must be confirmed again, and new drafts use the restored version.
        self.assertEqual(visitor.get(path).json(), facts)
        self.assertEqual(visitor.get(path + "/periods?year=2032").json(), layer)
        refused = self.chart(visitor, version, waiting)
        self.assertEqual((refused.status_code, refused.json()["code"]), (409, "RULES_CHANGED"))
        self.assertEqual(preview()[0], BUILTIN.version)
        # A version that was published once can be pointed at again without a new approval.
        self.assertEqual(self.rollback(admin, version).status_code, 200)
        self.assertEqual(preview()[0], version)

    def test_partial_rollout_is_stable_per_visitor(self) -> None:
        editor, reviewer, admin = (
            self.member("editor"), self.member("reviewer"), self.member("admin")
        )  # fmt: skip
        release = self.ready_release(editor, reviewer)
        self.assertEqual(self.publish(admin, release, 30).json()["state"], "candidate")
        shown = {}
        for share in (29, 30):
            visitor = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
            with patch.object(releases, "bucket", return_value=share):
                reply = visitor.post("/v1/charts/preview", headers=GUEST, json=SOLAR).json()
                shown[share] = reply["rules_version"]
                created = self.chart(visitor, reply["rules_version"], reply["preview_id"])
                self.assertEqual(created.status_code, 201)
        self.assertEqual(shown, {29: release["version"], 30: BUILTIN.version})
        self.assertEqual(self.publish(admin, release, 60).json()["state"], "candidate")
        self.assertEqual(self.rollback(admin, BUILTIN.version).status_code, 200)
        channel = admin.get(RELEASES).json()["channel"]
        self.assertEqual((channel["candidate"], channel["percent"]), (None, 0))

    def test_a_trial_that_lost_its_approval_cannot_reach_everybody(self) -> None:
        editor, reviewer, second, admin = (
            self.member("editor"), self.member("reviewer"), self.member("reviewer"),
            self.member("admin"),
        )  # fmt: skip
        release = self.ready_release(editor, reviewer)
        self.assertEqual(self.publish(admin, release, 5).json()["state"], "candidate")
        gone = {"email": self.email(reviewer), "roles": [], "reason": "Rời nhóm"}
        self.assertEqual(admin.put(ADMIN + "/staff", headers=AUTH, json=gone).status_code, 200)
        self.assertEqual(self.publish(admin, release, 100).json()["code"], "RELEASE_NOT_READY")
        # A trial was never the version for everybody, so there is nothing to roll back to.
        self.assertEqual(self.rollback(admin, BUILTIN.version).status_code, 200)
        self.assertEqual(self.rollback(admin, release["version"]).status_code, 404)
        view = admin.get(f"{RELEASES}/{release['id']}").json()
        self.assertEqual((view["state"], view["review"]), ("approval_void", "approval_void"))
        # Another reviewer can take over, also while the trial is running.
        self.assertEqual(self.approve(second, release).json()["state"], "approved")
        self.assertEqual(self.publish(admin, release, 5).json()["state"], "candidate")
        self.admin.execute("DELETE FROM tuvi.staff_roles WHERE role='reviewer'")
        self.assertEqual(admin.get(f"{RELEASES}/{release['id']}").json()["review"], "approval_void")
        third = self.member("reviewer")
        self.assertEqual(self.approve(third, release).json()["state"], "candidate")
        self.assertEqual(self.publish(admin, release, 100).json()["state"], "stable")

    def test_an_approval_covers_only_the_version_it_was_compared_with(self) -> None:
        editor, reviewer, admin = (
            self.member("editor"), self.member("reviewer"), self.member("admin")
        )  # fmt: skip
        first = self.ready_release(editor, reviewer)
        canh = ["Thái Dương", "Vũ Khúc", "Thái Âm", "Thiên Đồng"]
        second = self.ready_release(
            editor, reviewer, DOCUMENT | {"tables": {"tu_hoa": {"Canh": canh}}}
        )
        self.assertEqual([item["row"] for item in second["changes"]], ["Canh"])
        self.assertEqual(self.publish(admin, first, 100).json()["state"], "stable")
        # Publishing the second one now would also undo the first one. Nobody approved that.
        self.assertEqual(self.publish(admin, second, 100).json()["code"], "RELEASE_NOT_READY")
        view = editor.get(f"{RELEASES}/{second['id']}").json()
        self.assertEqual(view["state"], "recheck")
        self.assertEqual({item["row"] for item in view["changes"]}, {"Nhâm", "Canh"})
        self.assertEqual(self.post(editor, f"/releases/{second['id']}/check", {}).status_code, 202)
        self.run_checks()
        view = editor.get(f"{RELEASES}/{second['id']}").json()
        self.assertEqual(view["state"], "checked")
        # A page still showing the old comparison cannot approve the new one.
        self.assertEqual(self.approve(reviewer, second).json()["code"], "RELEASE_CHANGED")
        self.assertEqual(self.approve(reviewer, view).json()["state"], "approved")
        self.assertEqual(self.publish(admin, second, 100).json()["state"], "stable")

    def test_a_visitor_keeps_one_side_after_deleting_drafts(self) -> None:
        editor, reviewer, admin = (
            self.member("editor"), self.member("reviewer"), self.member("admin")
        )  # fmt: skip
        release = self.ready_release(editor, reviewer)
        self.assertEqual(self.publish(admin, release, 50).json()["state"], "candidate")
        for _ in range(4):
            visitor = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
            seen, tokens = set(), set()
            for _ in range(5):
                reply = visitor.post("/v1/charts/preview", headers=GUEST, json=SOLAR).json()
                seen.add(reply["rules_version"])
                tokens.add(visitor.cookies["tuvi_guest"])
                body = {"preview_id": reply["preview_id"]}
                gone = visitor.post("/v1/charts/preview/delete", headers=GUEST, json=body)
                self.assertEqual(gone.status_code, 200)
            self.assertEqual((len(seen), len(tokens)), (1, 5))

    def test_leaving_staff_ends_every_open_code_pass(self) -> None:
        admin, editor = self.member("admin"), self.member("editor")
        address = self.email(editor)
        for roles in ([], ["editor"]):
            change = {"email": address, "roles": roles, "reason": "Đổi thiết bị"}
            reply = admin.put(ADMIN + "/staff", headers=AUTH, json=change)
            self.assertEqual(reply.status_code, 200)
        other = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
        other.post("/v1/sessions", headers=AUTH, json={"email": address, "password": PASSWORD})
        secret = self.post(other, "/mfa/enrolment", {"password": PASSWORD}).json()["secret"]
        code = totp(secret, int(time.time()) // 30)
        self.assertEqual(self.post(other, "/mfa", {"code": code}).status_code, 200)
        # The older session passed with the previous device only.
        self.assertEqual(editor.get(RELEASES).json()["code"], "MFA_REQUIRED")

    def test_metrics_and_deletion_status_expose_no_personal_data(self) -> None:
        self.admin.execute("TRUNCATE tuvi.usage_counters")
        admin, support = self.member("admin"), self.member("support")
        with TestClient(create_app(), base_url="https://testserver") as owner:
            owner.cookies = self.account().cookies
            self.consent(owner, True)
            ident = self.claim(owner, self.draft(owner)).json()["id"]
            owner.request(
                "DELETE", f"/v1/profiles/{ident}", headers=AUTH, json={"password": PASSWORD}
            )
        # Leaving the context stops that app, which writes its counters.
        reply = support.get(f"{ADMIN}/deletions/{ident}")
        self.assertEqual(reply.json()["status"], "pending")
        self.assertEqual(reply.json().keys(), {"id", "status", "requested_at", "completed_at"})
        data = admin.get(ADMIN + "/metrics?days=1")
        self.assertEqual(data.status_code, 200, data.text)
        body = data.json()
        events = {row["rules_version"]: row for row in body["events"]}
        self.assertEqual(events[BUILTIN.version]["preview"], 1)
        self.assertEqual(events["none"]["profile"], 1)
        self.assertIn("BACKUP_MISSING", body["alerts"])
        self.assertEqual(body["operations"]["deletions_pending"], 1)
        for private in (SOLAR["date"], ident, "example.test"):
            self.assertNotIn(private, data.text)
        for query in ("?days=0", "?days=91", "?days=x", "?hours=1"):
            self.assertEqual(admin.get(ADMIN + "/metrics" + query).status_code, 422)

    def test_admin_switch(self) -> None:
        # Without the switch the paths do not exist, so the contract has no reply for them.
        with (
            patch.dict(os.environ, {"ADMIN_ENABLED": "0"}),
            patch.object(TestClient, "request", _request),
        ):
            client = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
            self.assertEqual(client.get(ADMIN + "/me").status_code, 404)
        with (
            patch.dict(os.environ, {"ACCOUNTS_ENABLED": "0"}),
            self.assertRaisesRegex(ValueError, "ADMIN_ENABLED"),
        ):
            create_app()
