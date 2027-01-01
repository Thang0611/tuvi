"""FR-30. Packs, releases, revoked sources and the expert status in PostgreSQL, over the real API."""

import asyncio
import copy
import io
import json
import os
import tomllib
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from httpx2 import Response

from db.knowledge import main
from src.adapters.database import Database
from src.adapters.knowledge import Shelf
from src.domain.knowledge.build import build
from tests.unit.test_admin_db import ADMIN, StaffCase
from tests.unit.test_profiles_db import AUTH

BOOK = Path(__file__).parents[1] / "fixtures" / "knowledge"
KNOWLEDGE = ADMIN + "/knowledge"
TABLES = (
    "kb_sources", "kb_packs", "kb_units", "kb_expert_reviews", "kb_releases", "kb_release_packs",
)  # fmt: skip


def book(ident: str = "sach-gia", **changes: Any) -> dict[str, Any]:
    """The made-up book as a pack. Another ID makes it another source with the same words."""
    profile = tomllib.loads((BOOK / "sach-gia.toml").read_text(encoding="utf-8"))
    profile["source"] |= {"id": ident} | changes
    return build((BOOK / "sach-gia.md").read_text(encoding="utf-8"), profile)


class KnowledgeCase(StaffCase):
    """Commands of the server owner next to requests of the staff."""

    def setUp(self) -> None:
        super().setUp()
        self.admin.execute("""
            UPDATE tuvi.kb_channel SET release_id=NULL;
            TRUNCATE tuvi.kb_sources, tuvi.kb_packs, tuvi.kb_units, tuvi.kb_expert_reviews,
                tuvi.kb_releases, tuvi.kb_release_packs, tuvi.audit_log CASCADE;
            INSERT INTO tuvi.kb_channel DEFAULT VALUES ON CONFLICT DO NOTHING
        """)

    def server(self, *args: str, pack: Any = None) -> str:
        """Runs the command on the server and returns what it prints."""
        text = "" if pack is None else json.dumps(pack, ensure_ascii=False)
        with redirect_stdout(io.StringIO()) as out, patch("sys.stdin", io.StringIO(text)):
            main(args, host=self.socket, secret=Path(self.socket) / "migrator")
        return out.getvalue()

    def refused(self, *args: str, pack: Any = None) -> str:
        with self.assertRaises(SystemExit) as stop:
            self.server(*args, pack=pack)
        self.assertNotIn(stop.exception.code, (0, None))
        return str(stop.exception.code)

    def counts(self) -> dict[str, int]:
        rows = {}
        for table in TABLES:
            row = self.admin.execute(f"SELECT count(*) FROM tuvi.{table}").fetchone()
            assert row
            rows[table] = row[0]
        return rows

    def board(self, person: TestClient) -> Any:
        reply = person.get(KNOWLEDGE)
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def change(self, person: TestClient, path: str, **body: Any) -> Response:
        body = {"revision": self.board(person)["channel"]["revision"], "reason": "Bộ thử"} | body
        method = "PUT" if path.startswith("/sources/") else "POST"
        return person.request(method, KNOWLEDGE + path, headers=AUTH, json=body)

    def publish(self, person: TestClient, version: str, *packs: str) -> Response:
        return self.change(person, "/releases", version=version, packs=list(packs))

    def served(self) -> Any:
        """The library a fresh API process would load."""

        async def load() -> Any:
            password = (Path(self.socket) / "api").read_text().strip()
            db = Database(self.socket, password, 1, 0, 2)
            try:
                async with db.sessions() as session:
                    return await Shelf().serving(session)
            finally:
                await db.close()

        return asyncio.run(load())


class ShelfTest(KnowledgeCase):
    def test_many_first_readers_load_the_library_once(self) -> None:
        loads = []

        async def slow(db: Any, release: Any) -> None:
            loads.append(release)
            await asyncio.sleep(0.1)

        async def read() -> None:
            password = (Path(self.socket) / "api").read_text().strip()
            db, shelf = Database(self.socket, password, 5, 0, 2), Shelf()

            async def one() -> None:
                async with db.sessions() as session:
                    await shelf.serving(session)

            try:
                await asyncio.gather(shelf.warm(db), *(one() for _ in range(4)))
            finally:
                await db.close()

        with patch("src.adapters.knowledge._load", slow):
            asyncio.run(read())
        self.assertEqual(len(loads), 1)


class ImportTest(KnowledgeCase):
    def test_import_twice_and_a_new_edition(self) -> None:
        pack = book()
        self.assertIn(str(len(pack["units"])), self.server("import", pack=pack))
        before = self.counts()
        self.assertEqual((before["kb_sources"], before["kb_packs"]), (1, 1))
        self.assertEqual(before["kb_units"], len(pack["units"]))
        self.assertIn("đã có", self.server("import", pack=pack))
        self.assertEqual(self.counts(), before)
        # Another profile is another pack of the same source. The old one stays as it was.
        self.server("import", pack=book(title="Sách giả, bản sửa"))
        after = self.counts()
        self.assertEqual((after["kb_sources"], after["kb_packs"]), (1, 2))
        trail = self.admin.execute("SELECT actor,action FROM tuvi.audit_log").fetchall()
        self.assertEqual(trail, [(None, "knowledge.import")] * 2)

    def test_a_damaged_pack_is_refused_whole(self) -> None:
        good = book()

        def damaged(change: Any) -> dict[str, Any]:
            pack = copy.deepcopy(good)
            change(pack)
            return pack

        cases = {
            "format": lambda p: p.update(format=2),
            "older reader": lambda p: p.update(checker="2020.1"),
            "lost line": lambda p: p["lines"].pop(40),
            "other words": lambda p: p["units"][3].update(quote="Câu không có trong sách."),
            "wrong page": lambda p: p["units"][3].update(pages=[9, 9]),
            "lost statement": lambda p: p["units"].pop(5),
            "no rights": lambda p: p["source"].update(rights=""),
            "expert claim": lambda p: p["units"][3].update(expert="verified"),
        }
        for name, change in cases.items():
            with self.subTest(name):
                self.assertIn("Từ chối", self.refused("import", pack=damaged(change)))
        with patch("sys.stdin", io.StringIO("{")), self.assertRaises(SystemExit):
            main(["import"], host=self.socket, secret=Path(self.socket) / "migrator")
        self.assertEqual(set(self.counts().values()), {0})

    def test_a_failure_halfway_leaves_nothing(self) -> None:
        pack = book()
        twice = pack | {"units": pack["units"]}
        with patch("src.adapters.knowledge._rows", side_effect=RuntimeError("mất điện")):
            with self.assertRaises(RuntimeError):
                self.server("import", pack=twice)
        self.assertEqual(set(self.counts().values()), {0})

    def test_nobody_edits_a_statement_or_the_expert_status(self) -> None:
        self.server("import", pack=book())
        unit = self.admin.execute("SELECT id FROM tuvi.kb_units LIMIT 1").fetchone()
        assert unit
        review = (
            "INSERT INTO tuvi.kb_expert_reviews(unit_id,verdict,reviewer,reference,reviewed_on) "
            f"VALUES ('{unit[0]}','verified','Một người','Sách nào đó, trang 1','2026-12-31')"
        )
        for role in ("tuvi_api", "tuvi_worker", "tuvi_backup"):
            for statement in (
                "UPDATE tuvi.kb_units SET body='{}'",
                "DELETE FROM tuvi.kb_units",
                "INSERT INTO tuvi.kb_units(pack_id,position,id,body) SELECT pack_id,9999,id,body "
                "FROM tuvi.kb_units",
                "UPDATE tuvi.kb_packs SET profile='{}'",
                "UPDATE tuvi.kb_sources SET title='x'",
                "DELETE FROM tuvi.kb_sources",
                review,
                "UPDATE tuvi.kb_expert_reviews SET verdict='verified'",
                "DELETE FROM tuvi.kb_expert_reviews",
            ):
                with (
                    self.subTest(role=role, statement=statement[:40]),
                    self.connect(role) as db,
                    self.assertRaises(psycopg.errors.InsufficientPrivilege),
                ):
                    db.execute(statement)
        for statement in ("DELETE FROM tuvi.kb_releases", "UPDATE tuvi.kb_releases SET reason=''"):
            with (
                self.connect("tuvi_api") as db,
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
            ):
                db.execute(statement)
        # The owner can add and remove, yet not change a statement in place by accident.
        with (
            self.connect("tuvi_migrator") as db,
            self.assertRaisesRegex(psycopg.errors.RaiseException, "never edited"),
        ):
            db.execute("UPDATE tuvi.kb_units SET body='{}'")

    def test_expert_status_needs_a_person_a_reference_and_a_date(self) -> None:
        pack = book()
        self.server("import", pack=pack)
        unit = next(item["id"] for item in pack["units"] if not item["problems"])
        person = ("--reviewer", "Nguyễn Văn Thử", "--reference", "Sách in, trang 3")
        for bad in (
            (unit, "verified"),
            (unit, "verified", *person[:2]),
            (unit, "verified", *person),
            (unit, "verified", *person, "--on", "2026-13-01"),
            (unit, "verified", *person, "--on", "2999-01-01"),
            (unit, "maybe", *person, "--on", "2026-12-31"),
            ("0" * 20, "verified", *person, "--on", "2026-12-31"),
            (unit, "verified", "--reviewer", "GPT và Claude", *person[2:], "--on", "2026-12-31"),
            (unit, "verified", "--reviewer", " ", *person[2:], "--on", "2026-12-31"),
        ):
            with self.subTest(bad), patch("sys.stderr", io.StringIO()):
                self.refused("review", *bad)
        self.assertEqual(self.counts()["kb_expert_reviews"], 0)
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.admin.execute(
                "INSERT INTO tuvi.kb_expert_reviews(unit_id,verdict,reviewer,reference,reviewed_on)"
                " VALUES (%s,'verified','','','2026-12-31')",
                (unit,),
            )
        self.server("review", unit, "verified", *person, "--on", "2026-12-31")
        self.assertEqual(self.counts()["kb_expert_reviews"], 1)


class ReleaseTest(KnowledgeCase):
    def setUp(self) -> None:
        super().setUp()
        self.first, self.second = book(), book("sach-gia-hai", lineage="nguoi-khac")
        for pack in (self.first, self.second):
            self.server("import", pack=pack)
        self.boss = self.member("admin")
        self.packs = {item["source"]: item["id"] for item in self.board(self.boss)["packs"]}

    def usable(self, pack: dict[str, Any]) -> int:
        return sum(not unit["problems"] for unit in pack["units"])

    def test_publish_roll_back_and_switch_off(self) -> None:
        self.assertIsNone(self.board(self.boss)["channel"]["version"])
        self.assertIsNone(self.served())
        one, two = self.packs["sach-gia"], self.packs["sach-gia-hai"]
        reply = self.publish(self.boss, "tri-thuc-1", one)
        self.assertEqual(reply.status_code, 201, reply.text)
        self.assertEqual(reply.json()["channel"]["version"], "tri-thuc-1")
        self.assertEqual(self.served().version, "tri-thuc-1")
        self.assertEqual(len(self.served().library.units), self.usable(self.first))
        self.assertEqual(
            self.publish(self.boss, "tri-thuc-1", two).json()["code"], "VERSION_EXISTS"
        )
        self.assertEqual(self.publish(self.boss, "tri-thuc-2", one, two).status_code, 201)
        # The same words in two books are two statements, each with its own source.
        both = self.usable(self.first) + self.usable(self.second)
        self.assertEqual(len(self.served().library.units), both)

        back = self.change(self.boss, "/rollback", version="tri-thuc-1").json()
        self.assertEqual(back["channel"]["version"], "tri-thuc-1")
        self.assertEqual([item["serving"] for item in back["releases"]], [False, True])
        self.assertEqual(set(self.served().library.sources), {"sach-gia"})
        again = self.change(self.boss, "/rollback", version="tri-thuc-1")
        self.assertEqual((again.status_code, again.json()["code"]), (409, "ALREADY_STABLE"))
        self.assertEqual(self.change(self.boss, "/rollback", version="khong-co").status_code, 404)
        off = self.change(self.boss, "/rollback", version=None)
        self.assertIsNone(off.json()["channel"]["version"])
        self.assertIsNone(self.served())
        actions = [item["action"] for item in self.boss.get(ADMIN + "/audit").json()["items"]]
        self.assertEqual(actions[:4], ["knowledge.rollback"] * 2 + ["knowledge.publish"] * 2)

    def test_a_revoked_source_is_gone_from_the_next_read(self) -> None:
        one, two = self.packs["sach-gia"], self.packs["sach-gia-hai"]
        self.publish(self.boss, "tri-thuc-1", one, two)
        reply = self.change(self.boss, "/sources/sach-gia", revoked=True)
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(reply.json()["channel"]["version"], "tri-thuc-1")
        self.assertEqual(set(self.served().library.sources), {"sach-gia-hai"})
        self.assertEqual(self.change(self.boss, "/sources/sach-gia", revoked=True).status_code, 409)
        # A withdrawn source cannot come back through a new release either.
        refused = self.publish(self.boss, "tri-thuc-2", one)
        self.assertEqual((refused.status_code, refused.json()["code"]), (409, "PACK_NOT_READY"))
        self.assertEqual(self.change(self.boss, "/sources/khong-co", revoked=True).status_code, 404)
        self.assertEqual(
            self.change(self.boss, "/sources/sach-gia", revoked=False).status_code, 200
        )
        self.assertEqual(set(self.served().library.sources), {"sach-gia", "sach-gia-hai"})

    def test_what_cannot_be_published(self) -> None:
        one = self.packs["sach-gia"]
        self.server("import", pack=book(title="Bản sửa"))
        newer = self.board(self.boss)["packs"][0]["id"]
        for packs, status in (([one, newer], 422), ([], 422), ([one, one], 422), (["x"], 422)):
            with self.subTest(packs):
                self.assertEqual(self.publish(self.boss, "tri-thuc-1", *packs).status_code, status)
        self.assertEqual(self.publish(self.boss, "tri-thuc-1", str(uuid4())).status_code, 404)
        self.assertEqual(self.publish(self.boss, "có dấu", one).status_code, 422)
        with patch("src.adapters.knowledge.CHECKER", "2099.1"):
            self.assertFalse(self.board(self.boss)["packs"][0]["ready"])
            refused = self.publish(self.boss, "tri-thuc-1", one)
            self.assertEqual(refused.json()["code"], "PACK_NOT_READY")
        stale = self.change(
            self.boss, "/releases", version="tri-thuc-1", packs=[one], revision=99999
        )
        self.assertEqual(stale.json()["code"], "CHANNEL_CHANGED")
        self.assertEqual(self.counts()["kb_releases"], 0)
        self.assertIsNone(self.served())

    def test_who_may_do_what(self) -> None:
        editor = self.member("editor")
        ident = self.packs["sach-gia"]
        self.assertEqual(editor.get(f"{KNOWLEDGE}/packs/{ident}").status_code, 200)
        for path, body in (
            ("/releases", {"version": "tri-thuc-1", "packs": [ident]}),
            ("/rollback", {"version": None}),
            ("/sources/sach-gia", {"revoked": True}),
        ):
            with self.subTest(path):
                reply = self.change(editor, path, **body)
                self.assertEqual((reply.status_code, reply.json()["code"]), (403, "FORBIDDEN"))
        for role in ("support", "finance"):
            self.assertEqual(self.member(role).get(KNOWLEDGE).status_code, 403)
        self.assertEqual(self.account().get(KNOWLEDGE).status_code, 403)

    def test_reading_a_pack_page_by_page(self) -> None:
        path = f"{KNOWLEDGE}/packs/{self.packs['sach-gia']}"
        first = self.boss.get(path).json()
        self.assertEqual(first["profile"]["edition"], "go_lai")
        self.assertIn("Hóa Kỵ", first["profile"]["differences"][0])
        seen, after = [], first["next"]
        page = first
        while True:
            seen += [item["id"] for item in page["units"]]
            if (after := page["next"]) is None:
                break
            page = self.boss.get(f"{path}?after={after}").json()
        self.assertEqual(seen, [unit["id"] for unit in self.first["units"]])
        chosen = self.boss.get(f"{path}?scope=quan_loc&kind=luat").json()["units"]
        self.assertTrue(chosen)
        self.assertEqual({item["kind"] for item in chosen}, {"luat"})
        self.assertTrue(all("quan_loc" in item["scope"] for item in chosen))
        held = self.boss.get(f"{path}?kind=cach_ly").json()["units"]
        self.assertEqual(len(held), first["pack"]["quarantined"])
        self.assertTrue(all(item["problems"] for item in held))
        for query in ("?kind=x", "?scope=x", "?after=-1", "?after=1&after=2", "?hours=1"):
            self.assertEqual(self.boss.get(path + query).status_code, 422, query)
        self.assertEqual(self.boss.get(f"{KNOWLEDGE}/packs/{uuid4()}").status_code, 404)

    def test_an_expert_verdict_reaches_readers_and_a_rejection_removes(self) -> None:
        self.publish(self.boss, "tri-thuc-1", self.packs["sach-gia"])
        unit = next(item["id"] for item in self.first["units"] if not item["problems"])
        person = ("--reviewer", "Nguyễn Văn Thử", "--reference", "Sách in, trang 3")
        self.assertEqual(self.served().reviews, {})
        self.server("review", unit, "verified", *person, "--on", "2026-12-31")
        self.assertEqual(self.served().reviews[unit]["reviewer"], "Nguyễn Văn Thử")
        self.assertEqual(self.board(self.boss)["packs"][1]["verified"], 1)
        self.server("review", unit, "rejected", *person, "--on", "2026-12-31")
        self.assertNotIn(unit, self.served().library.units)
        path = f"{KNOWLEDGE}/packs/{self.packs['sach-gia']}"
        shown = next(item for item in self.boss.get(path).json()["units"] if item["id"] == unit)
        self.assertEqual(shown["expert"]["verdict"], "rejected")
        # The same statement of a later import keeps its verdict: the ID is its content.
        self.server("import", pack=book(title="Bản sửa"))
        self.assertEqual(self.board(self.boss)["packs"][0]["rejected"], 1)

    def test_the_library_is_read_once_per_change(self) -> None:
        self.publish(self.boss, "tri-thuc-1", self.packs["sach-gia"])

        async def reads() -> list[Any]:
            password = (Path(self.socket) / "api").read_text().strip()
            db, shelf = Database(self.socket, password, 1, 0, 2), Shelf()
            try:
                async with db.sessions() as session:
                    first = await shelf.serving(session)
                    second = await shelf.serving(session)
                    self.change(self.boss, "/sources/sach-gia", revoked=True)
                    await session.rollback()
                    return [first, second, await shelf.serving(session)]
            finally:
                await db.close()

        first, second, third = asyncio.run(reads())
        self.assertIs(first, second)
        self.assertGreater(len(first.library.units), 0)
        # A release with no book left in it is no knowledge, not an empty one.
        self.assertIsNone(third)

    def test_publish_from_the_server_for_a_site_without_a_staff_area(self) -> None:
        self.server("publish", "tri-thuc-1", self.packs["sach-gia"])
        board = self.board(self.boss)
        self.assertEqual(board["channel"]["version"], "tri-thuc-1")
        self.assertIsNone(board["releases"][0]["author"])
        self.refused("publish", "tri-thuc-1", self.packs["sach-gia"])
        self.server("off")
        self.assertIsNone(self.board(self.boss)["channel"]["version"])

    def test_two_people_publish_at_once(self) -> None:
        other = self.member("admin")
        revision = self.board(self.boss)["channel"]["revision"]
        body = {"revision": revision, "packs": [self.packs["sach-gia"]]}
        won = self.change(self.boss, "/releases", version="tri-thuc-1", **body)
        lost = self.change(other, "/releases", version="tri-thuc-2", **body)
        self.assertEqual((won.status_code, lost.status_code), (201, 409))
        self.assertEqual(lost.json()["code"], "CHANNEL_CHANGED")
        self.assertEqual(self.counts()["kb_releases"], 1)

    def test_a_lost_database_is_reported_and_recovers(self) -> None:
        with patch.dict(os.environ, {"DB_HOST": self.socket + "/missing"}):
            from apps.api.main import create_app

            with TestClient(create_app(), base_url="https://testserver") as client:
                client.cookies = self.boss.cookies
                self.assertEqual(client.get(KNOWLEDGE).status_code, 503)
        self.assertEqual(self.boss.get(KNOWLEDGE).status_code, 200)
