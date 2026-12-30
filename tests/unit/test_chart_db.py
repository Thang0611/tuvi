"""FR-10–14. Chart snapshots in a disposable cluster on a private socket."""

import json
import os
import secrets
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, sleep
from typing import Any
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

from apps.api.main import create_app
from src.domain.chart import RULES_VERSION
from tests.unit.test_db_foundation import ROOT, TemporaryPostgres

CHARTS = "/v1/charts"
PREVIEW = CHARTS + "/preview"
HEADER = {"X-Tuvi-Preview": "1"}
SOLAR = json.loads((ROOT / "contracts/examples/preview-solar.json").read_text())
VERSION = RULES_VERSION


def command(ident: str, rules: str = VERSION) -> dict[str, Any]:
    return {"preview_id": ident, "expected_rules_version": rules, "confirmed": True}


class ChartTest(TemporaryPostgres):
    def setUp(self) -> None:
        for name in ("status_admin", "status_viewer", "redis"):
            (Path(self.socket) / name).write_text(secrets.token_hex(32))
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
                ),
                clear=True,
            )
        )
        self.client = self.guest()
        self.admin = self.enterContext(self.connect("bootstrap"))
        self.addCleanup(self.admin.execute, "DELETE FROM tuvi.previews")

    def guest(self) -> TestClient:
        return self.enterContext(TestClient(create_app(), base_url="https://testserver"))

    def draft(self, **changes: Any) -> str:
        data = {**SOLAR, "nickname": "QA_PRIVATE", "context": {"work": "other"}, **changes}
        result = self.client.post(PREVIEW, headers=HEADER, json=data)
        self.assertEqual(result.status_code, 200)
        return str(result.json()["preview_id"])

    def create(self, ident: str, key: str = "", rules: str = VERSION, status: int = 201) -> str:
        r = self.client.post(
            CHARTS,
            headers={**HEADER, "Idempotency-Key": key or str(uuid4())},
            json=command(ident, rules),
        )
        self.assertEqual(r.status_code, status)
        if status != 201:
            return str(r.json()["code"])
        link = CHARTS + "/" + str(UUID(r.json()["chart_version_id"]))
        self.assertEqual(r.json()["status"], "ready")
        self.assertEqual(r.json()["links"], {"self": link})
        return link

    def test_read_original_and_revoke(self) -> None:
        ident = self.draft()
        key = str(uuid4())
        link = self.create(ident, key)
        self.assertEqual(self.create(ident, key), link)
        self.assertEqual(self.create(ident), link)
        response = self.client.get(link)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("QA_PRIVATE", response.text)
        self.assertNotIn("context", response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        spec = yaml.safe_load((ROOT / "contracts/openapi.yaml").read_text())
        body = spec["paths"][CHARTS + "/{id}"]["get"]["responses"]["200"]["content"]
        Draft202012Validator(
            body["application/json"]["schema"], format_checker=FormatChecker()
        ).validate(response.json())
        facts = response.json()
        self.assertEqual(facts.pop("chart_version_id"), link.split("/")[-1])
        self.assertIs(facts["is_example"], False)
        self.assertEqual(facts["status"], "unverified")
        self.assertEqual(len(facts["palaces"]), 12)
        example = json.loads((ROOT / "contracts/examples/chart.json").read_text())
        del example["chart_version_id"]
        self.assertEqual(facts, example)
        row = self.admin.execute(
            """SELECT rules_version, calendar_version, tuvi_crypto.pgp_sym_decrypt(
                encrypted_facts,%s)::jsonb FROM tuvi.chart_versions WHERE preview_id=%s""",
            (self.client.cookies["tuvi_guest"], ident),
        ).fetchone()
        self.assertEqual(row, (VERSION, facts["calendar_version"], facts))
        os.environ["CHART_ENABLED"] = "0"
        disabled = self.guest()
        disabled.cookies.update(self.client.cookies)
        with patch("src.domain.chart.build_chart", side_effect=AssertionError):
            self.assertEqual(disabled.get(link).json(), response.json())
        result = disabled.post(
            CHARTS, headers={**HEADER, "Idempotency-Key": str(uuid4())}, json=command(self.draft())
        )
        self.assertEqual(result.status_code, 422)
        self.assertEqual(result.json()["code"], "RULE_PENDING")
        self.assertEqual(
            self.client.post(
                PREVIEW + "/delete", headers=HEADER, json={"preview_id": ident}
            ).status_code,
            200,
        )
        self.assertEqual(disabled.get(link).status_code, 404)
        self.assertEqual(self.create(ident, key, status=404), "NOT_FOUND")
        for table in ("chart_versions", "chart_requests"):
            self.assertEqual(
                self.admin.execute(f"SELECT count(*) FROM tuvi.{table}").fetchone(), (0,)
            )

    def test_guest_scope_and_confirmation(self) -> None:
        first = self.draft()
        key = str(uuid4())
        stranger = self.guest()
        other = stranger.post(PREVIEW, headers=HEADER, json=SOLAR).json()["preview_id"]
        headers = {**HEADER, "Idempotency-Key": key}
        self.assertEqual(
            stranger.post(CHARTS, headers=headers, json=command(first)).status_code, 404
        )
        self.assertEqual(self.create(first, key, "old", 409), "RULES_CHANGED")
        link = self.create(first, key)
        self.assertEqual(stranger.get(link).status_code, 404)
        foreign = stranger.post(CHARTS, headers=headers, json=command(other))
        self.assertEqual(foreign.status_code, 201)
        self.assertEqual(self.client.get(foreign.json()["links"]["self"]).status_code, 404)
        # Any birth with a known hour gives a chart. Without the hour there is nothing to cast.
        male = self.client.get(self.create(self.draft(sex="male"))).json()
        self.assertEqual((male["basis"]["sex"], male["heaven"]["polarity"]), ("male", "Âm nam"))
        unknown = self.draft(time={"kind": "unknown"})
        self.assertEqual(self.create(unknown, status=422), "RULE_PENDING")
        self.assertEqual(self.create(unknown, rules="pending-d03", status=409), "RULES_CHANGED")
        self.assertEqual(self.create(first, key, "old", 409), "RULES_CHANGED")

    def test_concurrent_clicks_and_key_reuse(self) -> None:
        key = str(uuid4())
        first, second = self.draft(), self.draft()
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = [pool.submit(self.create, first, k) for k in (key, key, "", "")]
            self.assertEqual(len({job.result() for job in jobs}), 1)
            self.assertEqual(self.create(second, key, status=409), "IDEMPOTENCY_CONFLICT")
            self.assertEqual(
                self.admin.execute("SELECT count(*) FROM tuvi.chart_versions").fetchone(), (1,)
            )
            third = self.draft()
            headers = {**HEADER, "Idempotency-Key": str(uuid4())}
            responses = [
                pool.submit(self.client.post, CHARTS, headers=headers, json=command(i))
                for i in (second, third)
            ]
            self.assertCountEqual([job.result().status_code for job in responses], [201, 409])
            self.assertEqual(
                self.admin.execute("SELECT count(*) FROM tuvi.chart_versions").fetchone(), (2,)
            )

    def test_delete_while_create_waits_for_draft(self) -> None:
        ident = self.draft()
        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.admin.transaction():
                self.admin.execute("DELETE FROM tuvi.previews WHERE preview_id=%s", (ident,))
                pending = pool.submit(self.create, ident, status=404)
                deadline = monotonic() + 1
                while not self.admin.execute(
                    """SELECT 1 FROM pg_locks
                        WHERE NOT granted AND pg_backend_pid()=ANY(pg_blocking_pids(pid))"""
                ).fetchone():
                    if monotonic() >= deadline:
                        self.fail("Create did not wait for the deleting transaction")
                    sleep(0.01)
            self.assertEqual(pending.result(), "NOT_FOUND")
        for table in ("chart_versions", "chart_requests"):
            self.assertEqual(
                self.admin.execute(f"SELECT count(*) FROM tuvi.{table}").fetchone(), (0,)
            )

    def test_db_rejects_duplicate_and_cross_session_links(self) -> None:
        ident = self.draft()
        self.create(ident)
        with self.assertRaises(psycopg.errors.UniqueViolation):
            self.admin.execute(
                """INSERT INTO tuvi.chart_versions
                   (preview_id,session_hash,rules_version,calendar_version,encrypted_facts)
                   SELECT preview_id,session_hash,rules_version,calendar_version,encrypted_facts
                   FROM tuvi.chart_versions"""
            )
        with self.assertRaises(psycopg.errors.ForeignKeyViolation):
            self.admin.execute(
                """INSERT INTO tuvi.chart_requests (preview_id,session_hash,idempotency_key)
                   VALUES (%s,sha256('other'),gen_random_uuid())""",
                (ident,),
            )
        with self.assertRaises(psycopg.errors.ForeignKeyViolation):
            self.admin.execute("UPDATE tuvi.chart_versions SET session_hash=sha256('other')")

    def test_expiry_and_purge(self) -> None:
        ident = self.draft()
        link = self.create(ident)
        self.admin.execute(
            """UPDATE tuvi.previews SET created_at=now()-interval '25 hours',
                expires_at=now()-interval '1 hour' WHERE preview_id=%s""",
            (ident,),
        )
        self.assertEqual(self.create(ident, status=410), "PREVIEW_EXPIRED")
        self.assertEqual(self.client.get(link).status_code, 410)
        self.admin.execute("SELECT tuvi.purge_previews()")
        self.assertEqual(self.create(ident, status=410), "PREVIEW_EXPIRED")
        self.assertEqual(self.client.get(link).status_code, 404)

    def test_corrupt_snapshot(self) -> None:
        ident = self.draft()
        link = self.create(ident)
        key = str(uuid4())
        stranger = self.guest()
        stranger.post(PREVIEW, headers=HEADER, json=SOLAR)
        for expression in ("tuvi_crypto.pgp_sym_encrypt('{}',%s)", "decode('00','hex')"):
            self.admin.execute(
                f"UPDATE tuvi.chart_versions SET encrypted_facts={expression}",
                (self.client.cookies["tuvi_guest"],) if "%s" in expression else (),
            )
            self.assertEqual(stranger.get(link).status_code, 404)
            r = self.client.get(link)
            self.assertEqual(r.status_code, 503)
            self.assertEqual(r.json()["code"], "CHART_UNAVAILABLE")
            self.assertEqual(self.create(ident, key, status=503), "CHART_UNAVAILABLE")
        log = (Path(self.socket) / "log").read_text()
        for value in (
            ident,
            link.split("/")[-1],
            key,
            self.client.cookies["tuvi_guest"],
            "QA_PRIVATE",
        ):
            self.assertFalse(value in log, "Private chart data in PostgreSQL log")

    def test_invalid_engine_rolls_back(self) -> None:
        ident = self.draft()
        key = str(uuid4())
        with patch("src.domain.chart.build_chart", return_value={"palaces": []}):
            self.assertEqual(self.create(ident, key, status=503), "CHART_UNAVAILABLE")
        self.assertEqual(
            self.admin.execute("SELECT count(*) FROM tuvi.chart_requests").fetchone(), (0,)
        )
        self.create(self.draft(), key)

    def test_rollback_and_privileges(self) -> None:
        ident = self.draft()
        link = self.create(ident)
        for role in ("tuvi_api", "tuvi_worker"):
            with self.connect(role) as conn:
                for sql in (
                    "SELECT * FROM tuvi.chart_versions",
                    "UPDATE tuvi.chart_versions SET encrypted_facts=NULL",
                    "DELETE FROM tuvi.chart_requests",
                    "SELECT tuvi_crypto.pgp_sym_decrypt(NULL,NULL)",
                ):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        conn.execute(sql)
                if role == "tuvi_worker":
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        conn.execute("SELECT * FROM tuvi.read_chart(NULL,NULL)")
        with self.assertRaises(subprocess.CalledProcessError):
            self.migrate("downgrade", "0003_previews")
        self.assertEqual(self.client.get(link).status_code, 200)
        self.admin.execute("DELETE FROM tuvi.previews")
        self.migrate("downgrade", "0003_previews")
        table = self.admin.execute("SELECT to_regclass('tuvi.chart_versions')").fetchone()
        self.assertEqual(table, (None,))
        self.migrate("upgrade", "head")
        self.create(self.draft())
