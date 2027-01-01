"""FR-02, FR-77. Isolated PostgreSQL, with no external connections."""

import asyncio
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import psycopg

from apps.api.content import PAGE_SLUGS, Page
from db.pages import pages, publish
from src.adapters.database import Database
from tests.unit import test_db_foundation as foundation

INSERT = """INSERT INTO tuvi.content_versions(slug,version,payload)
            VALUES (%s,%s,'{"title":"Mẫu","body":"Thử"}')"""
REVIEW = """INSERT INTO tuvi.content_reviews(slug,version,decision,reviewer)
            VALUES (%s,%s,%s,%s)"""
READ = "SELECT version FROM tuvi.published_content WHERE slug=%s"


class ContentTest(foundation.TemporaryPostgres):
    def test_publication(self) -> None:
        key = ("rieng-tu",)
        with self.connect("tuvi_migrator") as editor, self.connect("tuvi_api") as reader:
            for version in (1, 2):
                editor.execute(INSERT, (*key, version))
            self.assertEqual(reader.execute(READ, key).fetchall(), [])
            for action, version, expected in [
                ("publish", 1, [(1,)]),
                ("publish", 2, [(2,)]),
                ("publish", 1, [(1,)]),
                ("withdraw", 1, []),
            ]:
                with editor.transaction():
                    previous = reader.execute(READ, key).fetchall()
                    editor.execute(REVIEW, (*key, version, action, "qa"))
                    self.assertEqual(reader.execute(READ, key).fetchall(), previous)
                self.assertEqual(reader.execute(READ, key).fetchall(), expected)

    def test_late_commit_does_not_undo_newer_withdrawal(self) -> None:
        key = ("don-vi",)
        with (
            self.connect("tuvi_migrator") as first,
            self.connect("tuvi_migrator") as second,
            self.connect("tuvi_api") as reader,
        ):
            first.execute(INSERT, (*key, 1))
            with first.transaction():
                first.execute(REVIEW, (*key, 1, "publish", "qa"))
                second.execute(REVIEW, (*key, 1, "withdraw", "qa"))
            self.assertEqual(reader.execute(READ, key).fetchall(), [])

    def test_the_pages_of_the_repository_are_published_once(self) -> None:
        where = {"host": self.socket, "secret": Path(self.socket) / "migrator"}
        with self.connect("tuvi_api") as reader, TemporaryDirectory() as folder:
            for slug, page in pages().items():
                Path(folder, slug + ".md").write_text(f"# {page['title']}\n\n{page['body']}\n")
            first = publish("qa", Path(folder), **where)
            self.assertEqual({line.split()[0] for line in first}, PAGE_SLUGS)
            self.assertEqual(publish("qa", Path(folder), **where), [])
            Path(folder, "don-vi.md").write_text("# Thông tin đơn vị\n\nBản mới\n")
            changed = publish("qa", Path(folder), **where)
            self.assertEqual([line.split()[0] for line in changed], ["don-vi"])
            now = reader.execute("SELECT payload FROM tuvi.published_content WHERE slug='don-vi'")
            self.assertEqual(now.fetchall(), [({"title": "Thông tin đơn vị", "body": "Bản mới"},)])

    def test_adapter_and_backup(self) -> None:
        async def read_page() -> None:
            db = Database(self.socket, (Path(self.socket) / "api").read_text().strip(), 1, 0, 2)
            try:
                self.assertEqual(
                    await db.published("cau-hoi"), (1, {"title": "Mẫu", "body": "Thử"})
                )
                self.assertIsNone(await db.published("missing"))
            finally:
                await db.close()

        with self.connect("tuvi_migrator") as editor:
            editor.execute(INSERT, ("cau-hoi", 1))
            editor.execute(REVIEW, ("cau-hoi", 1, "publish", "qa"))
        with patch.dict(os.environ, self.env, clear=True):
            asyncio.run(read_page())
        bin_dir = Path(subprocess.check_output(["pg_config", "--bindir"], text=True).strip())
        subprocess.run(
            [
                bin_dir / "pg_dump",
                "-h",
                self.socket,
                "-p",
                "5432",
                "-U",
                "tuvi_backup",
                "-d",
                "tuvi",
                "-n",
                "tuvi",
                "--exclude-table=tuvi.account_test_mail",
                "-Fc",
                "-w",
            ],
            env=dict(self.env, PGPASSWORD=(Path(self.socket) / "backup").read_text().strip()),
            stdout=subprocess.DEVNULL,
            check=True,
        )

    def test_constraints(self) -> None:
        with self.connect("tuvi_migrator") as editor:
            for slug, version in [("unknown", 1), ("bang-gia", 0)]:
                with self.assertRaises(psycopg.errors.CheckViolation):
                    editor.execute(INSERT, (slug, version))
            editor.execute(INSERT, ("bang-gia", 1))
            with self.assertRaises(psycopg.errors.UniqueViolation):
                editor.execute(INSERT, ("bang-gia", 1))
            with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                editor.execute(REVIEW, ("bang-gia", 2, "publish", "qa"))
            for action, reviewer in [("none", "qa"), ("publish", "  ")]:
                with self.assertRaises(psycopg.errors.CheckViolation):
                    editor.execute(REVIEW, ("bang-gia", 1, action, reviewer))

    def test_immutable_and_read_only(self) -> None:
        with (
            self.connect("tuvi_migrator") as editor,
            self.connect("tuvi_api") as reader,
            self.connect("tuvi_worker") as worker,
        ):
            for table in ("content_reviews", "content_versions"):
                for client in (reader, worker):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        client.execute(f"SELECT * FROM tuvi.{table}")
                for command in ("DELETE FROM", "TRUNCATE", "UPDATE"):
                    suffix = {"UPDATE": " SET version=1", "TRUNCATE": " CASCADE"}.get(command, "")
                    with self.assertRaises(psycopg.errors.RaiseException):
                        editor.execute(f"{command} tuvi.{table}{suffix}")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                reader.execute(REVIEW, ("rieng-tu", 2, "publish", "qa"))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                worker.execute(READ, ("rieng-tu",))
            self.assertEqual(
                reader.execute(
                    """SELECT has_table_privilege('tuvi.published_content',
                                                   'INSERT,UPDATE,DELETE,TRUNCATE')"""
                ).fetchone(),
                (False,),
            )
            with self.assertRaises(psycopg.errors.ObjectNotInPrerequisiteState):
                reader.execute("DELETE FROM tuvi.published_content")


class DowngradeTest(foundation.TemporaryPostgres):
    def test_refuse_to_drop_content_even_when_unpublished(self) -> None:
        with self.connect("tuvi_migrator") as editor:
            editor.execute(INSERT, ("huong-dan", 1))
            with self.assertRaises(subprocess.CalledProcessError):
                self.migrate("downgrade", "0001_platform_foundation")
            self.assertEqual(
                editor.execute("SELECT version_num FROM tuvi.alembic_version").fetchall(),
                [(foundation.REVISION,)],
            )
            self.assertEqual(
                editor.execute("SELECT slug,version FROM tuvi.content_versions").fetchall(),
                [("huong-dan", 1)],
            )


def test_every_page_is_there_and_fits() -> None:
    found = pages()
    assert found.keys() == PAGE_SLUGS
    for page in found.values():
        Page.model_validate(page)
        # A heading or a list stands alone, as apps/web/lib/content.ts reads it.
        for part in page["body"].split("\n\n"):
            lines = part.split("\n")
            assert len(lines) == 1 or all(line.startswith("- ") for line in lines), part
