"""FR-65 to FR-69. Asking for a report, following it and fetching it, through the API.

The worker of reports has its own tests. Here its part is played by SQL with its rights.
"""

import base64
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from apps.api.main import create_app
from apps.api.readings import evidence
from src.application.report import PRODUCT, Content, ReportError, mail_key, report_key
from tests.unit.test_profiles_db import AUTH, PASSWORD, PROFILES
from tests.unit.test_readings_db import PALACE, checked
from tests.unit.test_shop_api import SaleCase

REPORTS = "/v1/reports"
PDF = b"%PDF-1.7 made up %%EOF"
STRANGE = "00000000-0000-4000-8000-00000000dead"


class ReportCase(SaleCase):
    """Customers who bought a chart whole."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.env |= {"REPORTS_ENABLED": "1", "MAIL_ENABLED": "1"}

    def setUp(self) -> None:
        super().setUp()
        self.admin.execute("TRUNCATE tuvi.reports CASCADE")
        profile_key = (Path(self.socket) / "profile_key").read_text().strip()
        self.key, self.mail = report_key(profile_key), mail_key(profile_key)

    def owner(self) -> tuple[TestClient, str]:
        client, profile = self.customer()
        self.topped_up(client)
        self.buy(client, profile=profile, pay="xu")
        return client, profile

    def shelf(self, client: TestClient, profile: str) -> Any:
        reply = client.get(f"{PROFILES}/{profile}/reports")
        self.assertEqual(reply.status_code, 200, reply.text)
        return checked(reply, PROFILES + "/{id}/reports", "get")

    def make(self, client: TestClient, profile: Any, status: int = 202, year: Any = 2027) -> Any:
        reply = client.post(REPORTS, headers=AUTH, json={"profile_id": profile, "year": year})
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, REPORTS, "post")

    def look(self, client: TestClient, ident: str, status: int = 200) -> Any:
        reply = client.get(f"{REPORTS}/{ident}")
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, REPORTS + "/{id}", "get")

    def push(self, client: TestClient, ident: str, what: str = "resume", status: int = 200) -> Any:
        reply = client.post(f"{REPORTS}/{ident}/{what}", headers=AUTH, json={})
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, REPORTS + "/{id}/" + what, "post")

    def fetch(self, client: TestClient, ident: str, status: int = 200) -> Any:
        reply = client.get(f"{REPORTS}/{ident}/download")
        self.assertEqual(reply.status_code, status, reply.text)
        self.assertEqual(reply.headers["cache-control"], "no-store")
        return reply if status == 200 else checked(reply, REPORTS + "/{id}/download", "get")

    def put(self, sql: str, *values: Any) -> None:
        self.admin.execute(sql, values)

    def one(self, sql: str, *values: Any) -> Any:
        row = self.admin.execute(sql, values).fetchone()
        assert row is not None
        return row[0]

    def build(self, ident: str, data: bytes = PDF, units: list[str] | None = None) -> None:
        """What the worker leaves behind."""
        with self.connect("tuvi_worker") as db, db.transaction():
            db.execute(
                """
                INSERT INTO tuvi.report_files(report_id,encrypted_file,encrypted_units,sha256,
                    bytes,pages) VALUES (%s,tuvi.profile_encrypt(%s,%s),
                    tuvi.profile_encrypt(%s,%s),%s,%s,7)
                """,
                (
                    ident,
                    base64.b64encode(data).decode(),
                    self.key,
                    json.dumps(units or []),
                    self.key,
                    sha256(data).digest(),
                    len(data),
                ),
            )
            db.execute(
                "UPDATE tuvi.reports SET state='ready', finished_at=now() WHERE id=%s", (ident,)
            )
            db.execute(
                "UPDATE tuvi.mails SET state='queued' WHERE report_id=%s AND state='held'",
                (ident,),
            )

    def give_up(self, ident: str, reason: str = "section") -> None:
        self.put(
            "UPDATE tuvi.reports SET state='failed', reason=%s, finished_at=now() WHERE id=%s",
            reason,
            ident,
        )

    def arrived(self, ident: str) -> None:
        self.put(
            "UPDATE tuvi.mails SET state='sent', encrypted_to=NULL, finished_at=now()"
            " WHERE report_id=%s AND finished_at IS NULL",
            ident,
        )


class ReportTest(ReportCase):
    def test_the_price_list_names_it_only_where_it_is_made(self) -> None:
        for on in ("1", "0"):
            env = {"REPORTS_ENABLED": on, "MAIL_ENABLED": on}
            with patch.dict(os.environ, env), TestClient(create_app()) as client:
                listed = client.get("/v1/products").json()["products"]
            named = [one["id"] for one in listed if "PDF" in one["summary"]]
            self.assertEqual(named, [PRODUCT, "mot_phan"] if on == "1" else [])

    def test_from_the_contents_to_the_file(self) -> None:
        client, profile = self.owner()
        board = self.shelf(client, profile)
        self.assertEqual((board["available"], board["consent"], board["state"]), (True, True, "on"))
        kinds = {one["id"]: one["kind"] for one in board["sections"]}
        self.assertEqual(kinds["tat_ach"], "silent")
        articles = [one for one, kind in kinds.items() if kind == "article"]
        self.assertGreater(len(articles), 1)
        self.assertIn("thin", kinds.values())
        self.assertFalse(any(one["written"] for one in board["sections"]))
        # One of them was read before. It is not written again.
        early = self.ask(client, profile)["id"]
        self.work()
        money = self.wallet(client)["balance"]
        report = self.make(client, profile)
        self.assertEqual((report["state"], report["done"], report["total"]),
                         ("writing", 1, len(articles)))  # fmt: skip
        states = {one["id"]: one["state"] for one in report["sections"] if one["state"]}
        self.assertEqual(states, {one: "done" if one == PALACE else "waiting" for one in articles})
        self.assertEqual(report["profile"], {"id": profile, "name": "QA_PRIVATE_NAME"})
        self.assertEqual(report["mail"], {"state": "held", "at": None, "resends_left": 3})
        self.assertEqual(self.fetch(client, report["id"], 409)["code"], "REPORT_NOT_READY")
        self.work()
        whole = self.look(client, report["id"])
        self.assertEqual((whole["state"], whole["done"]), ("checking", len(articles)))
        self.build(report["id"])
        ready = self.look(client, report["id"])
        self.assertEqual((ready["state"], ready["file"]["pages"]), ("ready", 7))
        self.assertEqual(ready["mail"]["state"], "sending")
        for _ in range(2):
            file = self.fetch(client, report["id"])
            self.assertEqual(file.content, PDF)
        self.assertEqual(file.headers["content-type"], "application/pdf")
        self.assertEqual(
            file.headers["content-disposition"],
            f'attachment; filename="bao-cao-{report["code"]}.pdf"',
        )
        # Asked for again it is the same one: no order, no article, no xu.
        self.assertEqual(self.make(client, profile, 200)["id"], report["id"])
        self.assertEqual(self.count("reports"), 1)
        self.assertEqual(self.count("readings"), len(articles))
        self.assertEqual(self.wallet(client)["balance"], money)
        self.assertEqual(self.read(client, early)["state"], "ready")
        self.assertEqual([one["id"] for one in self.shelf(client, profile)["items"]], [ready["id"]])
        impact = client.get(f"{PROFILES}/{profile}/impact").json()
        self.assertEqual(impact["pdfs"], 1)

    def test_what_is_frozen(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        opened = Content.opened(
            self.one(
                "SELECT tuvi.profile_decrypt(encrypted_content,%s) FROM tuvi.reports", self.key
            )
        )
        self.assertEqual((opened.name, opened.period["year"]), ("QA_PRIVATE_NAME", 2027))
        self.assertEqual(opened.articles(), [
            one["id"] for one in report["sections"] if one["kind"] == "article"
        ])  # fmt: skip
        self.assertEqual(
            self.one("SELECT tuvi.profile_decrypt(encrypted_to,%s) FROM tuvi.mails", self.mail),
            self.one("SELECT email FROM tuvi.accounts a JOIN tuvi.reports r ON r.owner_id=a.id"),
        )
        # A new name, a new report. The one that was not finished makes room, and keeps its words.
        client.patch(f"{PROFILES}/{profile}", headers=AUTH, json={"name": "Tên mới"})
        second = self.make(client, profile)
        self.assertNotEqual(second["id"], report["id"])
        first = self.look(client, report["id"])
        self.assertEqual((first["state"], first["reason"]), ("stopped", "replaced"))
        self.assertEqual(first["profile"]["name"], "QA_PRIVATE_NAME")
        self.assertEqual(self.push(client, report["id"], status=409)["code"], "REPORT_GONE")
        self.assertEqual(self.count("readings"), report["total"])
        # Another year is another file, from the same articles.
        self.make(client, profile, year=2028)
        self.assertEqual(self.look(client, second["id"])["state"], "waiting")
        self.assertEqual(self.count("readings"), report["total"])

    def test_the_templates_are_for_everybody(self) -> None:
        with TestClient(create_app()) as client:
            reply = client.get("/v1/report-templates")
            listed = checked(reply, "/v1/report-templates", "get")["templates"]
            self.assertEqual([one["id"] for one in listed], ["bao-cao-2", "song-he-2"])
            self.assertEqual(client.get("/v1/report-templates?x=1").status_code, 422)
        with patch.dict(os.environ, {"REPORTS_ENABLED": "0", "MAIL_ENABLED": "0"}):
            with TestClient(create_app()) as client:
                self.assertEqual(client.get("/v1/report-templates").status_code, 404)

    def asked(self, client: TestClient, profile: str, template: Any, status: int = 202) -> Any:
        wanted = {"profile_id": profile, "year": 2027, "template": template}
        reply = client.post(REPORTS, headers=AUTH, json=wanted)
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, REPORTS, "post")

    def test_another_template_is_another_report(self) -> None:
        client, profile = self.customer()
        self.topped_up(client)
        self.assertEqual(self.asked(client, profile, "song-he-2", 402)["code"], "PAYMENT_REQUIRED")
        self.buy(client, profile=profile, pay="xu")
        for wrong in ("bao-cao-1", "song-he-1", "bao-cao-3", "", None, 1, ["bao-cao-2"]):
            with self.subTest(wrong):
                got = self.asked(client, profile, wrong, 422)
                self.assertEqual(got["code"], "VALIDATION_ERROR")
        money = self.wallet(client)["balance"]
        first = self.make(client, profile)
        self.assertEqual(
            (first["template"], first["versions"]["template"]), ("bao-cao-2", "bao-cao-2")
        )
        self.assertEqual(self.asked(client, profile, "bao-cao-2", 200)["id"], first["id"])
        second = self.asked(client, profile, "song-he-2")
        self.assertEqual(second["template"], "song-he-2")
        self.assertNotEqual(second["id"], first["id"])
        self.assertEqual(self.asked(client, profile, "song-he-2", 200)["id"], second["id"])
        # The unfinished report of the other template is left alone, and nothing is paid twice.
        self.assertEqual(self.look(client, first["id"])["state"], "waiting")
        self.assertEqual(self.wallet(client)["balance"], money)
        self.assertEqual(self.count("readings"), first["total"])
        frozen = [
            Content.opened(row[0])
            for row in self.admin.execute(
                "SELECT tuvi.profile_decrypt(encrypted_content,%s) FROM tuvi.reports"
                " ORDER BY created_at",
                (self.key,),
            ).fetchall()
        ]
        self.assertEqual([one.template for one in frozen], ["bao-cao-2", "song-he-2"])
        # The points of the map are frozen with it: what a report says does not move with the code.
        for one in frozen:
            assert one.map
            self.assertEqual(len(one.map["palaces"]), 12)
        self.assertIsNone(frozen[0].bat_tu)
        assert frozen[1].bat_tu
        self.assertEqual(frozen[1].bat_tu["annual"]["year"], 2027)

    def test_a_birth_too_rough_for_its_pillars_keeps_the_first_template(self) -> None:
        client, profile = self.owner()
        refusal = ReportError("TERM_BOUNDARY")
        with patch("apps.api.reports.four_pillars", side_effect=refusal):
            self.assertEqual(self.asked(client, profile, "song-he-2", 409)["code"], "TERM_BOUNDARY")
        self.assertEqual(self.count("reports"), 0)
        self.assertEqual(self.count("readings"), 0)
        self.make(client, profile)

    def test_two_clicks_are_one_report(self) -> None:
        client, profile = self.owner()
        with ThreadPoolExecutor(3) as pool:
            replies = list(
                pool.map(
                    lambda _: client.post(
                        REPORTS, headers=AUTH, json={"profile_id": profile, "year": 2027}
                    ),
                    range(4),
                )
            )
        self.assertEqual(sorted(one.status_code for one in replies), [200, 200, 200, 202])
        self.assertEqual(len({one.json()["id"] for one in replies}), 1)
        self.assertEqual(self.count("mails"), 1)

    def test_what_is_refused(self) -> None:
        client, profile = self.customer()
        self.topped_up(client)
        board = self.shelf(client, profile)
        self.assertFalse(board["available"])
        self.assertIn("closed", {one["kind"] for one in board["sections"]})
        self.assertEqual(self.make(client, profile, 402)["code"], "PAYMENT_REQUIRED")
        self.buy(client, "mot_phan", profile, PALACE, "xu")
        self.assertEqual(self.make(client, profile, 402)["code"], "PAYMENT_REQUIRED")
        self.buy(client, profile=profile, pay="xu")
        for year in (1899, 2101, "2027", 2027.0, True, None):
            with self.subTest(year):
                self.assertEqual(self.make(client, profile, 422, year)["code"], "VALIDATION_ERROR")
        self.assertEqual(self.make(client, profile, 422, 1900)["code"], "YEAR_OUT_OF_RANGE")
        years = self.shelf(client, profile)["years"]
        self.assertEqual(self.make(client, profile, 422, years["first"] - 1)["code"],
                         "YEAR_OUT_OF_RANGE")  # fmt: skip
        self.assertEqual(self.make(client, STRANGE, 404)["code"], "NOT_FOUND")
        self.set(reading_enabled=False)
        self.assertEqual(self.make(client, profile, 503)["code"], "AI_OFF")
        self.set(reading_enabled=True, monthly_budget_cents=0)
        self.assertEqual(self.make(client, profile, 503)["code"], "AI_BUDGET_REACHED")
        # Nothing of what was refused is left behind.
        self.assertEqual((self.count("reports"), self.count("readings")), (0, 0))
        self.set(monthly_budget_cents=1000)
        self.allow(client, yes=False)
        self.assertEqual(self.make(client, profile, 403)["code"], "CONSENT_REQUIRED")

    def test_every_section_bought_one_by_one_is_a_whole_chart(self) -> None:
        client, profile = self.customer()
        for _ in range(2):
            self.topped_up(client)
        closed = [
            one["id"] for one in self.shelf(client, profile)["sections"] if one["kind"] == "closed"
        ]
        self.assertGreater(len(closed), 1)
        for one in closed:
            self.assertFalse(self.shelf(client, profile)["available"])
            self.assertEqual(self.make(client, profile, 402)["code"], "PAYMENT_REQUIRED")
            last = self.buy(client, "mot_phan", profile, one, "xu")
        self.assertTrue(self.shelf(client, profile)["available"])
        report = self.make(client, profile)
        self.assertEqual(report["total"], len(closed))
        self.work()
        self.build(report["id"])
        self.fetch(client, report["id"])
        # Money that went back takes the file along, and no other year can be asked for.
        self.put("UPDATE tuvi.grants SET returned_at=now() WHERE order_id=%s", last["id"])
        self.assertEqual(self.fetch(client, report["id"], 402)["code"], "PAYMENT_REQUIRED")
        self.assertFalse(self.shelf(client, profile)["available"])
        self.assertEqual(self.make(client, profile, 402, 2030)["code"], "PAYMENT_REQUIRED")

    def test_a_report_of_written_articles_needs_no_ai(self) -> None:
        client, profile = self.owner()
        self.make(client, profile)
        self.work()
        self.set(reading_enabled=False)
        self.assertEqual(self.make(client, profile, year=2030)["state"], "checking")

    def test_only_its_owner_sees_it(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        self.work()
        self.build(report["id"])
        stranger, _ = self.customer()
        for ident in (report["id"], STRANGE):
            self.look(stranger, ident, 404)
            self.fetch(stranger, ident, 404)
            self.push(stranger, ident, status=404)
            self.push(stranger, ident, "mail", 404)
        self.assertEqual(stranger.get(f"{PROFILES}/{profile}/reports").status_code, 404)
        self.assertEqual(self.make(stranger, profile, 404)["code"], "NOT_FOUND")
        with TestClient(create_app(), base_url="https://testserver") as nobody:
            for path in (f"{REPORTS}/{report['id']}", f"{REPORTS}/{report['id']}/download"):
                self.assertEqual(nobody.get(path).status_code, 401)
        self.assertEqual(client.post(f"{REPORTS}/{report['id']}/resume", json={}).status_code, 403)

    def test_a_right_that_is_gone_stops_it_at_once(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        self.work()
        self.build(report["id"])
        self.allow(client, yes=False)
        self.assertEqual(self.fetch(client, report["id"], 403)["code"], "CONSENT_REQUIRED")
        self.assertEqual(self.look(client, report["id"], 403)["code"], "CONSENT_REQUIRED")
        self.assertEqual(self.shelf(client, profile)["items"], [])
        self.allow(client)
        self.fetch(client, report["id"])
        self.put("UPDATE tuvi.grants SET returned_at=now() WHERE section=%s", PALACE)
        self.assertEqual(self.fetch(client, report["id"], 402)["code"], "PAYMENT_REQUIRED")
        shown = self.look(client, report["id"])
        self.assertEqual((shown["state"], shown["reason"]), ("stopped", "returned"))
        self.assertIsNone(shown["file"])
        # What has ended has an end, also before the worker has looked at it. The list says the same.
        self.assertIsNotNone(shown["finished_at"])
        self.put("UPDATE tuvi.reports SET state='writing', finished_at=NULL")
        shown = self.look(client, report["id"])
        self.assertEqual((shown["state"], shown["reason"]), ("stopped", "returned"))
        self.assertIsNotNone(shown["finished_at"])
        (item,) = self.shelf(client, profile)["items"]
        self.assertEqual((item["state"], item["reason"]), ("stopped", "returned"))
        self.assertIsNotNone(item["finished_at"])
        self.put("UPDATE tuvi.reports SET state='ready', finished_at=now()")
        self.put("UPDATE tuvi.grants SET returned_at=NULL")
        reply = client.request(
            "DELETE", f"{PROFILES}/{profile}", headers=AUTH, json={"password": PASSWORD}
        )
        self.assertEqual(reply.status_code, 202)
        self.fetch(client, report["id"], 404)
        self.look(client, report["id"], 404)

    def test_files_that_are_not_right_are_not_handed_over(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        self.work()
        unit = "u-1"
        breaks: tuple[tuple[str, str, str | None], ...] = (
            ("UPDATE tuvi.report_files SET sha256=sha256('x')", "needs_action", "damaged"),
            ("UPDATE tuvi.report_files SET bytes=bytes+1", "needs_action", "damaged"),
            ("UPDATE tuvi.report_files SET encrypted_file='x'", "needs_action", "damaged"),
            (
                "UPDATE tuvi.report_files SET encrypted_file=tuvi.profile_encrypt('?','other')",
                "needs_action",
                "damaged",
            ),
            ("DELETE FROM tuvi.report_files", "needs_action", "damaged"),
            ("UPDATE tuvi.report_files SET expires_at=now()", "expired", None),
        )
        for sql, state, reason in breaks:
            with self.subTest(sql):
                self.build(report["id"], units=[unit])
                self.fetch(client, report["id"])
                self.put(sql)
                self.assertEqual(self.fetch(client, report["id"], 409)["code"], "REPORT_NOT_READY")
                shown = self.look(client, report["id"])
                self.assertEqual((shown["state"], shown["reason"]), (state, reason))
                self.assertEqual(self.count("report_files"), 0)
                # Built again from the same words, without an article or a second mail.
                again = self.push(client, report["id"])
                self.assertEqual((again["state"], again["reason"]), ("checking", None))
        self.assertEqual(self.count("readings"), report["total"])

    def test_a_statement_that_was_withdrawn_takes_the_file_with_it(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        self.work()
        unit = self.one("SELECT id FROM tuvi.kb_units LIMIT 1")
        self.build(report["id"], units=[unit])
        self.fetch(client, report["id"])
        self.put("UPDATE tuvi.kb_sources SET revoked_at=now()")
        self.addCleanup(self.put, "UPDATE tuvi.kb_sources SET revoked_at=NULL")
        self.assertEqual(self.fetch(client, report["id"], 409)["code"], "REPORT_NOT_READY")
        shown = self.look(client, report["id"])
        self.assertEqual((shown["state"], shown["reason"]), ("expired", "source_revoked"))

    def test_going_on_writes_only_what_is_missing(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        self.work()
        self.put(
            "UPDATE tuvi.report_parts SET reading_id=%s WHERE section=%s",
            self.broken(profile),
            PALACE,
        )
        self.put("DELETE FROM tuvi.readings WHERE palace=%s AND state='ready'", PALACE)
        self.give_up(report["id"])
        shown = self.look(client, report["id"])
        self.assertEqual((shown["state"], shown["reason"]), ("needs_action", "section"))
        states = {one["id"]: one["state"] for one in shown["sections"]}
        self.assertEqual(states[PALACE], "failed")
        before = self.count("readings")
        going = self.push(client, report["id"])
        self.assertEqual(going["done"], report["total"] - 1)
        self.assertEqual(self.count("readings"), before + 1)
        # Twice is once.
        self.push(client, report["id"])
        self.assertEqual(self.count("readings"), before + 1)
        self.work()
        self.assertEqual(self.look(client, report["id"])["state"], "checking")
        # So does asking for the same report from the page of the chart.
        self.give_up(report["id"], "build")
        self.assertEqual(self.make(client, profile, 200)["state"], "checking")

    def test_nothing_is_put_together_while_others_wait(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        self.put("DELETE FROM tuvi.report_parts WHERE section=%s", PALACE)
        self.put("DELETE FROM tuvi.readings WHERE palace=%s", PALACE)
        self.give_up(report["id"])
        free: list[bool] = []

        async def watched(*args: Any) -> Any:
            with self.connect("tuvi_worker") as db:
                row = db.execute("SELECT pg_try_advisory_lock(71007)").fetchone()
                assert row
                free.append(row[0])
            return await evidence(*args)

        with patch("apps.api.reports.evidence", watched):
            self.push(client, report["id"])
        self.assertEqual(free, [True])

    def test_a_mail_that_waits_goes_back_when_the_file_is_made_again(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        self.work()
        self.build(report["id"])
        self.put("UPDATE tuvi.report_files SET bytes=bytes+1")
        self.fetch(client, report["id"], 409)
        self.assertEqual(self.push(client, report["id"])["mail"]["state"], "held")
        self.build(report["id"])
        self.assertEqual(self.look(client, report["id"])["mail"]["state"], "sending")
        self.assertEqual(self.count("mails"), 1)

    def test_late_from_when_it_was_last_asked_for(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        self.assertFalse(report["late"])
        self.put("UPDATE tuvi.reports SET began_at=now()-interval '31 minutes'")
        self.assertTrue(self.look(client, report["id"])["late"])
        self.assertTrue(self.shelf(client, profile)["items"][0]["late"])
        self.give_up(report["id"])
        self.assertFalse(self.push(client, report["id"])["late"])

    def test_how_long_it_will_take(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        # Nobody has written anything yet, so nobody knows.
        self.assertIsNone(report["seconds_left"])
        self.work()
        self.put("UPDATE tuvi.llm_calls SET ms=10000 WHERE phase='write'")
        self.put("UPDATE tuvi.llm_calls SET ms=5000 WHERE phase<>'write'")
        other, second = self.owner()
        waiting = self.make(other, second)
        self.assertEqual(waiting["seconds_left"], 15 * waiting["total"])
        # Nobody is at it, so nobody can say when it is done.
        self.set(reading_enabled=False)
        self.put("SELECT tuvi.end_waiting_readings()")
        stuck = self.look(other, waiting["id"])
        self.assertEqual((stuck["state"], stuck["seconds_left"]), ("waiting", None))

    def test_mail_is_sent_again_three_times_a_day(self) -> None:
        client, profile = self.owner()
        report = self.make(client, profile)
        ident = report["id"]
        self.assertEqual(self.push(client, ident, "mail", 409)["code"], "REPORT_NOT_READY")
        self.work()
        self.build(ident)
        # The first is on its way, so there is no second.
        self.push(client, ident, "mail")
        self.assertEqual(self.count("mails"), 1)
        for left in (2, 1, 0):
            self.arrived(ident)
            shown = self.push(client, ident, "mail")
            self.assertEqual(shown["mail"], {"state": "sending", "at": None, "resends_left": left})
        self.arrived(ident)
        self.assertEqual(self.push(client, ident, "mail", 429)["code"], "TOO_MANY_MAILS")
        self.assertEqual(self.look(client, ident)["mail"]["state"], "sent")
        self.assertEqual(self.look(client, ident)["state"], "ready")

    def test_there_is_an_end_to_reports_too(self) -> None:
        client, profile = self.owner()
        with patch("src.adapters.reports.REPORTS_PER_DAY", 2):
            self.make(client, profile)
            self.make(client, profile, year=2028)
            self.assertEqual(self.make(client, profile, 429, 2029)["code"], "TOO_MANY_REPORTS")

    def test_switches(self) -> None:
        for changes in (
            {"REPORTS_ENABLED": "yes"},
            {"MAIL_ENABLED": "2"},
            {"SHOP_ENABLED": "0", "MAIL_ENABLED": "0"},
            {"CHART_PERIODS_ENABLED": "0"},
        ):
            with self.subTest(changes), patch.dict(os.environ, changes):
                with self.assertRaises(ValueError):
                    create_app()
        # Codes of accounts need mail where there are no reports.
        with patch.dict(os.environ, {"REPORTS_ENABLED": "0"}):
            create_app()
        client, profile = self.owner()
        report = self.make(client, profile)["id"]
        off = {"REPORTS_ENABLED": "0", "MAIL_ENABLED": "0"}
        with (
            patch.dict(os.environ, off),
            TestClient(
                create_app(), base_url="https://testserver", cookies=client.cookies
            ) as without,
        ):
            self.assertEqual(without.get(f"{REPORTS}/{report}").status_code, 404)
        with (
            patch.dict(os.environ, {"MAIL_ENABLED": "0"}),
            TestClient(
                create_app(), base_url="https://testserver", cookies=client.cookies
            ) as silent,
        ):
            self.assertIsNone(self.look(silent, report)["mail"])
            self.assertEqual(self.push(silent, report, "mail", 404)["code"], "NOT_FOUND")

    def broken(self, profile: str) -> str:
        """An article that failed, in place of the one that is there."""
        return str(
            self.one(
                """
                INSERT INTO tuvi.readings(owner_id,profile_id,request_key,palace,fingerprint,
                    knowledge_version,model,reader,simulated,prompt,max_tokens,timeout_seconds,
                    encrypted_pack,reserved,state,reason,finished_at)
                SELECT owner_id,profile_id,%s,palace,repeat('0',64),knowledge_version,model,reader,
                    simulated,prompt,max_tokens,timeout_seconds,encrypted_pack,0,'canceled',
                    'overdue',%s
                FROM tuvi.readings WHERE profile_id=%s AND palace=%s RETURNING id
                """,
                uuid4(),
                datetime.now(UTC),
                profile,
                PALACE,
            )
        )
