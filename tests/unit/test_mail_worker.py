"""FR-69. The worker that sends mail, against real PostgreSQL and the made-up mail server. One
class, because each starts a PostgreSQL of its own."""

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from email.message import EmailMessage
from pathlib import Path
from threading import Event
from typing import Any
from unittest.mock import patch
from uuid import UUID, uuid4

from psycopg.errors import InsufficientPrivilege

from apps.worker import mail as worker
from src.adapters.mail import DAYS, Down, Line, Rejected, sender
from tests.integration.fake_mail import HANG_UP, Box
from tests.unit.test_mail import LOGIN, SITE, served
from tests.unit.test_reports_db import ReportCase

ROOT = Path(__file__).resolve().parents[2]
KEY = "cd" * 32
TO = "nguoi.thu@example.test"
MINUTE = 60


class Instead:
    """A way to send that does what a test wants before it answers."""

    def __init__(self, act: Callable[[EmailMessage], object]) -> None:
        self.act = act

    def send(self, message: EmailMessage) -> None:
        self.act(message)


class MailWorkerTest(ReportCase):
    def setUp(self) -> None:
        super().setUp()
        self.box: Box = self.enterContext(served())
        self.alive = Path(self.socket) / "alive"
        self.alive.unlink(missing_ok=True)
        self.events: list[str] = []
        self.enterContext(
            patch.object(worker, "event", lambda service, name: self.events.append(name))
        )

    def desk(self, **other: Any) -> worker.Desk:
        password = (Path(self.socket) / "worker").read_text().strip()
        desk = worker.Desk(
            self.socket,
            password,
            KEY,
            SITE,
            sender("Trang thử <bao@thu.example.test>"),
            Line("localhost", self.box.port, "none"),
            self.alive,
        )
        return replace(desk, **other)

    def step(self, **other: Any) -> str | None:
        return worker.step(self.desk(**other), self.worker)

    def waiting(self, mark: str = "a", to: str = TO, article: str = "ready") -> tuple[UUID, UUID]:
        """A mail for a report that is there, and the report."""
        report = self.report(article, mark)
        self.db.execute(
            "UPDATE tuvi.reports SET state='ready', finished_at=now() WHERE id=%s", (report,)
        )
        mail = self.mail(report, "queued")
        self.db.execute(
            "UPDATE tuvi.mails SET encrypted_to=tuvi.profile_encrypt(%s,%s) WHERE id=%s",
            (to, KEY, mail),
        )
        return mail, report

    def row(self, mail: UUID) -> Any:
        """state, why, attempt. What the table demands of the rest is checked by the table."""
        return self.one("SELECT state,why,attempt FROM tuvi.mails WHERE id=%s", mail)

    def due(self, mail: UUID) -> None:
        """As if its time had come, or its worker had died."""
        self.db.execute(
            "UPDATE tuvi.mails SET next_at=now(), lease_until=lease_until-interval '1 hour'"
            " WHERE id=%s",
            (mail,),
        )

    def reports(self) -> Any:
        return self.db.execute(
            "SELECT r::text, f::text FROM tuvi.reports r LEFT JOIN tuvi.report_files f"
            " ON f.report_id=r.id ORDER BY r.id"
        ).fetchall()

    # --- What is sent and what is not

    def test_a_report_that_is_there_is_told_of_once(self) -> None:
        mail, report = self.waiting()
        before = self.reports()
        self.assertEqual(self.step(), "sent")
        self.assertEqual(self.row(mail), ("sent", None, 1))
        self.assertIsNone(self.one("SELECT encrypted_to FROM tuvi.mails"))
        (got,) = self.box.mails
        self.assertEqual(got["to"], TO)
        self.assertIn(f"{SITE}/bao-cao/{report}", got["text"])
        self.assertIsNone(self.step())
        self.assertEqual((len(self.box.mails), self.events), (1, []))
        self.assertEqual(self.reports(), before)

    def test_a_code_goes_to_its_account_and_is_kept_nowhere(self) -> None:
        for purpose, where in (("verify", "Đã có mã xác minh"), ("reset", "Quên mật khẩu")):
            with self.subTest(purpose):
                mail, code = self.letter_with_code(purpose)
                self.assertEqual(self.step(), "sent")
                self.assertEqual(self.row(mail), ("sent", None, 1))
                self.assertIsNone(self.one("SELECT encrypted_to FROM tuvi.mails WHERE id=%s", mail))
                got = self.box.mails[-1]
                self.assertEqual(got["to"], TO)
                for part in (code, where, f"{SITE}/ho-so", "15 phút"):
                    self.assertIn(part, got["text"])
                self.assertNotIn(code, str(self.events))

    def test_a_code_that_is_too_old_is_not_sent(self) -> None:
        mail, _ = self.letter_with_code("verify")
        self.db.execute(
            "UPDATE tuvi.mails SET created_at=now()-interval '16 minutes' WHERE id=%s", (mail,)
        )
        self.assertEqual(self.step(), "gone")
        self.assertEqual(self.row(mail), ("canceled", "gone", 1))
        self.assertEqual(self.box.mails, [])

    def test_codes_go_first_and_are_tried_again_soon(self) -> None:
        report, _ = self.waiting()
        code, _ = self.letter_with_code("reset")
        self.box.answers = {"end": "451 4.3.0 try later"}
        self.assertEqual(self.step(), "queued")
        self.assertEqual((self.row(code)[2], self.row(report)[2]), (1, 0))
        left = self.one(
            "SELECT extract(epoch FROM next_at-clock_timestamp()) FROM tuvi.mails WHERE id=%s", code
        )
        self.assertLessEqual(float(left), 30)

    def test_a_code_goes_to_nobody_who_was_not_invited(self) -> None:
        mail, _ = self.letter_with_code("verify", "stranger@example.com")
        self.assertEqual(self.step(), "outside")
        self.assertEqual(self.row(mail), ("failed", "rejected", 1))
        self.assertEqual(self.box.mails, [])

    def letter_with_code(self, purpose: str, to: str = TO) -> tuple[UUID, str]:
        code = uuid4().hex
        mail = self.one(
            """
            INSERT INTO tuvi.mails(owner_id,kind,encrypted_to,state)
            SELECT id, %s, tuvi.profile_encrypt(%s,%s), 'queued' FROM tuvi.accounts LIMIT 1
            RETURNING id
            """,
            purpose,
            f"{to} {code}",
            KEY,
        )
        return mail if isinstance(mail, UUID) else mail[0], code

    def test_nothing_is_due(self) -> None:
        mail, _ = self.waiting()
        for change in (
            "state='held'",
            "state='queued', next_at=now()+interval '1 minute'",
            "state='sending', next_at=now(), lease_token=gen_random_uuid(),"
            " lease_until=now()+interval '1 minute'",
        ):
            with self.subTest(change):
                self.db.execute(f"UPDATE tuvi.mails SET {change} WHERE id=%s", (mail,))
                self.assertIsNone(self.step())
        self.assertEqual(self.box.heard, [])

    def test_nothing_is_said_about_a_report_that_may_not_be_had(self) -> None:
        def consent(report: UUID) -> None:
            self.agree(False)
            self.addCleanup(self.agree, True)

        def returned(report: UUID) -> None:
            self.assertIsNone(self.give_back(self.grant(self.bought, "quan_loc"), self.owner))

        def deleted(report: UUID) -> None:
            self.db.execute("UPDATE tuvi.profiles SET deleted_at=now() WHERE id=%s", (self.chart,))

        def not_ready(report: UUID) -> None:
            self.db.execute("UPDATE tuvi.reports SET state='writing', finished_at=NULL")

        def expired(report: UUID) -> None:
            self.db.execute("UPDATE tuvi.reports SET state='expired'")

        for spoil in (not_ready, expired, consent, deleted, returned):
            with self.subTest(spoil.__name__):
                self.setUpAgain()
                # An article that was delivered cannot go back, so here there never was one.
                mail, report = self.waiting(article="canceled")
                spoil(report)
                before = self.reports()
                self.assertEqual(self.step(), "gone")
                self.assertEqual(self.row(mail), ("canceled", "gone", 1))
                self.assertEqual(self.reports(), before)
        self.assertEqual(self.box.heard, [])

    def setUpAgain(self) -> None:
        """Another person, for the next turn of a loop."""
        self.db.execute("TRUNCATE tuvi.accounts CASCADE")
        self.owner = self.person(xu=200)
        self.chart = self.profile(self.owner)
        self.agree(True)
        self.bought = self.whole(self.owner, self.chart, pay="xu")

    def test_a_profile_that_goes_while_its_mail_is_sent(self) -> None:
        self.waiting()
        gone = Instead(lambda message: self.db.execute("DELETE FROM tuvi.profiles"))
        self.assertEqual(self.step(line=gone), "lost")
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.mails"), 0)

    def test_no_address_outside_the_test_domain(self) -> None:
        for mark, to in (("a", "a@example.com"), ("b", f"{TO}\r\nBcc: b@example.test")):
            mail, _ = self.waiting(mark, to)
            self.assertEqual(self.step(), "outside")
            self.assertEqual(self.row(mail), ("failed", "rejected", 1))
        self.assertEqual(self.box.heard, [])

    # --- What the server says

    def test_a_server_that_will_not_have_it(self) -> None:
        mail, _ = self.waiting()
        before = self.reports()
        self.box.answers = {"rcpt": f"550 5.1.1 {TO} unknown"}
        self.assertEqual(self.step(), "rejected")
        self.assertEqual(self.row(mail), ("failed", "rejected", 1))
        self.assertEqual(self.events, ["server_550"])
        self.assertEqual(self.reports(), before)
        self.assertIsNone(self.step())

    def test_trouble_is_tried_again_less_and_less_often_and_then_given_up(self) -> None:
        mail, _ = self.waiting()
        before = self.reports()
        troubles = ({"rcpt": "450 later"}, {"end": "451 later"}, {"connect": HANG_UP},
                    {"mail": "550 who are you"}, {"data": HANG_UP})  # fmt: skip
        waits = (1, 5, 30, 120)
        for number, trouble in enumerate(troubles, 1):
            self.box.answers = trouble
            said = self.step()
            if number <= len(waits):
                self.assertEqual((said, self.row(mail)), ("queued", ("queued", None, number)))
                left = self.one(
                    "SELECT extract(epoch FROM next_at-clock_timestamp()) FROM tuvi.mails"
                )
                self.assertAlmostEqual(float(left), waits[number - 1] * MINUTE, delta=10)
                # Not before its time.
                self.assertIsNone(self.step())
                self.due(mail)
            self.assertEqual(self.reports(), before)
        self.assertEqual(said, "unavailable")
        self.assertEqual(self.row(mail), ("failed", "unavailable", 5))
        self.assertEqual(
            self.events,
            ["server_said_450", "server_said_451", "server_no_connection", "server_said_550",
             "server_broken_off"],
        )  # fmt: skip
        # Somebody presses "send again", and the file is the one that was there.
        self.box.answers = {}
        again = self.mail(self.one("SELECT id FROM tuvi.reports"), "queued")
        self.db.execute(
            "UPDATE tuvi.mails SET encrypted_to=tuvi.profile_encrypt(%s,%s) WHERE id=%s",
            (TO, KEY, again),
        )
        self.assertEqual((self.step(), self.reports()), ("sent", before))

    def test_a_wrong_key_is_trouble_and_no_end(self) -> None:
        mail, _ = self.waiting()
        self.assertEqual(self.step(key="ef" * 32), "queued")
        self.assertEqual((self.row(mail), self.events), (("queued", None, 1), ["fault"]))
        self.assertEqual(self.box.heard, [])

    # --- Workers that die or come too late

    def test_a_worker_that_was_replaced_writes_nothing(self) -> None:
        for number, late in enumerate((None, Down("broken_off"), Rejected(550), ValueError())):
            with self.subTest(late):
                mail, _ = self.waiting("abcd"[number])

                def meanwhile(
                    message: EmailMessage, late: Exception | None = late, mail: UUID = mail
                ) -> None:
                    self.due(mail)
                    with self.connect("tuvi_worker") as db:
                        self.assertEqual(worker.step(self.desk(), db), "sent")
                    if late:
                        raise late

                self.assertEqual(self.step(line=Instead(meanwhile)), "lost")
                self.assertEqual(self.row(mail), ("sent", None, 2))

    def test_two_workers_never_take_the_same_mail(self) -> None:
        first, _ = self.waiting("a")
        self.waiting("b")

        def meanwhile(message: EmailMessage) -> None:
            with self.connect("tuvi_worker") as db:
                self.assertEqual(worker.step(self.desk(), db), "sent")
                self.assertIsNone(worker.step(self.desk(), db))
            self.desk().line.send(message)

        self.assertEqual(self.step(line=Instead(meanwhile)), "sent")
        idents = {dict(mail["headers"])["Message-ID"] for mail in self.box.mails}
        self.assertEqual((len(self.box.mails), len(idents)), (2, 2))

    def test_a_mail_that_kills_its_worker_is_given_up(self) -> None:
        mail, _ = self.waiting()

        def die(message: EmailMessage) -> None:
            raise SystemExit

        for _ in range(5):
            with self.assertRaises(SystemExit):
                self.step(line=Instead(die))
            self.assertEqual(self.row(mail)[0], "sending")
            self.due(mail)
        self.assertEqual(self.step(), "unavailable")
        self.assertEqual((self.row(mail), self.box.mails), (("failed", "unavailable", 6), []))

    def test_killed_after_sending_and_before_noting_it(self) -> None:
        """The one way to send twice. Whoever gets both can tell that they are one."""
        mail, _ = self.waiting()
        before = self.reports()
        # The server has it, and takes its time to say so.
        self.box.slow = {"end": 30}
        process = self.process()
        self.until(lambda: bool(self.box.mails))
        process.kill()
        process.communicate(timeout=10)
        self.assertEqual(self.row(mail), ("sending", None, 1))
        self.box.slow = {}
        # Nobody touches it while it could still be on its way.
        self.assertIsNone(self.step())
        left = self.one("SELECT extract(epoch FROM lease_until-clock_timestamp()) FROM tuvi.mails")
        self.assertGreater(float(left), 90)
        self.due(mail)
        self.assertEqual(self.step(), "sent")
        first, second = (dict(one["headers"])["Message-ID"] for one in self.box.mails)
        self.assertEqual(first, second)
        self.assertEqual((self.row(mail), self.reports()), (("sent", None, 2), before))

    # --- The process

    def rests(self, rounds: int, **other: Any) -> list[float]:
        """Runs until it has rested that often."""
        found: list[float] = []
        stop = Event()

        def rest(desk: worker.Desk, stop: Event, seconds: float) -> None:
            found.append(seconds)
            if len(found) == rounds:
                stop.set()

        with patch.object(worker, "_rest", rest):
            worker.run(self.desk(**other), stop)
        return found

    def test_trouble_of_the_server_does_not_eat_up_the_queue(self) -> None:
        mails = [self.waiting(mark)[0] for mark in "abcdef"]
        for trouble in ({"mail": "530 log in first"}, {"end": "550 domain is not verified"}):
            self.box.answers, self.box.heard = trouble, []
            # One mail each time, and all the others keep their attempts.
            self.assertEqual(self.rests(3), [60, 120, 240])
            self.assertEqual(self.box.heard.count("MAIL"), 3)
            self.assertLessEqual(max(self.row(mail)[2] for mail in mails), 1)
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.mails WHERE why='rejected'"), 3)

    def test_the_rest_has_an_end_and_starts_over_after_a_mail_that_went(self) -> None:
        said = iter(["queued"] * 6 + ["sent", "gone", "outside", "rejected", "lost", "unavailable",
                                      "sent", "queued", None])  # fmt: skip
        with patch.object(worker, "step", lambda desk, db: next(said)):
            rests = self.rests(10)
        self.assertEqual(rests, [60, 120, 240, 300, 300, 300, 60, 120, 60, 5])

    def test_a_lost_database(self) -> None:
        self.assertEqual(self.rests(2, host="/tmp/nowhere"), [5, 5])
        self.assertEqual(self.events, ["database_unavailable"] * 2)

    def test_a_resting_worker_shows_that_it_is_alive_and_hears_the_end(self) -> None:
        stop, touched = Event(), 0

        def wait(seconds: float) -> None:
            nonlocal touched
            self.assertLessEqual(seconds, 10)
            touched += self.alive.exists()
            self.alive.unlink()
            if touched == 3:
                stop.set()

        with patch.object(stop, "wait", wait):
            worker._rest(self.desk(), stop, 600)
        self.assertEqual(touched, 3)

    def environment(self) -> dict[str, str]:
        for name, value in (("mail_key", KEY), ("mail_password", LOGIN[1])):
            (Path(self.socket) / name).write_text(value + "\n")
        return {
            "PATH": os.environ["PATH"],
            "APP_ENV": "test",
            "BUILD_SHA": "a" * 40,
            "DB_HOST": self.socket,
            "SECRETS_DIR": self.socket,
            "MAIL_HOST": "localhost",
            "MAIL_PORT": str(self.box.port),
            "MAIL_TLS": "none",
            "MAIL_FROM": "Trang thử <bao@thu.example.test>",
            "MAIL_ALIVE": str(self.alive),
            "SITE_URL": SITE,
        }

    def process(self, **changes: str) -> subprocess.Popen[str]:
        process = subprocess.Popen(
            [sys.executable, "-m", "apps.worker.mail"],
            cwd=ROOT,
            env=self.environment() | changes,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        self.addCleanup(process.kill)
        return process

    def until(self, done: Callable[[], bool]) -> None:
        end = time.monotonic() + 20
        while not done():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.05)

    def test_the_process_sends_says_little_and_stops_when_told_to(self) -> None:
        sent, report = self.waiting("a")
        self.box.login = LOGIN
        # The second one hears no, in words that quote the address.
        process = self.process(MAIL_USER=LOGIN[0])
        self.until(lambda: self.row(sent)[0] == "sent")
        self.box.answers = {"rcpt": f"450 4.2.1 <{TO}> {report} is busy"}
        other, second = self.waiting("b")
        self.until(lambda: self.row(other)[0] == "queued" and self.row(other)[2] == 1)
        # In the middle of a long rest.
        process.send_signal(signal.SIGTERM)
        out, _ = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 0)
        names = [json.loads(line)["event"] for line in out.splitlines()]
        self.assertEqual(names, ["started", "sent", "server_said_450", "queued", "stopped"])
        for private in (TO, "example", *map(str, (sent, report, other, second)), KEY, *LOGIN):
            self.assertNotIn(private, out)
        self.assertLess(time.time() - self.alive.stat().st_mtime, 30)

    def test_it_starts_only_with_settings_that_make_sense(self) -> None:
        good = self.environment()
        with patch.dict(os.environ, good | {"MAIL_USER": LOGIN[0]}, clear=True):
            desk = worker.Desk.load()
            line = Line("localhost", self.box.port, "none", *LOGIN)
            self.assertEqual(desk, self.desk(line=line))
            for private in (desk.password, KEY, LOGIN[1]):
                self.assertNotIn(private, repr(desk))
            for name, wrong in (
                ("APP_ENV", "production"),
                ("APP_ENV", "staging"),
                ("BUILD_SHA", "abc"),
                ("DB_HOST", "a b"),
                ("MAIL_TLS", ""),
                ("MAIL_HOST", ""),
                ("MAIL_FROM", ""),
                ("SITE_URL", ""),
                ("SITE_URL", "http://tuvi.example.test"),
                ("SITE_URL", SITE + "/"),
                ("SITE_URL", SITE + "/x"),
                ("SITE_URL", "https://a@tuvi.example.test"),
                ("SITE_URL", SITE + "\n"),
                ("SITE_URL", 'https://x"y'),
            ):
                with (
                    self.subTest(name=name, wrong=wrong),
                    patch.dict(os.environ, {name: wrong}),
                    self.assertRaises(ValueError),
                ):
                    worker.Desk.load()
            with patch.dict(os.environ, {"SITE_URL": "https://localhost:8443"}):
                self.assertEqual(worker.Desk.load().site, "https://localhost:8443")
            for name in ("worker", "mail_key", "mail_password"):
                path = Path(self.socket) / name
                kept = path.read_text()
                path.write_text("short")
                with self.subTest(name), self.assertRaisesRegex(ValueError, name):
                    worker.Desk.load()
                path.write_text(kept)
        process = self.process(MAIL_FROM="x\r\ny")
        out, _ = process.communicate(timeout=20)
        names = [json.loads(line)["event"] for line in out.splitlines()]
        self.assertEqual((process.returncode, names), (1, ["failed"]))

    # --- What the database lets it do

    def test_it_can_read_no_account_and_no_profile(self) -> None:
        mail, _ = self.waiting()
        for sql in (
            "SELECT email FROM tuvi.accounts",
            "SELECT encrypted_data FROM tuvi.profiles",
            "INSERT INTO tuvi.mails(owner_id,report_id,encrypted_to)"
            " SELECT owner_id,report_id,encrypted_to FROM tuvi.mails",
            "UPDATE tuvi.mails SET report_id=report_id",
            "UPDATE tuvi.mails SET owner_id=owner_id",
            "DELETE FROM tuvi.mails",
        ):
            with self.subTest(sql), self.assertRaises(InsufficientPrivilege):
                self.worker.execute(sql)
        self.assertEqual(self.row(mail), ("queued", None, 0))

    def test_the_letter_names_the_days_a_file_stays(self) -> None:
        report = self.report()
        self.worker.execute(
            "INSERT INTO tuvi.report_files(report_id,encrypted_file,encrypted_units,sha256,bytes,"
            "pages) VALUES (%s,'x','x',sha256('x'),1,1)",
            (report,),
        )
        days = self.one("SELECT round(extract(epoch FROM expires_at-built_at)/86400)"
                        " FROM tuvi.report_files")  # fmt: skip
        self.assertEqual(int(days), DAYS)
