"""FR-80. The real backup script against a private cluster: encryption, deletions, rehearsal."""

import os
import secrets
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest

from tests.unit.test_db_foundation import ROOT, TemporaryPostgres

SCRIPT = ROOT / "ops/backup/backup.sh"


@pytest.mark.skipif(not shutil.which("gpg"), reason="gpg is not installed")
class BackupTest(TemporaryPostgres):
    def setUp(self) -> None:
        self.dir = Path(self.socket)
        self.store, self.work = self.dir / uuid4().hex, self.dir / uuid4().hex[:6]
        self.store.mkdir()
        self.work.mkdir()
        (self.dir / "backup_key").write_text(secrets.token_hex(32) + "\n")
        bin_dir = subprocess.check_output(["pg_config", "--bindir"], text=True).strip()
        self.run_env = {
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "DB_HOST": self.socket,
            "SECRETS_DIR": self.socket,
            "BACKUP_DIR": str(self.store),
            "BACKUP_WORK_DIR": str(self.work),
            "TUVI_SQL_DIR": str(ROOT / "db"),
        }
        self.db = self.enterContext(self.connect("bootstrap"))
        self.db.execute("TRUNCATE tuvi.accounts, tuvi.backup_runs CASCADE")
        # The cascade also empties the single channel row, which nothing else can remove.
        self.db.execute("INSERT INTO tuvi.rule_channel DEFAULT VALUES")

    def script(self, *args: str, ok: bool = True) -> str:
        done = subprocess.run(
            ["bash", str(SCRIPT), *args], env=self.run_env, text=True, capture_output=True,
            timeout=60,
        )  # fmt: skip
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def profile(self) -> tuple[str, str]:
        owner = self.db.execute(
            "INSERT INTO tuvi.accounts(email,password_salt,password_digest,verified_at) "
            "VALUES (%s,%s,%s,now()) RETURNING id",
            (f"{uuid4().hex}@example.test", b"s" * 16, b"d" * 32),
        ).fetchone()
        assert owner is not None
        ident = self.db.execute(
            "INSERT INTO tuvi.profiles(owner_id,encrypted_data) VALUES (%s,'x') RETURNING id", owner
        ).fetchone()
        assert ident is not None
        return str(owner[0]), str(ident[0])

    def delete(self, owner: str, ident: str) -> None:
        self.db.execute(
            "INSERT INTO tuvi.profile_deletions(id,owner_id,completed_at) VALUES (%s,%s,now())",
            (ident, owner),
        )
        self.db.execute("DELETE FROM tuvi.profiles WHERE id=%s", (ident,))

    def last(self, kind: str) -> tuple[bool, str]:
        row = self.db.execute(
            "SELECT ok, detail FROM tuvi.backup_runs WHERE kind=%s ORDER BY id DESC LIMIT 1",
            (kind,),
        ).fetchone()
        assert row is not None
        return row[0], row[1]

    def test_backup_is_encrypted_and_rehearsal_reapplies_later_deletions(self) -> None:
        owner, removed = self.profile()
        _, kept = self.profile()
        self.db.execute(
            "INSERT INTO tuvi.account_sessions VALUES (%s,%s,now()+interval '1 hour')",
            (b"t" * 32, owner),
        )
        self.db.execute(
            "INSERT INTO tuvi.staff_roles(account_id,role) VALUES (%s,'admin')", (owner,)
        )
        self.script("backup")
        (archive,) = self.store.glob("tuvi-*.dump.gpg")
        content = archive.read_bytes()
        self.assertNotIn(b"PGDMP", content)
        self.assertNotIn(b"example.test", content)
        self.assertEqual(archive.stat().st_mode & 0o077, 0)
        self.assertTrue(self.last("backup")[0])

        # The archive still holds this profile. Only the list next to it knows better.
        self.delete(owner, removed)
        self.journal()
        self.assertIn(removed, (self.store / "deletions.csv").read_text())
        self.assertNotIn(kept, (self.store / "deletions.csv").read_text())
        self.script("drill")
        ok, detail = self.last("drill")
        self.assertTrue(ok)
        self.assertEqual(
            detail,
            "reapplied=1 staff_revoked=1 accounts=2 profiles=1 revision=0008_admin",
        )
        self.assertEqual(list(self.work.glob("drill*")), [])
        # The live database was only read.
        self.assertEqual(self.db.execute("SELECT count(*) FROM tuvi.staff_roles").fetchone(), (1,))

    def journal(self) -> None:
        # One pass of the schedule between two backups.
        subprocess.run(
            ["bash", "-c", f'source <(sed "/^case/,\\$d" "{SCRIPT}"); journal'],
            env=self.run_env, check=True, timeout=30,
        )  # fmt: skip

    def test_list_is_merged_and_never_shortened(self) -> None:
        owner, ident = self.profile()
        self.delete(owner, ident)
        self.journal()
        self.db.execute("DELETE FROM tuvi.profile_deletions")
        self.journal()
        self.assertEqual((self.store / "deletions.csv").read_text().count(ident), 1)

    def test_damaged_or_foreign_archive_fails_the_rehearsal(self) -> None:
        self.profile()
        self.script("backup")
        (archive,) = self.store.glob("tuvi-*.dump.gpg")
        self.script("drill")
        content = bytearray(archive.read_bytes())
        content[len(content) // 2] ^= 1
        archive.write_bytes(content)
        self.script("drill", ok=False)
        self.assertEqual(list(self.work.glob("drill*")), [])
        (self.dir / "backup_key").write_text(secrets.token_hex(32) + "\n")
        self.script("drill", ok=False)

    def test_archive_larger_than_a_pipe_is_read_to_its_end(self) -> None:
        # A check that stops after the table of contents breaks the decrypting side.
        self.addCleanup(self.db.execute, "TRUNCATE tuvi.audit_log")
        self.db.execute(
            "INSERT INTO tuvi.audit_log(action,object,reason) SELECT 'qa.fill','x',"
            "(SELECT string_agg(md5(random()::text||i||j),'') FROM generate_series(1,15) j) "
            "FROM generate_series(1,5000) i"
        )
        self.script("backup")
        (archive,) = self.store.glob("tuvi-*.dump.gpg")
        self.assertGreater(archive.stat().st_size, 1_000_000)
        self.script("drill")
        self.assertTrue(self.last("drill")[0])

    def test_restore_refuses_a_database_with_data(self) -> None:
        self.profile()
        self.script("backup")
        (self.dir / "postgres").write_text("unused")
        self.db.execute("CREATE ROLE postgres LOGIN SUPERUSER PASSWORD 'unused'")
        self.addCleanup(self.db.execute, "DROP ROLE postgres")
        self.assertIn("Refusing", self.script("restore", ok=False))
        self.assertEqual(self.db.execute("SELECT count(*) FROM tuvi.accounts").fetchone(), (1,))
        self.assertIn("not found", self.script("restore", "../x", ok=False))

    def test_backup_role_can_report_but_not_write(self) -> None:
        with self.connect("tuvi_backup") as db:
            for statement in (
                "DELETE FROM tuvi.backup_runs",
                "INSERT INTO tuvi.audit_log(action,object) VALUES ('x.y.z','x')",
                "SELECT * FROM tuvi.close_restore()",
                "SELECT * FROM tuvi.account_test_mail",
            ):
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    db.execute(statement)
