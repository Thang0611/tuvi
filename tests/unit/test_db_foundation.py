"""Run against a private, disposable PostgreSQL cluster only."""

import os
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
REVISION = "0001_platform_foundation"


class FoundationTest(unittest.TestCase):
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
        cls.env = dict(
            env,
            MIGRATION_DATABASE_URL=(
                f"postgresql+psycopg://tuvi_migrator@/tuvi?host={temp.name}&port=5432"
            ),
        )
        with cls.connect("bootstrap", "postgres") as conn:
            conn.execute("CREATE DATABASE tuvi")
        with cls.connect("bootstrap") as conn:
            conn.execute((ROOT / "db/bootstrap.sql").read_text())
        cls.migrate("upgrade", "head")

    @classmethod
    def connect(cls, user: str, db: str = "tuvi") -> psycopg.Connection[tuple[Any, ...]]:
        with patch.dict(os.environ, cls.env, clear=True):
            return psycopg.connect(
                host=cls.socket, hostaddr="", port=5432, user=user, dbname=db, autocommit=True
            )

    @classmethod
    def migrate(cls, *args: str) -> None:
        subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "db/alembic.ini", *args],
            env=cls.env,
            check=True,
            cwd=ROOT,
        )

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
            self.assertEqual(
                conn.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema='tuvi'"
                ).fetchall(),
                [("alembic_version",)],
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
