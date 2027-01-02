"""FR-66, FR-68. The worker of reports against real PostgreSQL, with made-up people and articles of
the simulated model, written by the real worker of readings."""

import json
import os
import signal
import subprocess
import sys
import time
from base64 import b64decode
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from threading import Event
from typing import Any
from unittest.mock import patch
from uuid import UUID

from apps.worker import readings, reports
from apps.worker.reports import ATTEMPTS, FAULTS, LATEST, SOON, TRIES, WAITS, Hand
from src.adapters import typeset as adapter
from src.adapters.writers import MODELS
from src.application.reading import compose, reading_key, sealed
from src.application.report import report_key
from src.application.report_bat_tu import four_pillars
from src.application.report_templates import BOTH_FIRST as BOTH
from tests.unit.test_report_pages import LIBRARY, NAME, frozen, written
from tests.unit.test_reports_db import ReportCase

ROOT = Path(__file__).resolve().parents[2]
KEY = "ab" * 32
FOUR = ["menh", "phuc_duc", "quan_loc", "phu_the"]
FAULTY = ("failed_check", "refused", "cut")


class WorkerTest(ReportCase):
    # One class, one server: starting PostgreSQL takes longer than all of these.

    def setUp(self) -> None:
        super().setUp()
        self.db.execute("TRUNCATE tuvi.kb_expert_reviews")
        self.db.execute("UPDATE tuvi.ai_settings SET monthly_budget_cents=1000")
        self.order(self.owner, "mot_phan", self.chart, ["phu_the"], total_xu=15, pay="xu")
        self.hand = Hand(self.worker, report_key(KEY), reading_key(KEY), pause=0)
        self.events: list[str] = []
        self.enterContext(
            patch.object(reports, "event", lambda service, name: self.events.append(name))
        )

    # --- What the API and the worker of readings do

    def asked(self, section: str, state: str = "ready", reason: str | None = None) -> UUID:
        """A reading with its real pack, and its article when it is ready."""
        facts, key = frozen().chart, reading_key(KEY)
        pack = compose(facts, section, "thu-1", LIBRARY)
        assert pack is not None
        article = None
        if state == "ready":
            article = json.dumps(written(facts, section).article, ensure_ascii=False)
        ident: UUID = self.one(
            """
            INSERT INTO tuvi.readings(owner_id,profile_id,request_key,palace,fingerprint,
                knowledge_version,model,reader,simulated,prompt,max_tokens,timeout_seconds,
                encrypted_pack,reserved,state,reason,finished_at,encrypted_article,batch)
            VALUES (%s,%s,gen_random_uuid(),%s,repeat('a',64),'thu-1','gia-lap','gia-lap',true,
                'cung-2',9000,30,tuvi.profile_encrypt(%s,%s),0,%s,%s,
                CASE WHEN %s THEN clock_timestamp() END,tuvi.profile_encrypt(%s,%s),true)
            RETURNING id
            """,
            self.owner, self.chart, section, sealed(pack), key, state, reason,
            state in ("ready", "needs_review", "canceled"), article, key,
        )  # fmt: skip
        return ident

    def started(
        self,
        states: dict[str, str] | None = None,
        mark: str = "a",
        name: str = NAME,
        both: bool = False,
    ) -> UUID:
        """states: of each section, or the reason it ended without an article."""
        states = states or dict.fromkeys(FOUR, "ready")
        whole = frozen(name=name, opened=list(states))
        if both:
            four = four_pillars(whole.chart["birth"]["input"], 2027)
            whole = whole._replace(template=BOTH, bat_tu=four)
        row = self.api.execute(
            """
            INSERT INTO tuvi.reports(owner_id,profile_id,mark,year,template,encrypted_content)
            VALUES (%s,%s,%s,2027,%s,tuvi.profile_encrypt(%s,%s)) RETURNING id
            """,
            (self.owner, self.chart, mark * 64, whole.template, whole.sealed(), report_key(KEY)),
        ).fetchone()
        assert row
        ident: UUID = row[0]
        for place, section in enumerate(whole.articles(), 1):
            state = states[section]
            reading = (
                self.asked(section, state)
                if state in ("ready", "queued", "running")
                else self.asked(section, "needs_review" if state in FAULTY else "canceled", state)
            )
            self.api.execute(
                "INSERT INTO tuvi.report_parts(report_id,section,place,reading_id)"
                " VALUES (%s,%s,%s,%s)",
                (ident, section, place, reading),
            )
        return ident

    def write(self, times: int = 99) -> list[str]:
        """The worker of readings, for so many jobs."""
        hand = readings.Hand(self.worker, reading_key(KEY), MODELS, pause=0)
        states: list[str] = []
        while len(states) < times and (state := readings.step(hand)):
            states.append(state)
        return states

    # --- What this worker does

    def step(self) -> str | None:
        return reports.step(self.hand)

    def due(self, report: UUID) -> None:
        self.db.execute("UPDATE tuvi.reports SET next_at=clock_timestamp() WHERE id=%s", (report,))

    def state(self, report: UUID) -> tuple[str, str | None]:
        state, reason = self.one("SELECT state, reason FROM tuvi.reports WHERE id=%s", report)
        return state, reason

    def files(self) -> int:
        return int(self.one("SELECT count(*) FROM tuvi.report_files"))

    def rows(self) -> tuple[int, int, int]:
        """Readings, calls to a model and what they cost."""
        return (
            self.one("SELECT count(*) FROM tuvi.readings"),
            *self.one("SELECT count(*), coalesce(sum(cost),0)::bigint FROM tuvi.llm_calls"),
        )

    def waits(self, report: UUID) -> float:
        return float(
            self.one(
                "SELECT extract(epoch FROM next_at-clock_timestamp()) FROM tuvi.reports"
                " WHERE id=%s",
                report,
            )
        )

    def older(self, minutes: float, section: str = "menh") -> None:
        self.db.execute("ALTER TABLE tuvi.readings DISABLE TRIGGER frozen")
        self.db.execute(
            "UPDATE tuvi.readings SET finished_at=finished_at-%s WHERE palace=%s"
            " AND finished_at IS NOT NULL",
            (timedelta(minutes=minutes), section),
        )
        self.db.execute("ALTER TABLE tuvi.readings ENABLE TRIGGER frozen")

    def withdraw(self, unit: str) -> None:
        self.db.execute(
            "INSERT INTO tuvi.kb_expert_reviews(unit_id,verdict,reviewer,reference,reviewed_on)"
            " VALUES (%s,'rejected','Người đọc thử','Sách giả, trang 3','2027-01-01')",
            (unit,),
        )

    def opened(self, report: UUID) -> tuple[bytes, list[str]]:
        file, units = self.one(
            "SELECT tuvi.profile_decrypt(encrypted_file,%s),"
            " tuvi.profile_decrypt(encrypted_units,%s) FROM tuvi.report_files WHERE report_id=%s",
            report_key(KEY), report_key(KEY), report,
        )  # fmt: skip
        return b64decode(file), json.loads(units)

    def during(self, change: Callable[[], None]) -> Any:
        """Something happens while the file is being made."""

        def slow(*args: Any) -> adapter.File:
            done = adapter.typeset(*args)
            change()
            return done

        return patch.object(reports, "typeset", slow)

    # --- From the first look to the file

    def test_a_report_with_all_its_articles(self) -> None:
        report = self.started()
        mail, before = self.mail(report), self.rows()
        self.assertEqual(self.step(), "ready")
        self.assertEqual(self.state(report), ("ready", None))
        made, units = self.opened(report)
        digest, size, count = self.one("SELECT sha256, bytes, pages FROM tuvi.report_files")
        self.assertTrue(made.startswith(b"%PDF-"))
        self.assertEqual((sha256(made).digest(), len(made)), (digest, size))
        self.assertGreater(count, 10)
        self.assertEqual(units, sorted(set(units)))
        self.assertGreater(len(units), 5)
        self.assertEqual(self.one("SELECT state FROM tuvi.mails WHERE id=%s", mail), "queued")
        self.assertEqual(self.rows(), before)
        self.assertIsNone(self.step())
        # Nothing private is in the clear.
        row = self.one(
            "SELECT encrypted_file::text || encrypted_units::text FROM tuvi.report_files"
        )
        self.assertNotIn(b"%PDF".hex(), row)
        self.assertNotIn(units[0].encode().hex(), row)

    def test_a_report_of_both_systems(self) -> None:
        report = self.started(both=True)
        self.assertEqual(self.step(), "ready")
        made, _ = self.opened(report)
        self.assertTrue(made.startswith(b"%PDF-"))

    def test_a_worker_stopped_at_section_four_goes_on_from_there(self) -> None:
        report = self.started(dict.fromkeys(FOUR, "queued"))
        self.assertEqual(self.write(3), ["ready"] * 3)
        self.assertEqual(self.step(), "waiting")
        self.assertLessEqual(self.waits(report), SOON)
        first = dict(
            self.db.execute("SELECT palace, id FROM tuvi.readings WHERE state='ready'").fetchall()
        )
        spent = self.rows()
        # The process ends here. Another one, with a connection of its own, takes over.
        self.worker.close()
        self.worker = self.enterContext(self.connect("tuvi_worker"))
        self.hand = replace(self.hand, db=self.worker)
        self.due(report)
        self.assertEqual(self.step(), "waiting")
        self.assertEqual(self.rows(), spent)
        self.assertEqual(self.write(), ["ready"])
        whole = self.rows()
        # One article took two calls: one to write it and one to read it again.
        self.assertEqual((whole[0], whole[1] - spent[1]), (spent[0], 2))
        self.due(report)
        self.assertEqual(self.step(), "ready")
        self.assertEqual(self.rows(), whole)
        for section, ident in first.items():
            self.assertEqual(self.part(report, section), (ident, 1, "ready"))

    def test_a_worker_killed_while_building(self) -> None:
        report = self.started()
        with patch.object(reports, "typeset", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.step()
        self.assertEqual(self.state(report), ("building", None))
        # Nobody else takes it while the lease runs.
        self.assertIsNone(self.step())
        self.assertEqual(self.files(), 0)
        self.db.execute("UPDATE tuvi.reports SET lease_until=clock_timestamp()")
        self.assertEqual(self.step(), "ready")
        self.assertEqual(self.files(), 1)

    def test_a_worker_that_comes_too_late_writes_nothing(self) -> None:
        report = self.started()
        mail = self.mail(report)
        other = Hand(self.enterContext(self.connect("tuvi_worker")), self.hand.key,
                     self.hand.reading_key)  # fmt: skip
        said: list[str | None] = []

        def overtaken() -> None:
            if not said:
                said.append("")
                self.db.execute("UPDATE tuvi.reports SET lease_until=clock_timestamp()")
                said[0] = reports.step(other)

        with self.during(overtaken):
            self.assertEqual(self.step(), "lost")
        self.assertEqual(said, ["ready"])
        self.assertEqual((self.files(), self.state(report)), (1, ("ready", None)))
        self.assertEqual(self.one("SELECT state FROM tuvi.mails WHERE id=%s", mail), "queued")
        # Nor does one whose lease went to somebody who has not finished.
        report = self.started(mark="b")

        def taken() -> None:
            self.db.execute(
                "UPDATE tuvi.reports SET lease_token=gen_random_uuid() WHERE id=%s", (report,)
            )

        with self.during(taken):
            self.assertEqual(self.step(), "lost")
        self.assertEqual((self.files(), self.state(report)), (1, ("building", None)))
        # A failure of the late one changes nothing either.
        self.db.execute(
            "UPDATE tuvi.reports SET lease_until=clock_timestamp() WHERE state='building'"
        )

        def broken() -> None:
            taken()
            raise adapter.Unfit("typst")

        with self.during(broken):
            self.assertEqual(self.step(), "lost")
        self.assertEqual(self.state(report), ("building", None))

    def test_two_workers_take_two_reports(self) -> None:
        reports_ = {self.started(), self.started(mark="b")}
        other = replace(self.hand, db=self.enterContext(self.connect("tuvi_worker")))
        said: list[str | None] = []

        def meanwhile() -> None:
            if not said:
                said.append("")
                said[0] = reports.step(other)

        with self.during(meanwhile):
            self.assertEqual(self.step(), "ready")
        self.assertEqual(said, ["ready"])
        self.assertEqual({self.state(one)[0] for one in reports_}, {"ready"})

    # --- Articles that did not come

    def test_an_article_at_fault_is_asked_for_twice_in_all(self) -> None:
        for reason in FAULTY:
            with self.subTest(reason):
                self.db.execute("DELETE FROM tuvi.reports")
                self.db.execute("DELETE FROM tuvi.readings")
                report = self.started({"menh": reason})
                self.assertEqual(self.step(), "again_1")
                self.assertEqual(self.part(report)[1:], (2, "queued"))
                self.db.execute(
                    "UPDATE tuvi.readings SET state='needs_review', reason=%s,"
                    " finished_at=clock_timestamp() WHERE finished_at IS NULL",
                    (reason,),
                )
                self.due(report)
                self.assertEqual(self.step(), "failed_section")
                self.assertEqual(self.state(report), ("failed", "section"))
                self.assertEqual(self.part(report)[1], FAULTS)

    def test_going_on_gives_no_further_try_today(self) -> None:
        """Each of them costs money, and nobody pays for them."""
        report = self.started({"menh": "failed_check", "quan_loc": "ready"})
        self.assertEqual(self.step(), "again_1")
        self.db.execute(
            "UPDATE tuvi.readings SET state='needs_review', reason='failed_check',"
            " finished_at=clock_timestamp() WHERE finished_at IS NULL"
        )
        self.due(report)
        self.assertEqual(self.step(), "failed_section")
        for mark in "bcd":
            # Pressed again, and the same for another year.
            self.db.execute(
                "UPDATE tuvi.reports SET state='writing', reason=NULL, finished_at=NULL,"
                " began_at=clock_timestamp(), next_at=clock_timestamp() WHERE id=%s",
                (report,),
            )
            self.assertEqual(self.step(), "failed_section")
            other = self.started({"quan_loc": "ready"}, mark)
            self.db.execute(
                "INSERT INTO tuvi.report_parts(report_id,section,place,reading_id) SELECT %s,"
                "section,9,reading_id FROM tuvi.report_parts WHERE report_id=%s AND section='menh'",
                (other, report),
            )
            self.assertEqual(self.step(), "failed_section")
        self.db.execute("DELETE FROM tuvi.reports WHERE id<>%s", (report,))
        # Only the finished articles that started() puts there.
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.readings WHERE palace='menh'"), 2)
        # Tomorrow it may be tried once more.
        self.older(24 * 60 + 1)
        self.db.execute(
            "UPDATE tuvi.reports SET state='writing', reason=NULL, finished_at=NULL,"
            " began_at=clock_timestamp(), next_at=clock_timestamp() WHERE id=%s",
            (report,),
        )
        self.assertEqual(self.step(), "again_1")

    def test_bad_luck_is_waited_out_longer_and_longer(self) -> None:
        report = self.started({"menh": "unavailable"})
        for tries, minutes in enumerate(WAITS, 1):
            self.assertEqual(self.part(report)[1], tries)
            self.older(minutes - 0.5)
            self.due(report)
            self.assertEqual(self.step(), "waiting", tries)
            self.assertAlmostEqual(self.waits(report), 30, delta=2)
            self.older(0.5)
            self.due(report)
            self.assertEqual(self.step(), "again_1")
            self.db.execute(
                "UPDATE tuvi.readings SET state='canceled', reason='budget',"
                " finished_at=clock_timestamp() WHERE finished_at IS NULL"
            )
            self.due(report)
        self.assertEqual(self.part(report)[1], TRIES)
        self.assertEqual(self.step(), "failed_section")
        # Long rests are looked at now and then, in case the consent goes meanwhile.
        report = self.started({"menh": "overdue"}, mark="b")
        self.db.execute("UPDATE tuvi.report_parts SET tries=7 WHERE report_id=%s", (report,))
        self.assertEqual(self.step(), "waiting")
        self.assertLessEqual(self.waits(report), LATEST)

    def test_bad_luck_before_does_not_count_as_a_fault(self) -> None:
        report = self.started({"menh": "failed_check"})
        self.db.execute("UPDATE tuvi.report_parts SET tries=4")
        self.assertEqual(self.step(), "again_1")
        self.assertEqual(self.part(report)[1:], (5, "queued"))

    def test_one_that_waits_does_not_hold_up_the_others(self) -> None:
        report = self.started(
            {"menh": "unavailable", "phuc_duc": "failed_check", "quan_loc": "queued"}
        )
        self.assertEqual(self.step(), "again_1")
        self.assertEqual(self.part(report)[1:], (1, "canceled"))
        self.assertEqual(self.part(report, "phuc_duc")[1:], (2, "queued"))
        self.assertLessEqual(self.waits(report), SOON)
        self.assertEqual(self.write(), ["ready", "ready"])
        self.older(1)
        self.due(report)
        self.assertEqual(self.step(), "again_1")
        self.write()
        self.due(report)
        self.assertEqual(self.step(), "ready")

    def test_a_lost_section_waits_for_those_being_written(self) -> None:
        report = self.started({"menh": "source_revoked", "phuc_duc": "queued"})
        before = self.rows()
        self.assertEqual(self.step(), "waiting")
        self.assertEqual(self.state(report), ("writing", None))
        self.write()
        self.due(report)
        self.assertEqual(self.step(), "failed_section")
        self.assertEqual(self.state(report), ("failed", "section"))
        # A copy of it would only be stopped again.
        self.assertEqual((self.rows()[0], self.part(report)[1]), (before[0], 1))
        self.assertEqual(self.part(report, "phuc_duc")[2], "ready")
        self.assertEqual(self.files(), 0)

    def test_while_the_ai_is_off_nothing_is_lost(self) -> None:
        report = self.started({"menh": "failed_check", "phuc_duc": "ready"})
        self.db.execute("UPDATE tuvi.ai_settings SET reading_enabled=false")
        before = self.rows()
        for _ in range(12):
            self.due(report)
            self.assertEqual(self.step(), "waiting")
        self.assertEqual(self.part(report)[1:], (1, "needs_review"))
        self.assertEqual((self.rows(), self.state(report)), (before, ("writing", None)))
        self.assertGreater(self.waits(report), SOON)
        self.db.execute("UPDATE tuvi.ai_settings SET reading_enabled=true")
        self.due(report)
        self.assertEqual(self.step(), "again_1")

    def test_with_every_article_there_the_ai_may_be_off(self) -> None:
        self.db.execute("UPDATE tuvi.ai_settings SET reading_enabled=false")
        self.started()
        self.assertEqual(self.step(), "ready")

    # --- Rights that end

    def stopped(self, report: UUID, mail: UUID, why: str) -> None:
        self.assertEqual((self.state(report), self.files()), (("canceled", why), 0))
        self.assertEqual(
            self.one("SELECT state, why, encrypted_to FROM tuvi.mails WHERE id=%s", mail),
            ("canceled", "gone", None),
        )

    def test_consent_withdrawn_before_and_while_building(self) -> None:
        for building in (False, True):
            with self.subTest(building=building):
                self.agree(True)
                self.db.execute("DELETE FROM tuvi.reports")
                report = self.started()
                mail = self.mail(report)
                if building:
                    with self.during(lambda: self.agree(False)):
                        self.assertEqual(self.step(), "canceled")
                else:
                    self.agree(False)
                    self.assertEqual(self.step(), "canceled")
                self.stopped(report, mail, "consent")

    def test_a_section_returned_while_it_waits(self) -> None:
        report = self.started(dict.fromkeys(FOUR, "ready") | {"quan_loc": "unavailable"})
        mail = self.mail(report)
        self.assertEqual(self.step(), "waiting")
        self.assertIsNone(self.give_back(self.grant(self.bought, "quan_loc"), self.owner))
        self.due(report)
        self.assertEqual(self.step(), "canceled")
        self.stopped(report, mail, "returned")

    def test_a_section_returned_while_building(self) -> None:
        """The database lets nobody return what was written. Should it happen all the same: no file."""
        report = self.started()

        def returned() -> None:
            self.db.execute("ALTER TABLE tuvi.grants DISABLE TRIGGER USER")
            self.db.execute("UPDATE tuvi.grants SET returned_at=now() WHERE order_id=%s",
                            (self.bought,))  # fmt: skip
            self.db.execute("ALTER TABLE tuvi.grants ENABLE TRIGGER USER")

        with self.during(returned):
            self.assertEqual(self.step(), "canceled")
        self.assertEqual((self.state(report), self.files()), (("canceled", "returned"), 0))

    def test_a_profile_deleted_while_building(self) -> None:
        report = self.started()
        mail = self.mail(report)

        def asked() -> None:
            self.db.execute("UPDATE tuvi.profiles SET deleted_at=now() WHERE id=%s", (self.chart,))

        with self.during(asked):
            self.assertEqual(self.step(), "left")
        self.assertEqual((self.state(report), self.files()), (("writing", None), 0))
        self.assertGreater(self.waits(report), 3600)
        self.assertEqual(self.one("SELECT state FROM tuvi.mails WHERE id=%s", mail), "held")
        self.assertIsNone(self.step())
        # Nor when it was asked for before the first look.
        self.due(report)
        self.assertEqual(self.step(), "left")
        # Gone altogether while the file was being made.
        self.db.execute("UPDATE tuvi.profiles SET deleted_at=NULL WHERE id=%s", (self.chart,))
        self.due(report)

        def swept() -> None:
            self.db.execute("DELETE FROM tuvi.profiles WHERE id=%s", (self.chart,))

        with self.during(swept):
            self.assertEqual(self.step(), "lost")
        self.assertEqual((self.files(), self.one("SELECT count(*) FROM tuvi.reports")), (0, 0))

    def test_what_was_withdrawn_is_not_printed(self) -> None:
        self.started()
        self.assertEqual(self.step(), "ready")
        one = self.one("SELECT id FROM tuvi.reports")
        whole = self.opened(one)[1]
        article = written(frozen().chart, "menh")
        cited = article.article["claims"][0]["source_ids"][0]
        gone = next(row["unit"] for row in article.pack["statements"] if row["id"] == cited)
        self.assertIn(gone, whole)
        self.withdraw(gone)
        report = self.started(mark="b")
        self.assertEqual(self.step(), "ready")
        self.assertNotIn(gone, self.opened(report)[1])

    def test_a_statement_withdrawn_while_building(self) -> None:
        report = self.started()
        unit = next(
            row["id"] for part in frozen().overview["sections"] for row in part["statements"]
        )

        def once() -> None:
            if not self.one("SELECT count(*) FROM tuvi.kb_expert_reviews"):
                self.withdraw(unit)

        with self.during(once):
            self.assertEqual(self.step(), "retry")
            self.assertEqual((self.files(), self.events), (0, ["unfit_withdrawn"]))
            self.assertEqual(self.step(), "ready")
        self.assertNotIn(unit, self.opened(report)[1])

    # --- Files that are not right

    def test_three_failures_and_no_more(self) -> None:
        report = self.started()
        mail = self.mail(report)
        with patch.object(reports, "typeset", side_effect=adapter.Unfit("chapters")):
            said = [self.step() for _ in range(ATTEMPTS + 1)]
        self.assertEqual(said, ["retry", "retry", "failed_build", None])
        self.assertEqual(self.events, ["unfit_chapters"] * 3)
        self.assertEqual((self.state(report), self.files()), (("failed", "build"), 0))
        self.assertEqual(self.one("SELECT state FROM tuvi.mails WHERE id=%s", mail), "held")
        # Killed three times, it is given up as well.
        report = self.started(mark="b")
        self.db.execute(
            "UPDATE tuvi.reports SET state='building', attempt=3, lease_token=gen_random_uuid(),"
            " lease_until=clock_timestamp() WHERE id=%s",
            (report,),
        )
        self.assertEqual(self.step(), "failed_build")

    def test_a_chapter_that_is_missing(self) -> None:
        report = self.started()
        self.db.execute("DELETE FROM tuvi.report_parts WHERE section='quan_loc'")
        self.assertEqual([self.step() for _ in range(3)], ["retry", "retry", "failed_build"])
        self.assertEqual((self.state(report), self.files()), (("failed", "build"), 0))
        self.assertEqual(set(self.events), {"unfit_sections"})

    def test_a_file_that_changed_on_its_way_into_the_database(self) -> None:
        self.db.execute("""
            CREATE FUNCTION tuvi.qa_spoil() RETURNS trigger LANGUAGE plpgsql AS $$
            DECLARE secret text := current_setting('qa.key');
            BEGIN
                NEW.encrypted_file := tuvi.profile_encrypt(
                    overlay(tuvi.profile_decrypt(NEW.encrypted_file, secret) PLACING 'AAAA'
                        FROM 2001), secret);
                RETURN NEW;
            END $$;
            CREATE TRIGGER qa_spoil BEFORE INSERT ON tuvi.report_files FOR EACH ROW
                EXECUTE FUNCTION tuvi.qa_spoil()
        """)
        self.addCleanup(self.db.execute, "DROP FUNCTION tuvi.qa_spoil() CASCADE")
        self.worker.execute("SELECT set_config('qa.key',%s,false)", (report_key(KEY),))
        report = self.started()
        mail = self.mail(report)
        self.assertEqual(self.step(), "retry")
        self.assertEqual((self.files(), self.events), (0, ["unfit_damaged"]))
        self.assertEqual(self.state(report), ("writing", None))
        self.assertEqual(self.one("SELECT state FROM tuvi.mails WHERE id=%s", mail), "held")

    def test_a_wrong_key_or_an_unknown_template(self) -> None:
        self.started()
        good, self.hand = self.hand, replace(self.hand, key="cd" * 32)
        self.assertEqual(self.step(), "retry")
        self.hand = replace(good, reading_key="cd" * 32)
        self.assertEqual(self.step(), "retry")
        self.assertEqual((self.files(), self.events), (0, []))
        self.hand = good
        self.assertEqual(self.step(), "ready")
        report = self.started(mark="b")
        whole = frozen(opened=FOUR)._replace(template="bao-cao-0")
        self.db.execute(
            "UPDATE tuvi.reports SET encrypted_content=tuvi.profile_encrypt(%s,%s) WHERE id=%s",
            (whole.sealed(), good.key, report),
        )
        self.assertEqual(self.step(), "retry")

    def test_the_biggest_file_there_may_be(self) -> None:
        report = self.started()
        most = adapter.File(os.urandom(adapter.MOST_BYTES), 400)
        with patch.object(reports, "typeset", return_value=most):
            began = time.monotonic()
            self.assertEqual(self.step(), "ready")
            # No statement may take longer than five seconds.
            self.assertLess(time.monotonic() - began, 5)
        self.assertEqual(self.opened(report)[0], most.data)

    def test_a_name_full_of_code(self) -> None:
        self.started(name='#read("/etc/passwd") <b>$x$</b> 🌸 王')
        self.assertEqual(self.step(), "ready")

    # --- Housekeeping

    def test_old_files_go_and_can_be_made_again(self) -> None:
        old, new = self.started(), self.started(mark="b")
        self.assertEqual([self.step(), self.step()], ["ready", "ready"])
        made = self.opened(old)
        self.assertEqual(reports.tidy(self.worker), 0)
        ended = self.one("SELECT finished_at FROM tuvi.reports WHERE id=%s", old)
        self.db.execute(
            "UPDATE tuvi.report_files SET expires_at=clock_timestamp() WHERE report_id=%s", (old,)
        )
        self.assertEqual(reports.tidy(self.worker), 1)
        self.assertEqual((self.state(old), self.state(new)), (("expired", None), ("ready", None)))
        self.assertEqual(self.one("SELECT finished_at FROM tuvi.reports WHERE id=%s", old), ended)
        self.assertEqual(self.files(), 1)
        before = self.rows()
        self.api.execute(
            "UPDATE tuvi.reports SET state='writing', finished_at=NULL, began_at=clock_timestamp(),"
            " next_at=clock_timestamp() WHERE id=%s",
            (old,),
        )
        self.assertEqual(self.step(), "ready")
        # The same words make the same file, and no model was asked.
        self.assertEqual((self.opened(old), self.rows()), (made, before))

    # --- The process

    def environment(self) -> dict[str, str]:
        for name, value in (("report_key", report_key(KEY)), ("reading_key", reading_key(KEY))):
            (Path(self.socket) / name).write_text(value + "\n")
        return {
            "PATH": os.environ["PATH"],
            "APP_ENV": "test",
            "BUILD_SHA": "a" * 40,
            "DB_HOST": self.socket,
            "SECRETS_DIR": self.socket,
            "REPORT_ALIVE": str(Path(self.socket) / "alive"),
        }

    def process(self) -> subprocess.Popen[str]:
        process = subprocess.Popen(
            [sys.executable, "-m", "apps.worker.reports"],
            cwd=ROOT,
            env=self.environment(),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        self.addCleanup(process.kill)
        return process

    def until(self, sql: str, *values: Any) -> None:
        end = time.monotonic() + 30
        while not self.one(sql, *values):
            self.assertLess(time.monotonic(), end)
            time.sleep(0.05)

    def said(self, out: str) -> list[str]:
        for private in (NAME, "Cung", "menh", "quan_loc", "TVP", KEY, report_key(KEY)):
            self.assertNotIn(private, out)
        rows = [json.loads(line) for line in out.splitlines()]
        self.assertEqual({row["service"] for row in rows}, {"reports"})
        return [row["event"] for row in rows]

    def test_the_process_from_its_start_to_its_end(self) -> None:
        old = self.started({"phu_the": "ready"}, mark="b")
        self.assertEqual(self.step(), "ready")
        self.db.execute("UPDATE tuvi.report_files SET expires_at=clock_timestamp()")
        report = self.started({"menh": "failed_check", "phuc_duc": "queued"})
        # It dies without a word in the middle, and the next one goes on.
        first = self.process()
        self.until("SELECT count(*)=2 FROM tuvi.report_parts t JOIN tuvi.readings r"
                   " ON r.id=t.reading_id WHERE t.report_id=%s AND r.state='queued'",
                   report)  # fmt: skip
        first.kill()
        first.communicate(timeout=20)
        self.assertEqual(self.write(), ["ready", "ready"])
        rows = self.rows()
        second = self.process()
        self.until("SELECT state='ready' FROM tuvi.reports WHERE id=%s", report)
        second.send_signal(signal.SIGTERM)
        out, _ = second.communicate(timeout=20)
        self.assertEqual((second.returncode, self.said(out)), (0, ["started", "ready", "stopped"]))
        self.assertEqual(self.rows(), rows)
        self.assertEqual(self.state(old), ("expired", None))
        self.assertLess(time.time() - (Path(self.socket) / "alive").stat().st_mtime, 30)

    def test_it_starts_with_its_own_secrets_and_right_settings(self) -> None:
        good = self.environment()
        with patch.dict(os.environ, good, clear=True):
            desk = reports.Desk.load()
            self.assertEqual((desk.key, desk.reading_key), (report_key(KEY), reading_key(KEY)))
            for private in (desk.password, desk.key, desk.reading_key):
                self.assertNotIn(private, repr(desk))
                self.assertNotIn(private, repr(replace(self.hand, key=desk.key)))
            for name, wrong in (
                ("APP_ENV", "staging"),
                ("BUILD_SHA", "abc"),
                ("DB_HOST", "a b"),
            ):
                with patch.dict(os.environ, {name: wrong}), self.assertRaises(ValueError):
                    reports.Desk.load()
            (Path(self.socket) / "report_key").write_text("short")
            with self.assertRaises(ValueError):
                reports.Desk.load()

    def test_without_a_database_it_waits(self) -> None:
        with patch.dict(os.environ, self.environment(), clear=True):
            desk = replace(reports.Desk.load(), host="/tmp/nowhere")
        stop = Event()
        rests: list[float] = []

        def wait(seconds: float) -> None:
            rests.append(seconds)
            if len(rests) == 3:
                stop.set()

        with patch.object(stop, "wait", wait):
            reports.run(desk, stop)
        self.assertEqual((rests, self.events), ([2] * 3, ["unavailable"] * 3))
