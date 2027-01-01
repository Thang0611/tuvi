"""Run against a private, disposable PostgreSQL cluster only."""

import os
import secrets
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, ClassVar
from unittest.mock import patch

import psycopg

ROOT = Path(__file__).resolve().parents[2]
REVISION = "0021_real_addresses"


class TemporaryPostgres(unittest.TestCase):
    ctl: ClassVar[list[str | Path]]
    socket: ClassVar[str]
    env: ClassVar[dict[str, str]]

    @classmethod
    def setUpClass(cls) -> None:
        temp = tempfile.TemporaryDirectory(dir="/tmp")
        cls.addClassCleanup(temp.cleanup)
        cls.socket = temp.name
        env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
        bin_dir = Path(subprocess.check_output(["pg_config", "--bindir"], text=True).strip())
        data = Path(temp.name) / "data"
        subprocess.run(
            [
                bin_dir / "initdb",
                "-D",
                data,
                "-U",
                "bootstrap",
                "--auth-local=trust",
                "--auth-host=reject",
                "--no-locale",
                "-E",
                "UTF8",
            ],
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        ctl: list[str | Path] = [bin_dir / "pg_ctl", "-D", data, "-w", "-s"]
        subprocess.run(
            [
                *ctl,
                "-l",
                Path(temp.name) / "log",
                "-o",
                f"-k {temp.name} -c listen_addresses='' -p 5432",
                "start",
            ],
            check=True,
            env=env,
        )
        cls.addClassCleanup(subprocess.run, [*ctl, "stop", "-m", "fast"], check=True, env=env)
        cls.ctl = ctl
        directory = Path(temp.name)
        for role in ("migrator", "api", "worker", "backup"):
            (directory / role).write_text(secrets.token_hex(32) + "\n")
        (data / "pg_hba.conf").write_text(
            "local all bootstrap trust\nlocal all all scram-sha-256\n"
        )
        subprocess.run([*ctl, "reload"], check=True, env=env)
        password = (directory / "migrator").read_text().strip()
        cls.env = dict(
            env,
            MIGRATION_DATABASE_URL=(
                f"postgresql+psycopg://tuvi_migrator:{password}@/tuvi?host={temp.name}&port=5432"
            ),
        )
        with cls.connect("bootstrap", "postgres") as conn:
            conn.execute("CREATE DATABASE tuvi")
        subprocess.run(
            ["bash", ROOT / "db/init.sh"],
            env=dict(
                env,
                PGHOST=temp.name,
                PGPORT="5432",
                POSTGRES_USER="bootstrap",
                POSTGRES_DB="tuvi",
                TUVI_SECRETS_DIR=temp.name,
                TUVI_BOOTSTRAP_SQL=str(ROOT / "db/bootstrap.sql"),
            ),
            check=True,
        )
        from db.migrate import upgrade

        upgrade(directory / "migrator", socket=cls.socket)

    @classmethod
    def connect(cls, user: str, db: str = "tuvi") -> psycopg.Connection[tuple[Any, ...]]:
        with patch.dict(os.environ, cls.env, clear=True):
            return psycopg.connect(
                password=None
                if user == "bootstrap"
                else (Path(cls.socket) / user.removeprefix("tuvi_")).read_text().strip(),
                host=cls.socket,
                hostaddr="",
                port=5432,
                user=user,
                dbname=db,
                autocommit=True,
            )

    @classmethod
    def migrate(cls, *args: str) -> None:
        subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "db/alembic.ini", *args],
            env=cls.env,
            check=True,
            cwd=ROOT,
        )


class FoundationTest(TemporaryPostgres):
    def test_service_permissions(self) -> None:
        for role in ("tuvi_api", "tuvi_worker", "tuvi_backup"):
            with self.subTest(role=role), self.connect(role) as conn:
                self.assertEqual(
                    conn.execute("SELECT version_num FROM tuvi.alembic_version").fetchall(),
                    [(REVISION,)],
                )
                for sql in (
                    "DELETE FROM tuvi.alembic_version WHERE false",
                    "CREATE TABLE tuvi.forbidden(i int)",
                    "CREATE TABLE public.forbidden(i int)",
                    "SET ROLE tuvi_migrator",
                ):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        conn.execute(sql)

    def test_rollback_and_reapply(self) -> None:
        with self.connect("tuvi_migrator") as conn:
            self.migrate("downgrade", "base")
            self.assertEqual(conn.execute("SELECT * FROM tuvi.alembic_version").fetchall(), [])
            with (
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
                self.connect("tuvi_api") as api,
            ):
                api.execute("SELECT * FROM tuvi.alembic_version")
            self.migrate("upgrade", "head")
        with self.connect("tuvi_api") as api:
            self.assertCountEqual(
                api.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema='tuvi'"
                ).fetchall(),
                [
                    ("alembic_version",),
                    ("published_content",),
                    # S05 queries its tables directly. Drafts and charts stay behind functions.
                    ("accounts",),
                    ("account_sessions",),
                    ("account_challenges",),
                    ("account_test_mail",),
                    ("account_attempts",),
                    ("profiles",),
                    ("profile_claims",),
                    ("profile_consents",),
                    ("profile_deletions",),
                    # S06 staff area. Only backup_runs is read-only for the API.
                    ("staff_roles",),
                    ("staff_totp",),
                    ("staff_mfa",),
                    ("audit_log",),
                    ("rule_releases",),
                    ("rule_checks",),
                    ("rule_channel",),
                    ("usage_counters",),
                    ("backup_runs",),
                    # S07 knowledge library. The API adds releases and moves the pointer only.
                    ("kb_sources",),
                    ("kb_packs",),
                    ("kb_units",),
                    ("kb_expert_reviews",),
                    ("kb_releases",),
                    ("kb_release_packs",),
                    ("kb_channel",),
                    # S07 readings. The API queues them, only the worker writes an article.
                    ("ai_settings",),
                    ("readings",),
                    ("llm_calls",),
                    # S08 tickets. The API takes them in and answers them. It cannot delete one.
                    ("tickets",),
                    ("threads",),
                    ("turns",),
                    ("ticket_shares",),
                    # S09 shop. The API adds quotes and prices, and money moves in functions only.
                    ("shop_settings",),
                    ("prices",),
                    ("orders",),
                    ("grants",),
                    ("transfers",),
                    ("refunds",),
                    ("xu_entries",),
                    # S10 reports. The API asks for one, a worker makes the file and sends the mail.
                    ("reports",),
                    ("report_parts",),
                    ("report_files",),
                    ("mails",),
                    # S11 links to a cut-down chart. The API makes them and takes them back.
                    ("shares",),
                    # S15 and S17 comparisons that every seat agreed to.
                    ("circles",),
                    ("circle_members",),
                    # S13 codes that give xu. Only a function may write who used one.
                    ("vouchers",),
                    ("voucher_uses",),
                    # S11 who a Google account is here.
                    ("google_identities",),
                ],
            )

    def test_concurrent_upgrade(self) -> None:
        self.migrate("downgrade", "base")
        with ThreadPoolExecutor(max_workers=2) as executor:
            jobs = [executor.submit(self.migrate, "upgrade", "head") for _ in range(2)]
            for job in jobs:
                job.result()
        with self.connect("tuvi_api") as conn:
            self.assertEqual(
                conn.execute("SELECT version_num FROM tuvi.alembic_version").fetchall(),
                [(REVISION,)],
            )

    def test_restart_and_passwords(self) -> None:
        with self.connect("bootstrap") as conn:
            conn.execute("CREATE TABLE public.restart_probe AS SELECT 42 AS marker")
        subprocess.run(
            [*self.ctl, "restart", "-m", "fast", "-l", Path(self.socket) / "log"],
            env={k: v for k, v in self.env.items() if k != "MIGRATION_DATABASE_URL"},
            check=True,
        )
        with self.connect("bootstrap") as conn:
            self.assertEqual(
                conn.execute("SELECT marker FROM public.restart_probe").fetchone(), (42,)
            )
            conn.execute("DROP TABLE public.restart_probe")
        for role in ("tuvi_migrator", "tuvi_api", "tuvi_worker", "tuvi_backup"):
            with self.subTest(role=role), self.connect(role) as conn:
                self.assertEqual(
                    conn.execute("SELECT * FROM tuvi.alembic_version").fetchone(), (REVISION,)
                )
                with (
                    patch.dict(os.environ, {}, clear=True),
                    self.assertRaisesRegex(
                        psycopg.OperationalError, "password authentication failed"
                    ),
                ):
                    psycopg.connect(
                        host=self.socket, port=5432, dbname="tuvi", user=role, password="wrong"
                    )


class MigrationTest(unittest.TestCase):
    def test_secret_scope_and_target(self) -> None:
        from sqlalchemy.engine import make_url

        from db.migrate import upgrade

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {}, clear=True),
            patch("db.migrate.subprocess.run") as run,
        ):
            secret = Path(tmp) / "migrator"
            secret.write_bytes(b"a" * 64 + b"\n\n")
            with self.assertRaises(ValueError):
                upgrade(secret)
            run.assert_not_called()
            password = secrets.token_hex(32)
            secret.write_text(password)
            upgrade(secret)
            self.assertNotIn("MIGRATION_DATABASE_URL", os.environ)
            self.assertNotIn(password, str(run.call_args.args))
            url = make_url(run.call_args.kwargs["env"]["MIGRATION_DATABASE_URL"])
            self.assertTrue(url.password == password)
            self.assertEqual(
                (url.drivername, url.host, url.database, url.username),
                ("postgresql+psycopg", "postgres", "tuvi", "tuvi_migrator"),
            )
