"""FR-80. The real backup script against a private cluster: encryption, deletions, rehearsal."""

import os
import secrets
import shutil
import subprocess
import time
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
        self.db.execute("TRUNCATE tuvi.accounts, tuvi.backup_runs, tuvi.tickets CASCADE")
        # The cascade also empties the single channel row, which nothing else can remove.
        self.db.execute("INSERT INTO tuvi.rule_channel DEFAULT VALUES")

    def script(self, *args: str, ok: bool = True) -> str:
        done = subprocess.run(
            ["bash", str(SCRIPT), *args], env=self.run_env, text=True, errors="replace", capture_output=True,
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
        # A ticket with birth data of the profile that goes. Were it in the way, neither the backup
        # role nor the list of deletions could do its work below.
        self.db.execute(
            """
            WITH ticket AS (INSERT INTO tuvi.tickets(request_hash,report_mark,code_hash,code_start,
                kind,state) VALUES (%(mark)s,%(mark)s,%(mark)s,'ABCD','chart_wrong','open')
                RETURNING id)
            INSERT INTO tuvi.ticket_shares(ticket_id,kind,profile_id,encrypted_data)
            SELECT id,'birth',%(profile)s,'x' FROM ticket
            """,
            {"mark": secrets.token_bytes(32), "profile": removed},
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
            "reapplied=1 staff_revoked=1 accounts=2 profiles=1 revision=0021_real_addresses",
        )
        self.assertEqual(list(self.work.glob("drill*")), [])
        # The live database was only read.
        self.assertEqual(self.db.execute("SELECT count(*) FROM tuvi.staff_roles").fetchone(), (1,))

    def test_a_backup_older_than_the_newest_tables_can_still_be_rehearsed(self) -> None:
        self.profile()
        self.addCleanup(self.migrate, "upgrade", "head")
        self.migrate("downgrade", "0017_library")
        self.script("backup")
        self.script("drill")
        ok, detail = self.last("drill")
        self.assertTrue(ok, detail)
        self.assertIn("revision=0017_library", detail)

    def journal(self) -> None:
        # One pass of the schedule between two backups.
        self.script("journal")

    def test_interrupted_list_update_keeps_the_previous_list(self) -> None:
        for _ in range(3):
            self.delete(*self.profile())
        self.journal()
        path = self.store / "deletions.csv"
        before = path.read_text()
        self.assertEqual(before.count("\n"), 3)
        # A full disk: the merge cannot be written completely.
        self.delete(*self.profile())
        tools = self.work / "bin"
        tools.mkdir()
        (tools / "sort").write_text('#!/bin/sh\n/usr/bin/sort "$@" | head -c 100\nexit 1\n')
        (tools / "sort").chmod(0o755)
        self.run_env["PATH"] = f"{tools}:{self.run_env['PATH']}"
        self.script("journal", ok=False)
        self.assertEqual(path.read_text(), before)
        # The same with a tool that hides the failure, and with a connection cut inside a row.
        (tools / "sort").write_text('#!/bin/sh\n/usr/bin/sort "$@" | head -c 100\n')
        self.script("journal", ok=False)
        self.assertEqual(path.read_text(), before)
        (tools / "sort").unlink()
        real = shutil.which("psql")
        (tools / "psql").write_text(f'#!/bin/sh\n{real} "$@" | head -c 20\n')
        (tools / "psql").chmod(0o755)
        self.script("journal", ok=False)
        self.assertEqual(path.read_text(), before)
        (tools / "psql").unlink()
        self.journal()
        self.assertEqual(path.read_text().count("\n"), 4)

    def test_schedule_reports_a_failed_list_update(self) -> None:
        loop = SCRIPT.read_text().split("\nloop() {")[1].split("\n}")[0]
        # Called in a condition, a shell function ignores its own failed steps.
        self.assertIn('"$BASH" "$0" journal', loop)

    def test_overlapping_backups_wait_for_each_other(self) -> None:
        self.profile()
        running = [
            subprocess.Popen(["bash", str(SCRIPT), command], env=self.run_env)
            for command in ("backup", "backup", "journal")
        ]
        self.assertEqual([item.wait(timeout=60) for item in running], [0, 0, 0])
        runs = self.db.execute("SELECT ok FROM tuvi.backup_runs").fetchall()
        self.assertEqual(runs, [(True,), (True,)])
        self.script("drill")

    def test_old_archives_leave_after_exactly_the_kept_days(self) -> None:
        old, recent = (self.store / f"tuvi-2026010{n}T000000Z.dump.gpg" for n in (1, 2))
        for path, hours in ((old, 7 * 24 + 1), (recent, 7 * 24 - 1)):
            path.write_text("x")
            stamp = time.time() - hours * 3600
            os.utime(path, (stamp, stamp))
        self.script("backup")
        self.assertEqual((old.exists(), recent.exists()), (False, True))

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

    def test_a_copy_away_from_the_server_is_noted_once(self) -> None:
        state = self.dir / uuid4().hex
        state.mkdir()
        self.run_env["OFFSITE_STATE_DIR"] = str(state)
        self.script("offsite")
        (state / "last-ok").write_text("2026-12-31T00:00:00Z tuvi-20261231T000000Z.dump.gpg 4096\n")
        for _ in range(2):
            self.script("offsite")
        rows = self.db.execute("SELECT kind,ok,bytes,detail FROM tuvi.backup_runs").fetchall()
        self.assertEqual(rows, [("offsite", True, 4096, "tuvi-20261231T000000Z.dump.gpg")])
        (state / "last-ok").write_text("2026-12-31T00:00:00Z ';DROP 1\n")
        self.script("offsite", ok=False)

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
