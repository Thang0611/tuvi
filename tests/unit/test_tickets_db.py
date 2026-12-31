"""FR-32/72. Tickets through the real API and PostgreSQL, with everything else off and with it on."""

import hashlib
import io
import os
import re
import secrets
import subprocess
import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from httpx2 import Response

from apps.api.main import create_app
from db.tickets import main as command
from src.adapters import tickets as store
from src.adapters.tickets import MADE_WITH
from src.application.tickets import TICKETS_PER_HOUR
from src.domain.chart import RULES_VERSION
from tests.unit.test_admin_db import ADMIN
from tests.unit.test_db_foundation import TemporaryPostgres
from tests.unit.test_profiles_db import AUTH, GUEST, PASSWORD, PROFILES, SOLAR, AccountCase
from tests.unit.test_readings_db import BIRTH, PALACE, ReadingCase, checked

TICKETS = "/v1/tickets"
LOOKUP = TICKETS + "/lookup"
DESK = ADMIN + "/tickets"
CODE = r"(?:[2-9A-HJ-NP-Z]{4}-){3}[2-9A-HJ-NP-Z]{4}"
WORDS = "QA_PRIVATE_WORDS sao Thiên Mã nằm sai cung.\nTôi đối chiếu lá số giấy."
SITE = {
    "kind": "site",
    "message": WORDS,
    "about": None,
    "share_excerpt": False,
    "share_birth": False,
}


def on_chart(chart: str, **changes: Any) -> dict[str, Any]:
    return SITE | {"kind": "chart_wrong", "about": {"chart_version_id": chart}} | changes


def on_reading(reading: str, **changes: Any) -> dict[str, Any]:
    return SITE | {"kind": "wrong_fact", "about": {"reading_id": reading}} | changes


class Desk(TemporaryPostgres):
    """What every suite here needs: sending, looking up, and seeing what is stored."""

    admin: psycopg.Connection[tuple[Any, ...]]

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        (Path(cls.socket) / "ticket_key").write_text(secrets.token_hex(32) + "\n")

    def send(
        self,
        client: TestClient,
        body: dict[str, Any],
        status: int = 201,
        key: str | None = None,
    ) -> Any:
        reply = client.post(
            TICKETS, headers={**GUEST, "Idempotency-Key": key or str(uuid4())}, json=body
        )
        self.assertEqual(reply.status_code, status, reply.text)
        answer = checked(reply, TICKETS, "post")
        return answer["code"]

    def look(self, client: TestClient, code: object, status: int = 200) -> Any:
        reply = client.post(LOOKUP, headers=GUEST, json={"code": code})
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, LOOKUP, "post")

    def chart(self, client: TestClient, **birth: Any) -> str:
        draft = client.post("/v1/charts/preview", headers=GUEST, json={**SOLAR, **birth})
        self.assertEqual(draft.status_code, 200, draft.text)
        reply = client.post(
            "/v1/charts",
            headers={**GUEST, "Idempotency-Key": str(uuid4())},
            json={
                "preview_id": draft.json()["preview_id"],
                "expected_rules_version": RULES_VERSION,
                "confirmed": True,
            },
        )
        self.assertEqual(reply.status_code, 201, reply.text)
        return str(reply.json()["chart_version_id"])

    def rows(self) -> list[dict[str, Any]]:
        with self.admin.cursor(row_factory=psycopg.rows.dict_row) as cursor:
            return cursor.execute("""
                SELECT t.*, s.kind AS shared, s.reading_id, s.profile_id
                FROM tuvi.tickets t LEFT JOIN tuvi.ticket_shares s ON s.ticket_id=t.id
                ORDER BY t.created_at
            """).fetchall()

    def dump(self) -> str:
        return "\n".join(
            str(row)
            for table in ("tickets", "ticket_shares", "audit_log", "account_attempts")
            for row in self.admin.execute(f"SELECT t::text FROM tuvi.{table} t").fetchall()
        )

    def purge(self) -> None:
        with self.connect("tuvi_api") as db:
            db.execute("SELECT tuvi.purge_tickets()")

    def make_older(self, period: str) -> None:
        self.admin.execute(
            f"UPDATE tuvi.tickets SET created_at=created_at-interval '{period}',"
            f" updated_at=updated_at-interval '{period}'"
        )

    def run_command(self, *args: str, typed: str = "") -> str:
        """Runs the command on the server and returns what it prints. typed: standard input."""
        given = io.TextIOWrapper(io.BytesIO(typed.encode()), encoding="utf-8")
        with patch("sys.stdin", given), redirect_stdout(io.StringIO()) as out:
            command(args, host=self.socket, secrets=Path(self.socket))
        return out.getvalue()


class GuestTest(Desk):
    """The way production runs: no accounts, no staff area, no AI."""

    def setUp(self) -> None:
        for name in ("status_admin", "status_viewer", "redis"):
            (Path(self.socket) / name).write_text(secrets.token_hex(32))
        self.enterContext(
            patch.dict(
                os.environ,
                dict(
                    self.env,
                    APP_ENV="production",
                    SECRETS_DIR=self.socket,
                    BUILD_SHA="b" * 40,
                    DB_HOST=self.socket,
                    TICKETS_ENABLED="1",
                ),
                clear=True,
            )
        )
        self.admin = self.enterContext(self.connect("bootstrap"))
        self.admin.execute(
            "TRUNCATE tuvi.tickets, tuvi.account_attempts, tuvi.previews, tuvi.audit_log CASCADE"
        )

    def guest(self) -> TestClient:
        return self.enterContext(TestClient(create_app(), base_url="https://testserver"))

    def test_a_guest_reports_a_wrong_chart(self) -> None:
        client = self.guest()
        chart = self.chart(client)
        with self.assertLogs("tuvi.request", "INFO") as log:
            code = self.send(client, on_chart(chart, share_birth=True))
            seen = self.look(client, code)
        self.assertRegex(code, f"^{CODE}$")
        self.assertEqual(
            (seen["kind"], seen["state"], seen["answer"]), ("chart_wrong", "open", None)
        )
        self.assertEqual({*seen}, {"kind", "state", "created_at", "updated_at", "answer"})
        (row,) = self.rows()
        self.assertEqual((row["rules_version"], row["shared"]), (RULES_VERSION, "birth"))
        self.assertEqual([row[name] for name in MADE_WITH[1:]], [None] * 5)
        # Neither the words, nor the birth, nor the code are there to be read.
        kept = code.replace("-", "")
        dump = self.dump()
        for private in ("QA_PRIVATE", SOLAR["date"], code, kept, kept[4:], chart):
            self.assertNotIn(private, dump + "\n".join(log.output))
            self.assertNotIn(private.encode().hex(), dump)
        self.assertEqual(row["code_start"], code[:4])

    def test_birth_is_stored_only_when_it_is_ticked(self) -> None:
        client = self.guest()
        self.send(client, on_chart(self.chart(client)))
        self.assertEqual([row["shared"] for row in self.rows()], [None])

    def test_the_same_request_makes_one_ticket(self) -> None:
        client = self.guest()
        chart, key = self.chart(client), str(uuid4())
        code = self.send(client, on_chart(chart), key=key)
        self.assertEqual(self.send(client, on_chart(chart), key=key), code)
        # An edited message is not swallowed: the page has to ask again under a new key.
        self.assertEqual(
            self.send(client, on_chart(chart, message="Khác"), 409, key), "IDEMPOTENCY_CONFLICT"
        )
        # The answer that got lost may be asked for after the chart has gone.
        self.admin.execute("DELETE FROM tuvi.previews")
        self.assertEqual(self.send(client, on_chart(chart), key=key), code)
        self.assertEqual(len(self.rows()), 1)

    def test_two_clicks_at_once_make_one_ticket(self) -> None:
        client, key = self.guest(), str(uuid4())
        self.look(client, "ABCD", 404)
        with ThreadPoolExecutor(max_workers=6) as pool:
            codes = [*pool.map(lambda _: self.send(client, SITE, key=key), range(6))]
        self.assertEqual((len({*codes}), len(self.rows())), (1, 1))

    def test_only_a_chart_of_the_sender(self) -> None:
        client, other = self.guest(), self.guest()
        chart = self.chart(client)
        for person in (other, self.guest()):
            self.assertEqual(self.send(person, on_chart(chart), 404), "ABOUT_NOT_FOUND")
        self.assertEqual(self.send(client, on_chart(str(uuid4())), 404), "ABOUT_NOT_FOUND")
        # There are no articles without accounts.
        self.assertEqual(self.send(client, on_reading(str(uuid4())), 404), "ABOUT_NOT_FOUND")
        self.admin.execute("UPDATE tuvi.previews SET expires_at=clock_timestamp()")
        self.assertEqual(self.send(client, on_chart(chart), 404), "ABOUT_NOT_FOUND")
        self.assertEqual(self.rows(), [])

    def test_five_an_hour_from_one_guest(self) -> None:
        client, key = self.guest(), str(uuid4())
        first = self.send(client, SITE, key=key)
        for _ in range(TICKETS_PER_HOUR - 1):
            self.send(client, SITE)
        reply = client.post(TICKETS, headers={**GUEST, "Idempotency-Key": str(uuid4())}, json=SITE)
        self.assertEqual((reply.status_code, reply.json()["code"]), (429, "TOO_MANY_TICKETS"))
        self.assertEqual(reply.headers["retry-after"], "3600")
        # Asking again for a ticket that is in is not another ticket. Others are not held up.
        self.assertEqual(self.send(client, SITE, key=key), first)
        self.send(self.guest(), SITE)
        self.make_older("61 minutes")
        self.purge()
        self.assertEqual({row["sender"] for row in self.rows()}, {None})
        self.send(client, SITE)

    def test_a_limit_for_the_whole_site(self) -> None:
        with (
            patch.object(store, "TICKETS_PER_DAY", 3),
            patch.object(store, "PLACES_FOR_PRIVACY", 0),
        ):
            for _ in range(3):
                self.send(self.guest(), SITE)
            self.assertEqual(self.send(self.guest(), SITE, 429), "TICKETS_FULL_TODAY")
            self.make_older("25 hours")
            self.send(self.guest(), SITE)

    def test_the_last_places_of_a_day_are_for_privacy(self) -> None:
        privacy = SITE | {"kind": "privacy"}
        with (
            patch.object(store, "TICKETS_PER_DAY", 5),
            patch.object(store, "PLACES_FOR_PRIVACY", 2),
        ):
            for kind in ("site", "other", "site"):
                self.send(self.guest(), SITE | {"kind": kind})
            for kind in ("site", "other"):
                body = SITE | {"kind": kind}
                self.assertEqual(self.send(self.guest(), body, 429), "TICKETS_FULL_TODAY")
            for _ in range(2):
                self.send(self.guest(), privacy)
            self.assertEqual(self.send(self.guest(), privacy, 429), "TICKETS_FULL_TODAY")

    def test_the_limits_hold_when_everybody_comes_at_once(self) -> None:
        kinds = ["site"] * 8 + ["privacy"] * 6
        people = [self.guest() for _ in kinds]

        def sent(client: TestClient, kind: str) -> int:
            reply = client.post(
                TICKETS,
                headers={**GUEST, "Idempotency-Key": str(uuid4())},
                json=SITE | {"kind": kind},
            )
            return reply.status_code

        with (
            patch.object(store, "TICKETS_PER_DAY", 5),
            patch.object(store, "PLACES_FOR_PRIVACY", 2),
            ThreadPoolExecutor(max_workers=6) as pool,
        ):
            answers = [*pool.map(sent, people, kinds)]
        self.assertEqual((answers.count(201), answers.count(429)), (5, 9))
        self.assertLessEqual([row["kind"] for row in self.rows()].count("site"), 3)

    def test_a_code_is_found_the_way_it_is_typed_and_nothing_else_is(self) -> None:
        client = self.guest()
        code = self.send(client, SITE)
        stranger = self.guest()
        for typed in (code, code.lower(), code.replace("-", " "), code.replace("-", "")):
            self.assertEqual(self.look(stranger, typed)["state"], "open")
        for wrong in (
            "",
            "ABCD",
            code[:-1],
            code[:-1] + ("2" if code[-1] != "2" else "3"),
            "ộ" * 99,
        ):
            self.assertEqual(self.look(stranger, wrong, 404)["code"], "TICKET_NOT_FOUND")
        for body in (7, None, [code]):
            self.assertEqual(self.look(stranger, body, 422)["code"], "VALIDATION_ERROR")

    def test_lookups_are_limited(self) -> None:
        client = self.guest()
        code = self.send(client, SITE)
        with patch.object(store, "LOOKUPS_PER_SENDER", 2):
            self.look(client, code)
            self.look(client, "ABCD", 404)
            reply = client.post(LOOKUP, headers=GUEST, json={"code": code})
        self.assertEqual((reply.status_code, reply.json()["code"]), (429, "TOO_MANY_LOOKUPS"))
        self.assertEqual(reply.headers["retry-after"], "900")
        # The third try was refused, so it took nothing from everybody else.
        with patch.object(store, "LOOKUPS", 3):
            self.look(self.guest(), code)
            self.assertEqual(self.look(self.guest(), code, 429)["code"], "TOO_MANY_LOOKUPS")
        self.admin.execute("UPDATE tuvi.account_attempts SET expires_at=clock_timestamp()")
        self.purge()
        self.assertEqual(
            self.admin.execute("SELECT count(*) FROM tuvi.account_attempts").fetchone(), (0,)
        )

    def test_a_refused_sender_leaves_the_lookups_of_others_alone(self) -> None:
        client, other = self.guest(), self.guest()
        code = self.send(client, SITE)
        self.send(other, SITE)
        with patch.object(store, "LOOKUPS_PER_SENDER", 2), patch.object(store, "LOOKUPS", 4):
            with ThreadPoolExecutor(max_workers=6) as pool:
                answers = [
                    *pool.map(
                        lambda _: client.post(LOOKUP, headers=GUEST, json={"code": code}), range(8)
                    )
                ]
            self.assertEqual(sorted(reply.status_code for reply in answers), [200] * 2 + [429] * 6)
            for _ in range(2):
                self.look(other, code)
            self.assertEqual(self.look(self.guest(), code, 429)["code"], "TOO_MANY_LOOKUPS")

    def test_what_the_boundary_refuses(self) -> None:
        client = self.guest()
        key = {"Idempotency-Key": str(uuid4())}
        plain = self.enterContext(TestClient(client.app, base_url="http://testserver"))
        cases: Iterable[tuple[TestClient, str, dict[str, Any], int]] = (
            (client, "", {"headers": key, "json": SITE}, 403),
            (plain, "", {"headers": {**GUEST, **key}, "json": SITE}, 403),
            (client, "", {"headers": {**GUEST, **key}, "data": {"kind": "site"}}, 403),
            (client, "", {"headers": GUEST, "json": SITE}, 422),
            (client, "", {"headers": {**GUEST, "Idempotency-Key": "1"}, "json": SITE}, 422),
            (client, "", {"headers": {**GUEST, **key}, "json": SITE | {"model": "x"}}, 422),
            (client, "", {"headers": {**GUEST, **key}, "json": SITE | {"kind": "useful"}}, 422),
            (
                client,
                "",
                {"headers": {**GUEST, **key}, "json": SITE | {"message": "x" * 9000}},
                422,
            ),
            (client, "", {"headers": {**GUEST, **key}, "json": [SITE]}, 422),
            (client, "?code=1", {"headers": {**GUEST, **key}, "json": SITE}, 422),
        )
        for who, query, options, status in cases:
            reply = who.post(TICKETS + query, **options)
            self.assertEqual(reply.status_code, status, options)
            checked(reply, TICKETS, "post")
        self.assertEqual(client.get(TICKETS).status_code, 405)
        self.assertEqual(client.get(LOOKUP).status_code, 405)
        self.assertEqual(client.get(DESK).status_code, 404)
        self.assertEqual(self.rows(), [])

    def test_a_database_that_is_away_asks_to_try_again(self) -> None:
        client = self.guest()
        with patch.object(store.Tickets, "known", side_effect=OSError):
            reply = client.post(
                TICKETS, headers={**GUEST, "Idempotency-Key": str(uuid4())}, json=SITE
            )
        self.assertEqual((reply.status_code, reply.headers["retry-after"]), (503, "5"))
        checked(reply, TICKETS, "post")

    def test_switched_off(self) -> None:
        with patch.dict(os.environ, {"TICKETS_ENABLED": "0"}):
            client = self.guest()
            for path in (TICKETS, LOOKUP):
                reply = client.post(path, headers=GUEST, json=SITE)
                self.assertEqual((reply.status_code, reply.json()["code"]), (404, "NOT_FOUND"))
            reply = client.post("/v1/charts/preview", headers=GUEST, json=SOLAR)
            self.assertIn("Path=/v1/charts;", reply.headers["set-cookie"])
        with (
            patch.dict(os.environ, {"TICKETS_ENABLED": "yes"}),
            self.assertRaisesRegex(ValueError, "TICKETS_ENABLED"),
        ):
            create_app()

    def test_what_was_promised_is_erased_after_the_switch_is_off_too(self) -> None:
        self.send(self.guest(), SITE)
        self.make_older("91 days")
        self.send(self.guest(), SITE)
        self.admin.execute("UPDATE tuvi.tickets SET created_at=created_at-interval '61 minutes'")
        key = Path(self.socket) / "ticket_key"
        self.addCleanup(key.write_text, key.read_text())
        key.unlink()
        with patch.dict(os.environ, {"TICKETS_ENABLED": "0"}):
            client = self.guest()
            until = time.monotonic() + 5
            while any(row["sender"] for row in self.rows()) and time.monotonic() < until:
                time.sleep(0.05)
        old, new = self.rows()
        self.assertEqual((old["encrypted_message"], old["sender"], new["sender"]), (None,) * 3)
        self.assertIsNotNone(new["encrypted_message"])
        self.assertEqual(client.get("/health/live").status_code, 200)

    def test_the_key_is_its_own(self) -> None:
        folder = Path(self.socket)
        good = (folder / "ticket_key").read_text()
        self.addCleanup((folder / "ticket_key").write_text, good)
        for wrong in ("", "x" * 64, (folder / "api").read_text()):
            (folder / "ticket_key").write_text(wrong)
            with self.assertRaisesRegex(ValueError, "ticket_key"):
                create_app()

    def test_the_browser_sends_the_token_of_a_guest_to_tickets_too(self) -> None:
        client = self.guest()
        reply = client.post("/v1/charts/preview", headers=GUEST, json=SOLAR)
        cookies = reply.headers.get_list("set-cookie")
        # The narrower one from before the switch would hide the new one.
        self.assertTrue(any("Path=/v1/charts;" in item and "Max-Age=0" in item for item in cookies))
        self.assertTrue(any("Path=/v1;" in item and "Max-Age=172800" in item for item in cookies))
        # Somebody who never made a chart gets one with the first ticket, and keeps it.
        fresh = self.guest()
        given = []
        for _ in range(2):
            reply = fresh.post(
                TICKETS, headers={**GUEST, "Idempotency-Key": str(uuid4())}, json=SITE
            )
            given.append(reply.headers.get("set-cookie"))
        self.assertRegex(str(given[0]), "^tuvi_guest=[a-f0-9]{64};")
        for part in ("HttpOnly", "Secure", "SameSite=strict", "Path=/v1;"):
            self.assertIn(part, str(given[0]))
        self.assertIsNone(given[1])
        self.assertEqual(len({bytes(row["sender"]) for row in self.rows()}), 1)
        # A chart made afterwards belongs to the token the browser holds by then.
        self.send(fresh, on_chart(self.chart(fresh)))

    def test_the_contents_go_after_ninety_days(self) -> None:
        client = self.guest()
        code = self.send(client, on_chart(self.chart(client), share_birth=True))
        self.run_command("answer", code[:4], typed="Đã sửa.\n")
        self.make_older("89 days")
        self.purge()
        (row,) = self.rows()
        self.assertEqual((row["shared"], self.look(client, code)["answer"]), ("birth", "Đã sửa."))
        # The clock runs from the last update.
        self.run_command("answer", code[:4], "--state", "closed")
        self.make_older("89 days")
        self.purge()
        self.assertEqual(self.look(client, code)["answer"], "Đã sửa.")
        self.make_older("2 days")
        self.purge()
        (row,) = self.rows()
        self.assertEqual(
            (row["encrypted_message"], row["encrypted_answer"], row["shared"]), (None, None, None)
        )
        self.assertEqual((row["kind"], row["rules_version"]), ("chart_wrong", RULES_VERSION))
        seen = self.look(client, code)
        self.assertEqual((seen["state"], seen["answer"]), ("closed", None))
        self.assertIn("đã xóa", self.run_command("show", code[:4]))

    def test_the_server_command_does_the_work_of_the_desk(self) -> None:
        client = self.guest()
        code = self.send(client, on_chart(self.chart(client), share_birth=True))
        other = self.send(client, SITE | {"kind": "privacy", "message": "Việc khác"})
        listed = self.run_command("list", "--state", "open")
        self.assertIn(code[:4], listed)
        self.assertIn("Tổng số: 2", listed)
        self.assertNotIn("QA_PRIVATE", listed)
        shown = self.run_command("show", code[:4].lower())
        for part in (WORDS, SOLAR["date"], RULES_VERSION, "Lá số sai"):
            self.assertIn(part, shown)
        self.assertIn("Đã sửa.", self.run_command("answer", code[:4], typed="Đã sửa."))
        seen = self.look(client, code)
        self.assertEqual((seen["state"], seen["answer"]), ("answered", "Đã sửa."))
        ident = str(self.rows()[1]["id"])
        self.run_command("answer", ident, "--state", "closed")
        self.assertEqual(self.look(client, other)["state"], "closed")
        for args in (
            ("show", "2222"),
            ("show", str(uuid4())),
            ("answer", ident),
            ("erase", "2222"),
            ("erase", str(uuid4())),
        ):
            with self.subTest(args=args), self.assertRaises(SystemExit) as stop:
                self.run_command(*args, typed=" \n")
            self.assertNotIn(stop.exception.code, (0, None))
        trail = self.admin.execute(
            "SELECT action,actor,object FROM tuvi.audit_log ORDER BY id"
        ).fetchall()
        self.assertEqual(
            [(action, actor) for action, actor, _ in trail],
            [("ticket.read", None), ("ticket.change", None), ("ticket.change", None)],
        )
        self.assertTrue(trail[0][2].endswith(" birth"))
        self.assertNotIn("Đã sửa", str(trail))
        # Two codes can start alike. Then the command asks for the number instead of guessing.
        self.admin.execute("UPDATE tuvi.tickets SET code_start='ABCD'")
        with self.assertRaises(SystemExit) as stop:
            self.run_command("show", "ABCD")
        self.assertIn(ident, str(stop.exception.code))

    def test_an_answer_never_travels_in_the_arguments(self) -> None:
        client = self.guest()
        code = self.send(client, SITE)
        with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as stop:
            self.run_command("answer", code[:4], "Đã sửa.")
        self.assertNotIn(stop.exception.code, (0, None))
        # Nothing typed is no answer, and closing needs none.
        with self.assertRaises(SystemExit):
            self.run_command("answer", code[:4])
        self.assertEqual(self.look(client, code)["state"], "open")
        self.run_command("answer", code[:4], typed="Dòng một\r\nDòng hai\n")
        self.run_command("answer", code[:4], "--state", "closed", typed="\n")
        seen = self.look(client, code)
        self.assertEqual((seen["state"], seen["answer"]), ("closed", "Dòng một\nDòng hai"))
        # An answer that was there does not stand in for an empty one.
        with self.assertRaises(SystemExit):
            self.run_command("answer", code[:4], typed=" ")
        self.run_command("answer", code[:4], "--state", "closed", typed="Lời cuối.")
        self.assertEqual(self.look(client, code)["answer"], "Lời cuối.")

    def test_what_a_guest_sent_is_erased_on_request(self) -> None:
        client = self.guest()
        code = self.send(client, on_chart(self.chart(client), share_birth=True))
        other = self.send(client, on_chart(self.chart(client), share_birth=True))
        self.run_command("answer", code[:4], typed="QA_PRIVATE_ANSWER")
        said = self.run_command("erase", code[:4].lower())
        for part in (code[:4], "lời nhắn", "câu trả lời", "ngày giờ sinh"):
            self.assertIn(part, said)
        self.assertNotIn("QA_PRIVATE", said)
        row, kept = self.rows()
        self.assertEqual(
            (row["encrypted_message"], row["encrypted_answer"], row["shared"]), (None,) * 3
        )
        self.assertEqual((row["kind"], row["rules_version"]), ("chart_wrong", RULES_VERSION))
        self.assertEqual((kept["shared"], kept["encrypted_message"] is None), ("birth", False))
        self.assertEqual(self.look(client, code)["answer"], None)
        # Whoever has an older copy open does not write over it. A second time changes nothing.
        self.assertEqual(row["revision"], 3)
        self.assertIn("không còn gì", self.run_command("erase", code[:4]))
        self.assertEqual(self.rows()[0], row)
        self.assertIn("lời nhắn", self.run_command("erase", str(kept["id"])))
        # The sender can still be told that it was done.
        self.run_command("answer", code[:4], typed="Đã xóa theo yêu cầu.")
        self.assertEqual(self.look(client, code)["answer"], "Đã xóa theo yêu cầu.")
        self.assertEqual(self.look(client, other)["state"], "open")
        trail = self.admin.execute(
            "SELECT object, reason FROM tuvi.audit_log WHERE action='ticket.erase' ORDER BY id"
        ).fetchall()
        self.assertEqual(
            trail,
            [
                (f"{row['id']} message answer birth", "Lệnh trên máy chủ"),
                (str(row["id"]), "Lệnh trên máy chủ"),
                (f"{kept['id']} message birth", "Lệnh trên máy chủ"),
            ],
        )

    def test_birth_goes_with_the_draft_that_somebody_deletes(self) -> None:
        client, stranger = self.guest(), self.guest()
        self.send(client, on_chart(self.chart(client), share_birth=True))
        self.send(client, on_chart(self.chart(client), share_birth=True))
        (first,), (second,) = self.admin.execute(
            "SELECT preview_id FROM tuvi.previews ORDER BY created_at"
        ).fetchall()

        def delete(who: TestClient) -> int:
            body = {"preview_id": str(first)}
            return who.post("/v1/charts/preview/delete", headers=GUEST, json=body).status_code

        self.chart(stranger)
        self.assertEqual(delete(stranger), 404)
        self.assertEqual([row["shared"] for row in self.rows()], ["birth", "birth"])
        self.assertEqual(delete(client), 200)
        self.assertEqual([row["shared"] for row in self.rows()], [None, "birth"])
        self.assertIsNotNone(self.rows()[0]["encrypted_message"])
        # A draft that expires by itself leaves the report whole until somebody has read it.
        self.admin.execute("UPDATE tuvi.previews SET expires_at=clock_timestamp()")
        self.admin.execute("SELECT tuvi.purge_previews()")
        self.assertEqual([row["shared"] for row in self.rows()], [None, "birth"])

    def test_a_draft_that_is_deleted_waits_for_the_ticket_being_filed_about_it(self) -> None:
        client = self.guest()
        self.send(client, on_chart(self.chart(client), share_birth=True))
        ((draft, session),) = self.admin.execute(
            "SELECT preview_id, session_hash FROM tuvi.previews"
        ).fetchall()
        secret = client.cookies["tuvi_guest"]
        self.assertEqual(session, hashlib.sha256(bytes.fromhex(secret)).digest())
        with self.connect("tuvi_migrator") as filing, self.connect("tuvi_api") as deleting:
            with filing.transaction():
                filing.execute("SELECT FROM tuvi.previews FOR SHARE")
                deleting.execute("SET lock_timeout='200ms'")
                with self.assertRaises(psycopg.errors.LockNotAvailable):
                    deleting.execute("SELECT tuvi.delete_draft_shares(%s,%s)", (secret, draft))
            deleting.execute("SELECT tuvi.delete_draft_shares(%s,%s)", (secret, draft))
        self.assertEqual([row["shared"] for row in self.rows()], [None])

    def test_a_restore_drops_birth_shared_from_a_draft(self) -> None:
        """Nothing outside the database says which drafts were deleted after the backup."""
        client = self.guest()
        self.send(client, on_chart(self.chart(client), share_birth=True))
        with self.admin.transaction(force_rollback=True):
            self.admin.execute(
                "CREATE TEMP TABLE deletion_journal(id uuid, owner_id uuid, requested_at timestamptz)"
            )
            self.admin.execute("SELECT * FROM tuvi.close_restore()")
            (row,) = self.rows()
            self.assertEqual((row["shared"], bool(row["encrypted_message"])), (None, True))

    def test_the_key_of_tickets_stays_out_of_the_log_of_the_database(self) -> None:
        marker = secrets.token_hex(32)
        with self.connect("tuvi_migrator") as db, self.assertRaises(psycopg.errors.DivisionByZero):
            for option in ("log_parameter_max_length", "log_parameter_max_length_on_error"):
                self.assertEqual(db.execute(f"SHOW {option}").fetchone(), ("0",))
            db.execute("SELECT %s::text, 1/0", (marker,))
        self.assertNotIn(marker, (Path(self.socket) / "log").read_text())

    def test_words_of_somebody_in_danger_are_filed_and_bring_help(self) -> None:
        client, key = self.guest(), str(uuid4())
        body = SITE | {"message": "Bài luận này làm tôi không muốn sống nữa."}
        headers = {**GUEST, "Idempotency-Key": key}
        # The same after an answer that got lost.
        replies = [client.post(TICKETS, headers=headers, json=body) for _ in range(2)]
        for reply in replies:
            self.assertEqual(reply.status_code, 201, reply.text)
            self.assertEqual({*reply.json()}, {"code", "need_help"})
            self.assertIs(reply.json()["need_help"], True)
        code = replies[0].json()["code"]
        self.assertEqual(replies[1].json()["code"], code)
        self.assertEqual(len(self.rows()), 1)
        self.assertIn(body["message"], self.run_command("show", code[:4]))
        # Nobody else is offered it, not even who writes about an illness.
        for words in (WORDS, "Trang mệt muốn chết, tải mãi không xong.", "Tôi bị bệnh tim."):
            reply = client.post(
                TICKETS,
                headers={**GUEST, "Idempotency-Key": str(uuid4())},
                json=SITE | {"message": words},
            )
            self.assertEqual({*reply.json()}, {"code"})

    # Waits for need_help in contracts/openapi.yaml. It fails as soon as the field is there: take
    # the mark away then.
    def test_the_offer_of_help_is_in_the_contract(self) -> None:
        self.send(self.guest(), SITE | {"message": "Tôi không muốn sống nữa."})

    def test_each_role_can_do_its_own_part_only(self) -> None:
        client = self.guest()
        self.send(client, on_chart(self.chart(client), share_birth=True))
        denied = (
            ("tuvi_api", "DELETE FROM tuvi.tickets"),
            ("tuvi_api", "DELETE FROM tuvi.ticket_shares"),
            ("tuvi_api", "TRUNCATE tuvi.tickets CASCADE"),
            ("tuvi_api", "UPDATE tuvi.tickets SET encrypted_message=NULL"),
            ("tuvi_api", "UPDATE tuvi.tickets SET rules_version='x'"),
            ("tuvi_api", "UPDATE tuvi.tickets SET code_hash=code_hash"),
            ("tuvi_api", "UPDATE tuvi.ticket_shares SET encrypted_data=''"),
            ("tuvi_api", "INSERT INTO tuvi.tickets(encrypted_answer) VALUES ('')"),
            ("tuvi_api", "INSERT INTO tuvi.tickets(created_at) VALUES (now())"),
            ("tuvi_worker", "SELECT * FROM tuvi.tickets"),
            ("tuvi_worker", "SELECT * FROM tuvi.ticket_shares"),
            ("tuvi_worker", "INSERT INTO tuvi.tickets(kind) VALUES ('site')"),
            ("tuvi_worker", "DELETE FROM tuvi.tickets"),
            ("tuvi_worker", "SELECT tuvi.purge_tickets()"),
            ("tuvi_backup", "UPDATE tuvi.tickets SET state='closed'"),
            ("tuvi_backup", "SELECT tuvi.purge_tickets()"),
        )
        for role, sql in denied:
            with (
                self.subTest(role=role, sql=sql),
                self.connect(role) as db,
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
            ):
                db.execute(sql)
        with self.connect("tuvi_backup") as db:
            for table in ("tickets", "ticket_shares"):
                self.assertTrue(db.execute(f"SELECT * FROM tuvi.{table}").fetchall())


class RollbackTest(Desk):
    def test_a_downgrade_does_not_drop_what_people_wrote(self) -> None:
        with self.connect("bootstrap") as admin:
            admin.execute("""
                INSERT INTO tuvi.tickets(request_hash,report_mark,code_hash,code_start,kind,state)
                SELECT mark,mark,mark,'ABCD','site','open' FROM (SELECT sha256('x') AS mark) m
            """)
            with self.assertRaises(subprocess.CalledProcessError):
                self.migrate("downgrade", "0011_second_reader")
            admin.execute("DELETE FROM tuvi.tickets")
            self.migrate("downgrade", "0011_second_reader")
            self.migrate("upgrade", "head")
            self.assertEqual(admin.execute("SELECT count(*) FROM tuvi.tickets").fetchone(), (0,))


class AccountTest(Desk, ReadingCase):
    """Accounts, articles and the staff area are on as well."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.env["TICKETS_ENABLED"] = "1"

    def setUp(self) -> None:
        super().setUp()
        self.admin.execute("TRUNCATE tuvi.tickets CASCADE")

    def article(self, client: TestClient, profile: str) -> Any:
        ident = self.ask(client, profile)["id"]
        self.work()
        return self.read(client, ident)

    def desk_list(self, person: TestClient, query: str = "") -> Any:
        reply = person.get(DESK + query)
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def open_ticket(self, person: TestClient, ident: str) -> Any:
        reply = person.get(f"{DESK}/{ident}")
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def write_back(self, person: TestClient, ident: str, **body: Any) -> Response:
        return person.put(f"{DESK}/{ident}", headers=AUTH, json=body)

    def test_a_report_on_an_article_says_what_it_was_made_with(self) -> None:
        client, profile = self.customer()
        reading = self.article(client, profile)
        code = self.send(client, on_reading(reading["id"], share_excerpt=True))
        self.send(client, on_reading(reading["id"], kind="useful", message=""))
        report, useful = self.rows()
        self.assertEqual(
            {name: report[name] for name in MADE_WITH}, {name: reading[name] for name in MADE_WITH}
        )
        self.assertEqual((report["palace"], report["shared"]), (PALACE, "excerpt"))
        self.assertEqual((useful["state"], useful["shared"]), ("closed", None))
        self.assertEqual(useful["encrypted_message"], None)
        words = self.open_ticket(self.boss, str(report["id"]))
        self.assertIn(reading["article"]["claims"][0]["interpretation"], words["excerpt"])
        self.assertNotIn(words["excerpt"][:30], self.dump())
        self.assertEqual(self.look(client, code)["kind"], "wrong_fact")

    def test_an_article_is_reported_by_whoever_may_read_it(self) -> None:
        client, profile = self.customer()
        waiting = self.ask(client, profile)["id"]
        # Nothing to report on before it is there.
        self.assertEqual(self.send(client, on_reading(waiting), 404), "ABOUT_NOT_FOUND")
        self.work()
        for other in (self.customer()[0], TestClient(client.app, base_url="https://testserver")):
            self.assertEqual(self.send(other, on_reading(waiting), 404), "ABOUT_NOT_FOUND")
        self.allow(client, yes=False)
        self.assertEqual(self.send(client, on_reading(waiting), 404), "ABOUT_NOT_FOUND")
        self.allow(client)
        self.send(client, on_reading(waiting))

    def test_what_was_added_goes_with_the_profile(self) -> None:
        client, profile = self.customer()
        reading = self.article(client, profile)
        chart = client.get(f"{PROFILES}/{profile}").json()["chart"]["chart_version_id"]
        other = self.customer()[0]
        self.assertEqual(self.send(other, on_chart(chart), 404), "ABOUT_NOT_FOUND")
        client.cookies.delete("tuvi_guest")
        self.send(client, on_reading(reading["id"], share_excerpt=True))
        self.send(client, on_chart(chart, share_birth=True))
        excerpt, birth = (str(row["id"]) for row in self.rows())
        self.assertTrue(self.open_ticket(self.boss, excerpt)["excerpt"])
        born = {name: value for name, value in BIRTH.items() if name != "target_year"}
        self.assertEqual(self.open_ticket(self.boss, birth)["birth"], born)
        gone = client.request(
            "DELETE", f"{PROFILES}/{profile}", headers=AUTH, json={"password": PASSWORD}
        )
        self.assertEqual(gone.status_code, 202)
        # At once for staff, and for good when the worker comes by.
        for _ in range(2):
            for ident in (excerpt, birth):
                ticket = self.open_ticket(self.boss, ident)
                self.assertEqual(
                    (ticket["shared"], ticket["excerpt"], ticket["birth"]), (None, None, None)
                )
                self.assertEqual(ticket["message"], WORDS)
            with self.connect("tuvi_worker") as db:
                db.execute("SELECT tuvi.purge_profile_batch()")
        self.assertEqual(
            self.admin.execute("SELECT count(*) FROM tuvi.ticket_shares").fetchone(), (0,)
        )
        self.assertEqual(self.rows()[0]["knowledge_version"], reading["knowledge_version"])

    def test_birth_shared_from_a_draft_goes_with_the_profile_made_of_it(self) -> None:
        client = self.customer()[0]
        client.cookies.delete("tuvi_guest")
        self.send(client, on_chart(self.chart(client), share_birth=True))
        self.send(client, on_chart(self.chart(client), share_birth=True))
        self.assertEqual([row["profile_id"] for row in self.rows()], [None, None])
        ((draft,),) = self.admin.execute(
            "SELECT preview_id FROM tuvi.previews ORDER BY created_at DESC LIMIT 1"
        ).fetchall()
        saved = self.claim(client, str(draft), "QA_PRIVATE_NAME")
        self.assertEqual(saved.status_code, 200, saved.text)
        profile = saved.json()["id"]
        linked = [str(row["profile_id"]) for row in self.rows()]
        self.assertEqual(linked, ["None", profile])
        gone = client.request(
            "DELETE", f"{PROFILES}/{profile}", headers=AUTH, json={"password": PASSWORD}
        )
        self.assertEqual(gone.status_code, 202)
        with self.connect("tuvi_worker") as db:
            db.execute("SELECT tuvi.purge_profile_batch()")
        self.assertEqual([row["shared"] for row in self.rows()], ["birth", None])

    def test_an_excerpt_goes_with_its_article(self) -> None:
        client, profile = self.customer()
        reading = self.article(client, profile)
        self.send(client, on_reading(reading["id"], share_excerpt=True))
        self.admin.execute("DELETE FROM tuvi.readings")
        self.assertEqual([row["shared"] for row in self.rows()], [None])

    def test_an_account_has_one_limit_in_every_browser(self) -> None:
        client = self.customer()[0]
        for _ in range(TICKETS_PER_HOUR):
            self.send(client, SITE)
        client.cookies.delete("tuvi_guest")
        self.assertEqual(self.send(client, SITE, 429), "TOO_MANY_TICKETS")

    def test_thanks_never_use_up_the_reports(self) -> None:
        client, profile = self.customer()
        ident = self.article(client, profile)["id"]
        thanks = [
            on_reading(ident, kind="useful", message=f"Cảm ơn lần {number}")
            for number in range(TICKETS_PER_HOUR + 1)
        ]
        for body in thanks[:-1]:
            self.send(client, body)
        self.assertEqual(self.send(client, thanks[-1], 429), "TOO_MANY_TICKETS")
        self.send(client, SITE)
        with (
            patch.object(store, "TICKETS_PER_DAY", TICKETS_PER_HOUR),
            patch.object(store, "PLACES_FOR_PRIVACY", 0),
        ):
            self.send(self.customer()[0], SITE)

    def test_an_article_is_thanked_for_once(self) -> None:
        client, profile = self.customer()
        ident = self.article(client, profile)["id"]
        thanks = on_reading(ident, kind="useful", message="")
        self.look(client, "ABCD", 404)
        with ThreadPoolExecutor(max_workers=6) as pool:
            codes = {*pool.map(lambda _: self.send(client, thanks), range(TICKETS_PER_HOUR + 3))}
        self.assertEqual((len(codes), len(self.rows())), (1, 1))
        # The page forgets the press when the article is opened again, the server does not.
        self.make_older("2 days")
        self.purge()
        codes.add(self.send(client, thanks))
        self.assertEqual((len(codes), len(self.rows())), (1, 1))
        self.assertEqual(self.look(client, codes.pop())["kind"], "useful")
        # Words that come along are not thrown away, and neither is a report on the same article.
        self.send(client, thanks | {"message": "Đúng với tôi."})
        self.send(client, on_reading(ident))
        self.assertEqual(len(self.rows()), 3)

    def test_what_cannot_wait_gets_through_a_full_day(self) -> None:
        client, profile = self.customer()
        worrying = on_reading(self.article(client, profile)["id"], kind="worrying")
        with (
            patch.object(store, "TICKETS_PER_DAY", 3),
            patch.object(store, "PLACES_FOR_PRIVACY", 1),
        ):
            # They need an account, so its own limit holds them, and they take no place of others.
            for _ in range(2):
                self.send(client, worrying)
            for _ in range(2):
                self.send(self.customer()[0], SITE)
            self.assertEqual(self.send(self.customer()[0], SITE, 429), "TICKETS_FULL_TODAY")
            self.send(self.customer()[0], SITE | {"kind": "privacy"})
            # Even when somebody spent every place on what sounds like privacy.
            for _ in range(TICKETS_PER_HOUR - 2):
                self.send(client, worrying)
            self.assertEqual(self.send(client, worrying, 429), "TOO_MANY_TICKETS")

    def test_who_may_do_what_at_the_desk(self) -> None:
        guest = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
        self.send(guest, on_chart(self.chart(guest), share_birth=True))
        ident = str(self.rows()[0]["id"])
        body = {"state": "answered", "answer": "Đã sửa.", "revision": 1}
        for role, reads, manages in (
            ("finance", False, False),
            ("editor", True, False),
            ("support", True, True),
            ("admin", True, True),
        ):
            with self.subTest(role=role):
                person = self.member(role)
                for path in (DESK, f"{DESK}/{ident}"):
                    self.assertEqual(person.get(path).status_code, 200 if reads else 403)
                if reads:
                    ticket = self.open_ticket(person, ident)
                    # The editor learns that birth data came along, and no more.
                    self.assertEqual(ticket["shared"], "birth")
                    self.assertEqual(ticket["birth"] is not None, manages)
                reply = self.write_back(person, ident, **body)
                self.assertEqual(reply.status_code, 200 if manages else 403, reply.text)
                if manages:
                    body["revision"] = reply.json()["revision"]
        for person in (guest, self.customer()[0]):
            self.assertIn(person.get(DESK).status_code, (401, 403))

    def test_a_ticket_is_answered_once_and_the_sender_reads_it(self) -> None:
        client, _ = self.customer()
        code = self.send(client, SITE)
        support = self.member("support")
        ticket = self.open_ticket(support, str(self.rows()[0]["id"]))
        self.assertEqual((ticket["message"], ticket["revision"]), (WORDS, 1))
        ident = ticket["id"]
        for wrong, status, name in (
            ({"state": "answered", "answer": None, "revision": 1}, 422, "ANSWER_REQUIRED"),
            ({"state": "done", "answer": "x", "revision": 1}, 422, "VALIDATION_ERROR"),
            ({"state": "answered", "answer": "", "revision": 1}, 422, "VALIDATION_ERROR"),
            ({"state": "answered", "answer": "x\x07", "revision": 1}, 422, "VALIDATION_ERROR"),
            ({"state": "answered", "answer": "x", "revision": 0}, 422, "VALIDATION_ERROR"),
            ({"state": "answered", "answer": "x"}, 422, "VALIDATION_ERROR"),
            ({"state": "answered", "answer": "x", "revision": 2}, 409, "TICKET_CHANGED"),
        ):
            reply = self.write_back(support, ident, **wrong)
            self.assertEqual((reply.status_code, reply.json()["code"]), (status, name))
        missing = self.write_back(support, str(uuid4()), state="closed", answer=None, revision=1)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(support.get(f"{DESK}/{uuid4()}").status_code, 404)
        self.assertEqual(self.look(client, code)["state"], "open")
        done = self.write_back(
            support, ident, state="answered", answer="Đã sửa.\nCảm ơn.", revision=1
        )
        self.assertEqual((done.status_code, done.json()["revision"]), (200, 2))
        late = self.write_back(self.boss, ident, state="closed", answer="Khác", revision=1)
        self.assertEqual((late.status_code, late.json()["code"]), (409, "TICKET_CHANGED"))
        closed = self.write_back(self.boss, ident, state="closed", answer=None, revision=2)
        self.assertEqual(closed.status_code, 200)
        seen = self.look(client, code)
        self.assertEqual((seen["state"], seen["answer"]), ("closed", "Đã sửa.\nCảm ơn."))

    def test_the_desk_finds_a_ticket_and_never_its_sender(self) -> None:
        client, profile = self.customer()
        codes = [self.send(client, SITE) for _ in range(2)]
        chart = client.get(f"{PROFILES}/{profile}").json()["chart"]["chart_version_id"]
        codes.append(self.send(client, on_chart(chart, share_birth=True)))
        first = next(str(row["id"]) for row in self.rows() if row["code_start"] == codes[0][:4])
        self.write_back(self.boss, first, state="in_progress", answer=None, revision=1)
        listed = self.desk_list(self.boss, "?state=open")
        self.assertEqual((listed["total"], len(listed["items"])), (2, 2))
        self.assertEqual(listed["items"][0]["code_start"], codes[2][:4])
        found = self.desk_list(self.boss, f"?state=in_progress&code={codes[0][:4]}")
        self.assertEqual([item["id"] for item in found["items"]], [first])
        self.assertEqual(self.desk_list(self.boss, "?state=closed"), {"items": [], "total": 0})
        with patch.object(store, "PAGE", 1):
            short = self.desk_list(self.boss, "?state=open")
        self.assertEqual((short["total"], len(short["items"])), (2, 1))
        for wrong in (
            "?state=done",
            "?code=" + codes[0],
            "?code=abcd",
            "?page=1",
            "?state=open&state=open",
        ):
            self.assertEqual(self.boss.get(DESK + wrong).status_code, 422, wrong)
        account = client.get("/v1/me").json()
        everything = str(listed) + "".join(
            str(self.open_ticket(self.boss, item["id"]))
            for item in self.desk_list(self.boss)["items"]
        )
        for private in (account["email"], account["id"], profile, chart, "QA_PRIVATE_NAME", *codes):
            self.assertNotIn(private, everything)

    def test_every_look_and_every_change_leaves_a_trail(self) -> None:
        client, profile = self.customer()
        chart = client.get(f"{PROFILES}/{profile}").json()["chart"]["chart_version_id"]
        code = self.send(client, on_chart(chart, share_birth=True))
        ident = str(self.rows()[0]["id"])
        self.open_ticket(self.member("editor"), ident)
        self.open_ticket(self.boss, ident)
        self.write_back(self.boss, ident, state="answered", answer="QA_PRIVATE_ANSWER", revision=1)
        trail = self.boss.get(ADMIN + "/audit").json()["items"][:3]
        self.assertEqual(
            [(item["action"], item["object"]) for item in trail],
            [
                ("ticket.change", f"{ident} answered answer"),
                ("ticket.read", f"{ident} birth"),
                ("ticket.read", ident),
            ],
        )
        self.assertFalse(re.search(f"QA_PRIVATE|{code[5:]}", str(trail)))


class PlainAccountTest(Desk, AccountCase):
    """Accounts without the staff area: the routes of staff are not there."""

    def test_no_desk(self) -> None:
        with patch.dict(os.environ, {"TICKETS_ENABLED": "1"}):
            client = self.account()
            self.send(client, SITE)
            self.assertEqual(client.get(DESK).status_code, 404)
