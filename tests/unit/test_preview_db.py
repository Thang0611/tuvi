"""FR-07/08. Exercise preview ownership, expiry and encryption in disposable PostgreSQL."""

import hashlib
import secrets
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg

from tests.unit.test_db_foundation import TemporaryPostgres

CREATE = "SELECT * FROM tuvi.save_preview(%s,%s,%s,%s,%s)"
DELETE = "SELECT tuvi.delete_preview(%s,%s)"
DATA = ('{"input":{"time":{"kind":"unknown"}}}', "QA_MARKER", '{"work":"other"}')


class PreviewTest(TemporaryPostgres):
    def test_drafts(self) -> None:
        key = secrets.token_hex(32)
        stranger = secrets.token_hex(32)
        with self.connect("bootstrap") as admin, self.connect("tuvi_api") as api:
            first, expiry, rotated = api.execute(CREATE, (stranger, key, *DATA)).fetchone() or ()
            self.assertTrue(rotated)
            second, _, rotated = (
                api.execute(CREATE, (key, secrets.token_hex(32), DATA[0], None, None)).fetchone()
                or ()
            )
            self.assertFalse(rotated)
            self.assertNotEqual(first, second)
            row = admin.execute(
                """SELECT session_hash,
                   tuvi_crypto.pgp_sym_decrypt(encrypted_input,%s),
                   tuvi_crypto.pgp_sym_decrypt(encrypted_nickname,%s),
                   tuvi_crypto.pgp_sym_decrypt(encrypted_context,%s),
                   expires_at, expires_at-created_at=interval '24 hours'
                   FROM tuvi.previews WHERE preview_id=%s""",
                (key, key, key, first),
            ).fetchone()
            self.assertEqual(
                row, (hashlib.sha256(bytes.fromhex(key)).digest(), *DATA, expiry, True)
            )
            self.assertEqual(api.execute(DELETE, (stranger, first)).fetchone(), ("missing",))
            self.assertEqual(api.execute(DELETE, (key, first)).fetchone(), ("deleted",))
            self.assertEqual(api.execute(DELETE, (key, first)).fetchone(), ("missing",))
            self.assertEqual(api.execute(DELETE, (key, second)).fetchone(), ("deleted",))

    def test_expiry(self) -> None:
        key = secrets.token_hex(32)
        with self.connect("tuvi_migrator") as editor, self.connect("tuvi_api") as api:
            for sweep in (False, True):
                ident, _, _ = api.execute(CREATE, (None, key, *DATA)).fetchone() or ()
                editor.execute(
                    """UPDATE tuvi.previews SET created_at=now()-interval '25 hours',
                        expires_at=now()-interval '1 hour' WHERE preview_id=%s""",
                    (ident,),
                )
                if sweep:
                    api.execute("SELECT tuvi.purge_previews()")
                self.assertEqual(
                    api.execute(DELETE, (secrets.token_hex(32), ident)).fetchone(), ("missing",)
                )
                self.assertEqual(api.execute(DELETE, (key, ident)).fetchone(), ("expired",))
                self.assertIsNone(
                    editor.execute(
                        "SELECT * FROM tuvi.previews WHERE preview_id=%s", (ident,)
                    ).fetchone()
                )

    def test_purge_removes_expiry_markers_after_grace(self) -> None:
        key = secrets.token_hex(32)
        with self.connect("tuvi_migrator") as editor, self.connect("tuvi_api") as api:
            ident, _, _ = api.execute(CREATE, (None, key, *DATA)).fetchone() or ()
            editor.execute(
                """UPDATE tuvi.previews SET created_at=now()-interval '25 hours',
                    expires_at=now()-interval '1 hour' WHERE preview_id=%s""",
                (ident,),
            )
            api.execute("SELECT tuvi.purge_previews()")
            self.assertEqual(
                editor.execute(
                    """UPDATE tuvi.expired_previews SET expires_at=now()-interval '25 hours'
                   WHERE preview_id=%s""",
                    (ident,),
                ).rowcount,
                1,
            )
            api.execute("SELECT tuvi.purge_previews()")
            self.assertIsNone(
                editor.execute(
                    "SELECT * FROM tuvi.expired_previews WHERE preview_id=%s", (ident,)
                ).fetchone()
            )

    def test_privileges(self) -> None:
        for role in ("tuvi_api", "tuvi_worker"):
            with self.connect(role) as client:
                for table in ("previews", "expired_previews"):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        client.execute(f"SELECT * FROM tuvi.{table}")
                if role == "tuvi_worker":
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        client.execute("SELECT tuvi.purge_previews()")

    def test_concurrent_delete(self) -> None:
        key = secrets.token_hex(32)
        with self.connect("tuvi_api") as a, self.connect("tuvi_api") as b:
            ident, _, _ = a.execute(CREATE, (None, key, *DATA)).fetchone() or ()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = [pool.submit(c.execute, DELETE, (key, ident)) for c in (a, b)]
                self.assertCountEqual(
                    [r.result().fetchone() for r in results], [("deleted",), ("missing",)]
                )

    def test_failed_statement_hides_params(self) -> None:
        marker = secrets.token_hex(32)
        with self.connect("tuvi_api") as client, self.assertRaises(psycopg.errors.DivisionByZero):
            for option in ("log_parameter_max_length", "log_parameter_max_length_on_error"):
                self.assertEqual(client.execute(f"SHOW {option}").fetchone(), ("0",))
            client.execute("SELECT %s::text, 1/0", (marker,))
        self.assertNotIn(marker, (Path(self.socket) / "log").read_text())


class RollbackTest(TemporaryPostgres):
    def test_guard(self) -> None:
        with self.connect("tuvi_api") as api:
            key = secrets.token_hex(32)
            ident, _, _ = api.execute(CREATE, (None, key, *DATA)).fetchone() or ()
            with self.assertRaises(subprocess.CalledProcessError):
                self.migrate("downgrade", "0002_public_content")
            self.assertEqual(api.execute(DELETE, (key, ident)).fetchone(), ("deleted",))
            self.migrate("downgrade", "0002_public_content")
            self.migrate("upgrade", "head")


class PreviewHTTPTest(TemporaryPostgres):
    def test_https_to_postgres(self) -> None:
        import json
        import os
        from unittest.mock import patch

        import yaml
        from fastapi.testclient import TestClient
        from jsonschema import Draft202012Validator, FormatChecker

        from apps.api.main import create_app
        from apps.api.preview import PATH
        from tests.unit.test_db_foundation import ROOT

        path = Path(self.socket)
        for name in ("status_admin", "status_viewer", "redis"):
            (path / name).write_text(secrets.token_hex(32))
        env = dict(
            self.env,
            APP_ENV="test",
            SECRETS_DIR=self.socket,
            BUILD_SHA="b" * 40,
            DB_HOST=self.socket,
        )
        spec = yaml.safe_load((ROOT / "contracts/openapi.yaml").read_text())
        examples = ROOT / "contracts/examples"
        headers = {"X-Tuvi-Preview": "1"}
        with (
            patch.dict(os.environ, env, clear=True),
            TestClient(create_app(), base_url="https://testserver", headers=headers) as client,
            self.connect("bootstrap") as admin,
        ):
            ids = []
            key = None
            for calendar in ("solar", "lunar"):
                data = json.loads((examples / f"preview-{calendar}.json").read_text())
                r = client.post(
                    PATH, json={**data, "nickname": "Mẫu thử", "context": {"work": "other"}}
                )
                self.assertEqual(r.status_code, 200)
                schema = spec["paths"][PATH]["post"]["responses"]["200"]["content"][
                    "application/json"
                ]["schema"]
                Draft202012Validator(schema, format_checker=FormatChecker()).validate(r.json())
                ids.append(r.json()["preview_id"])
                if key is None:
                    key = r.cookies["tuvi_guest"]
                self.assertTrue(key == r.cookies["tuvi_guest"])
                row = admin.execute(
                    """SELECT tuvi_crypto.pgp_sym_decrypt(encrypted_input,%s)
                       FROM tuvi.previews WHERE preview_id=%s""",
                    (key, ids[-1]),
                ).fetchone()
                self.assertIsNotNone(row)
                stored = json.loads((row or ("",))[0])
                self.assertEqual(stored["input"], data)
                self.assertEqual(
                    stored["result"],
                    {k: v for k, v in r.json().items() if k not in {"preview_id", "expires_at"}},
                )
            self.assertNotEqual(*ids)
            url = PATH + "/delete"
            self.assertEqual(
                client.post(
                    url,
                    headers={"Cookie": "tuvi_guest=" + secrets.token_hex(32)},
                    json={"preview_id": ids[0]},
                ).status_code,
                404,
            )
            self.assertEqual(client.post(url, json={"preview_id": ids[0]}).status_code, 200)
            self.assertEqual(client.post(url, json={"preview_id": ids[0]}).status_code, 404)
            self.assertEqual(client.post(url, json={"preview_id": ids[1]}).status_code, 200)
            self.assertEqual(admin.execute("SELECT count(*) FROM tuvi.previews").fetchone(), (0,))
