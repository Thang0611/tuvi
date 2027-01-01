"""FR-65 to FR-69. What a report may do, asked of PostgreSQL itself, without the API or a worker."""

import subprocess
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.errors import CheckViolation, InsufficientPrivilege, UniqueViolation

from src.application.profiles import NOTICES
from tests.unit.test_shop_db import BOUGHT, ShopCase

NOTICE = NOTICES["ai_processing"]


class ReportCase(ShopCase):
    """People with a chart they bought whole, and a report the way the API would ask for it."""

    def setUp(self) -> None:
        super().setUp()
        self.worker = self.enterContext(self.connect("tuvi_worker"))
        self.db.execute("UPDATE tuvi.ai_settings SET reading_enabled=true")
        self.owner = self.person(xu=200)
        self.chart = self.profile(self.owner)
        self.agree(True)
        self.bought = self.whole(self.owner, self.chart, pay="xu")

    def agree(self, granted: bool, owner: UUID | None = None) -> None:
        self.db.execute(
            "INSERT INTO tuvi.profile_consents(owner_id,purpose,notice_version,granted)"
            " VALUES (%s,'ai_processing',%s,%s)",
            (owner or self.owner, NOTICE, granted),
        )

    def report(self, state: str = "ready", mark: str = "a", sections: list[str] = BOUGHT) -> UUID:
        """state: of each of its readings."""
        row = self.api.execute(
            """
            INSERT INTO tuvi.reports(owner_id,profile_id,mark,year,template,encrypted_content)
            VALUES (%s,%s,%s,2027,'mau-1','x') RETURNING id
            """,
            (self.owner, self.chart, mark * 64),
        ).fetchone()
        assert row is not None
        ident: UUID = row[0]
        for place, section in enumerate(sections, 1):
            self.api.execute(
                "INSERT INTO tuvi.report_parts(report_id,section,place,reading_id)"
                " VALUES (%s,%s,%s,%s)",
                (ident, section, place, self.reading(self.owner, self.chart, section, state)),
            )
        return ident

    def mail(self, report: UUID, state: str = "held") -> UUID:
        row = self.api.execute(
            "INSERT INTO tuvi.mails(owner_id,report_id,encrypted_to,state)"
            " VALUES (%s,%s,'x',%s) RETURNING id",
            (self.owner, report, state),
        ).fetchone()
        assert row is not None
        ident: UUID = row[0]
        return ident

    def allowed(self, report: UUID) -> Any:
        """Both roles get the same answer."""
        said = [
            db.execute("SELECT tuvi.report_allowed(%s,%s)", (report, NOTICE)).fetchone()
            for db in (self.api, self.worker)
        ]
        self.assertEqual(said[0], said[1])
        assert said[0] is not None
        return said[0][0]

    def again(self, report: UUID, part: str = "menh") -> Any:
        row = self.worker.execute(
            "SELECT tuvi.report_again(%s,%s,%s)", (report, part, NOTICE)
        ).fetchone()
        assert row is not None
        return row[0]

    def part(self, report: UUID, section: str = "menh") -> Any:
        return self.one(
            """
            SELECT t.reading_id, t.tries, r.state FROM tuvi.report_parts t
            JOIN tuvi.readings r ON r.id=t.reading_id WHERE t.report_id=%s AND t.section=%s
            """,
            report,
            section,
        )


class ReportTest(ReportCase):
    # One class, one server: starting PostgreSQL takes longer than all of these.

    def test_a_chart_bought_whole(self) -> None:
        self.assertIsNone(self.allowed(self.report()))

    def test_a_report_nobody_knows(self) -> None:
        self.assertEqual(self.allowed(uuid4()), "deleted")

    def test_a_deleted_profile(self) -> None:
        report = self.report()
        self.db.execute("UPDATE tuvi.profiles SET deleted_at=now() WHERE id=%s", (self.chart,))
        self.assertEqual(self.allowed(report), "deleted")
        self.db.execute("DELETE FROM tuvi.profiles WHERE id=%s", (self.chart,))
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.reports"), 0)
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.report_parts"), 0)

    def test_consent_counts_as_it_is_now(self) -> None:
        report = self.report()
        for granted, said in ((False, "consent"), (True, None)):
            self.agree(granted)
            self.assertEqual(self.allowed(report), said)

    def test_a_section_that_went_back(self) -> None:
        # The worker may not have got to this one, so nothing was delivered.
        report = self.report("canceled")
        self.assertIsNone(self.allowed(report))
        self.assertIsNone(self.give_back(self.grant(self.bought, "quan_loc"), self.owner))
        self.assertEqual(self.allowed(report), "returned")
        # A report of what is left.
        self.assertIsNone(self.allowed(self.report(mark="b", sections=["menh", "phuc_duc"])))

    def test_sections_bought_one_by_one(self) -> None:
        """Whether they are all of them is for the API to say, which knows the books."""
        self.chart = self.profile(self.owner)
        nothing = self.report("canceled", sections=["menh"])
        self.assertEqual(self.allowed(nothing), "returned")
        bought = [
            self.order(self.owner, "mot_phan", self.chart, [one], total_xu=15, pay="xu")
            for one in ("menh", "quan_loc")
        ]
        report = self.report("canceled", "b", sections=["menh", "quan_loc"])
        self.assertIsNone(self.allowed(report))
        self.assertIsNone(self.give_back(self.grant(bought[1], "quan_loc"), self.owner))
        self.assertEqual(self.allowed(report), "returned")

    def test_articles_nobody_paid_for_are_no_report(self) -> None:
        self.chart = self.profile(self.owner)
        self.assertEqual(self.allowed(self.report(sections=["menh"])), "returned")

    def test_an_article_from_before_the_shop_is_open_too(self) -> None:
        early = self.report(sections=[*BOUGHT, "tai_bach"])
        self.assertIsNone(self.allowed(early))
        never = self.report("canceled", "b", sections=["tu_tuc"])
        self.assertEqual(self.allowed(never), "returned")

    def test_a_failed_section_is_copied_once(self) -> None:
        report = self.report("canceled")
        first = self.part(report)[0]
        self.assertTrue(self.again(report))
        second = self.part(report)
        self.assertNotEqual(second[0], first)
        self.assertEqual(second[1:], (2, "queued"))
        self.assertEqual(
            self.one("SELECT batch, reserved FROM tuvi.readings WHERE id=%s", second[0]), (True, 0)
        )
        # It is on its way now.
        self.assertTrue(self.again(report))
        self.assertEqual(self.part(report), second)

    def test_a_section_that_is_there_is_never_written_again(self) -> None:
        report = self.report("ready")
        before = self.one("SELECT count(*) FROM tuvi.readings")
        self.assertTrue(self.again(report))
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.readings"), before)

    def test_what_its_reader_asked_for_meanwhile_is_taken(self) -> None:
        report = self.report("canceled")
        ready = self.reading(self.owner, self.chart, "menh", "ready")
        self.assertTrue(self.again(report))
        self.assertEqual(self.part(report), (ready, 2, "ready"))
        waiting = self.reading(self.owner, self.chart, "quan_loc", "queued")
        self.assertTrue(self.again(report, "quan_loc"))
        self.assertEqual(self.part(report, "quan_loc"), (waiting, 2, "queued"))

    def test_when_nothing_may_be_asked_for(self) -> None:
        report = self.report("canceled")
        self.assertFalse(self.again(report, "tat_ach"))
        self.assertFalse(self.again(uuid4()))
        self.db.execute("UPDATE tuvi.ai_settings SET reading_enabled=false")
        self.assertFalse(self.again(report))
        self.db.execute("UPDATE tuvi.ai_settings SET reading_enabled=true")
        self.agree(False)
        self.assertFalse(self.again(report))
        self.agree(True)
        self.db.execute(
            "UPDATE tuvi.reports SET state='canceled', reason='replaced', finished_at=now()"
        )
        self.assertFalse(self.again(report))
        self.assertEqual(self.part(report)[1:], (1, "canceled"))

    def test_an_article_of_a_report_waits_a_day(self) -> None:
        single, whole = (
            self.reading(self.owner, self.chart, palace, "queued")
            for palace in ("menh", "tai_bach")
        )
        self.db.execute("UPDATE tuvi.readings SET batch=true WHERE id=%s", (whole,))
        for age, ended in (("29 minutes", 0), ("31 minutes", 1), ("23 hours", 0), ("25 hours", 1)):
            self.db.execute(
                "UPDATE tuvi.readings SET created_at=now()-%s::interval WHERE finished_at IS NULL",
                (age,),
            )
            self.assertEqual(self.one("SELECT tuvi.end_waiting_readings()"), ended, age)
            states = [
                self.one("SELECT state FROM tuvi.readings WHERE id=%s", one)
                for one in (single, whole)
            ]
            self.assertEqual(states[1] == "canceled", age == "25 hours")

    def test_off_ends_it_at_once(self) -> None:
        report = self.report("canceled")
        self.assertTrue(self.again(report))
        self.db.execute("UPDATE tuvi.ai_settings SET reading_enabled=false")
        self.assertEqual(self.one("SELECT tuvi.end_waiting_readings()"), 1)

    def test_the_same_content_is_one_report(self) -> None:
        report = self.report()
        with self.assertRaises(UniqueViolation):
            self.report()
        self.db.execute(
            "UPDATE tuvi.reports SET state='canceled', reason='consent', finished_at=now()"
            " WHERE id=%s",
            (report,),
        )
        self.report()

    def test_every_report_has_its_own_code(self) -> None:
        self.report()
        self.report(mark="b")
        codes = [row[0] for row in self.db.execute("SELECT code FROM tuvi.reports")]
        self.assertEqual(len(set(codes)), 2)
        for code in codes:
            self.assertRegex(code, "^TVP[2-9A-HJ-NP-Z]{8}$")

    def test_states_that_make_no_sense(self) -> None:
        self.report()
        for change in (
            "state='failed', finished_at=now()",
            "state='ready'",
            "state='writing', finished_at=now()",
            "state='building'",
            "state='ready', reason='build', finished_at=now()",
        ):
            with self.subTest(change), self.assertRaises(CheckViolation):
                self.db.execute(f"UPDATE tuvi.reports SET {change}")

    def test_one_mail_at_a_time_and_no_address_after_it(self) -> None:
        report = self.report()
        mail = self.mail(report)
        with self.assertRaises(UniqueViolation):
            self.mail(report, "queued")
        with self.assertRaises(CheckViolation):
            self.worker.execute(
                "UPDATE tuvi.mails SET state='sent', finished_at=now() WHERE id=%s", (mail,)
            )
        self.worker.execute(
            "UPDATE tuvi.mails SET state='sent', finished_at=now(), encrypted_to=NULL WHERE id=%s",
            (mail,),
        )
        self.mail(report, "queued")

    def test_who_may_do_what(self) -> None:
        report = self.report()
        file = (
            "INSERT INTO tuvi.report_files(report_id,encrypted_file,encrypted_units,sha256,bytes,"
            "pages) VALUES (%s,'x','x',sha256('x'),1,1)"
        )
        refused: tuple[tuple[psycopg.Connection[Any], str], ...] = (
            # Only a worker makes files.
            (self.api, file),
            (self.api, "UPDATE tuvi.reports SET encrypted_content='y' WHERE id=%s"),
            (self.api, "DELETE FROM tuvi.reports WHERE id=%s"),
            (self.api, "SELECT tuvi.report_again(%s,'menh','x')"),
            # A worker changes neither what a report says nor whose it is.
            (self.worker, "UPDATE tuvi.reports SET encrypted_content='y' WHERE id=%s"),
            (self.worker, "UPDATE tuvi.reports SET mark=repeat('b',64) WHERE id=%s"),
            (self.worker, "UPDATE tuvi.report_parts SET reading_id=reading_id WHERE report_id=%s"),
            (self.worker, "UPDATE tuvi.report_files SET sha256=sha256 WHERE report_id=%s"),
            (self.worker, "SELECT email FROM tuvi.accounts WHERE id=%s"),
        )
        for db, sql in refused:
            with self.subTest(sql), self.assertRaises(InsufficientPrivilege):
                db.execute(sql, (report,))
        self.worker.execute(file, (report,))
        self.api.execute("DELETE FROM tuvi.report_files WHERE report_id=%s", (report,))

    def test_old_mail_is_not_sent_again(self) -> None:
        held, queued, sending = (self.mail(self.report(mark=mark)) for mark in "abc")
        self.db.execute("UPDATE tuvi.mails SET state='queued' WHERE id=%s", (queued,))
        self.db.execute(
            "UPDATE tuvi.mails SET state='sending', lease_token=gen_random_uuid(),"
            " lease_until=now() WHERE id=%s",
            (sending,),
        )
        self.db.execute(
            "CREATE TEMP TABLE deletion_journal(id uuid, owner_id uuid, requested_at timestamptz)"
        )
        self.db.execute("SELECT * FROM tuvi.close_restore()")
        states = dict(self.db.execute("SELECT id, state FROM tuvi.mails").fetchall())
        self.assertEqual(states, {held: "held", queued: "canceled", sending: "canceled"})
        # And the rest of it still happens.
        self.assertEqual(self.one("SELECT mode FROM tuvi.shop_settings"), "paused")
        self.assertFalse(self.one("SELECT reading_enabled FROM tuvi.ai_settings"))
        self.db.execute("DROP TABLE pg_temp.deletion_journal")

    def test_a_downgrade_does_not_drop_reports(self) -> None:
        report = self.report()
        with self.assertRaises(subprocess.CalledProcessError):
            self.migrate("downgrade", "0014_shop")
        self.assertIsNone(self.allowed(report))
        self.db.execute("TRUNCATE tuvi.accounts CASCADE")
        self.migrate("downgrade", "0014_shop")
        self.migrate("upgrade", "head")
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.reports"), 0)
