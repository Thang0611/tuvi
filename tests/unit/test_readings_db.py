"""FR-31, FR-75. Readings from request to article through the real API, worker and PostgreSQL."""

import json
import os
import time
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from threading import Event
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from httpx2 import Response
from jsonschema import Draft202012Validator, FormatChecker

from apps.api.main import create_app
from apps.worker import readings as worker
from apps.worker.profile_purge import ProfilePurge
from apps.worker.runtime import Settings
from src.adapters.writers import MODELS, Call, Model, Reply, WriterDown
from src.application.chat import SORTER_PROMPT
from src.application.reading import message, reading_key
from src.application.rereading import READER_PROMPT
from src.domain.chart import RULES_VERSION
from src.domain.rule_samples import GENERATED
from tests.unit.test_admin_db import ADMIN, SPEC
from tests.unit.test_api import SOLAR
from tests.unit.test_knowledge_db import KnowledgeCase, book
from tests.unit.test_profiles_db import AUTH, CONSENTS, GUEST, PASSWORD, PROFILES

READINGS = "/v1/readings"
AI = ADMIN + "/ai"
# A made-up birth for which the made-up book gives two statements to write from in each of two
# palaces, and the number staff call it by.
SAMPLE = 86
BIRTH = GENERATED[SAMPLE - 1]["input"]
# Three such statements in one palace.
RICH = GENERATED[61]["input"]
PALACE = "menh"


def checked(reply: Response, path: str, method: str) -> Any:
    """The body, once it fits the contract of the path."""
    answer = SPEC["paths"][path][method]["responses"][str(reply.status_code)]
    if "$ref" in answer:
        answer = SPEC["components"]["responses"][answer["$ref"].rsplit("/", 1)[1]]
    schema = answer["content"]["application/json"]["schema"]
    whole = schema | {"components": SPEC["components"], "paths": SPEC["paths"]}
    Draft202012Validator(whole, format_checker=FormatChecker()).validate(reply.json())
    assert reply.headers["cache-control"] == "no-store"
    return reply.json()


class ReadingCase(KnowledgeCase):
    """Customers with a saved chart, a published book, and a worker that runs when told."""

    def setUp(self) -> None:
        super().setUp()
        self.admin.execute("""
            TRUNCATE tuvi.readings, tuvi.llm_calls, tuvi.ai_settings CASCADE;
            INSERT INTO tuvi.ai_settings(reading_enabled,monthly_budget_cents) VALUES (true,1000)
        """)
        self.server("import", pack=book())
        self.boss = self.member("admin")
        pack = self.board(self.boss)["packs"][0]["id"]
        self.assertEqual(self.publish(self.boss, "thu-1", pack).status_code, 201)

    # --- Customers

    def allow(self, client: TestClient, purpose: str = "ai_processing", yes: bool = True) -> None:
        reply = client.put(CONSENTS, headers=AUTH, json={"purpose": purpose, "granted": yes})
        self.assertEqual(reply.status_code, 200)

    def save(self, client: TestClient, name: str = "QA_PRIVATE_NAME", **birth: Any) -> str:
        draft = self.draft(client, **{**BIRTH, **birth})
        reply = client.post(
            "/v1/charts",
            headers={**GUEST, "Idempotency-Key": str(uuid4())},
            json={
                "preview_id": draft,
                "expected_rules_version": RULES_VERSION,
                "confirmed": True,
            },
        )
        self.assertEqual(reply.status_code, 201, reply.text)
        saved = self.claim(client, draft, name)
        self.assertEqual(saved.status_code, 200, saved.text)
        return str(saved.json()["id"])

    def customer(self, **birth: Any) -> tuple[TestClient, str]:
        client = self.account()
        self.allow(client, "profile_storage")
        self.allow(client)
        return client, self.save(client, **birth)

    def ask(
        self,
        client: TestClient,
        profile: str,
        palace: str = PALACE,
        status: int = 202,
        key: str | None = None,
    ) -> Any:
        reply = client.post(
            READINGS,
            headers={**AUTH, "Idempotency-Key": key or str(uuid4())},
            json={"profile_id": profile, "palace": palace},
        )
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, READINGS, "post")

    def read(self, client: TestClient, ident: str, status: int = 200) -> Any:
        reply = client.get(f"{READINGS}/{ident}")
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, READINGS + "/{id}", "get")

    def desk(self, client: TestClient, profile: str) -> Any:
        reply = client.get(f"{PROFILES}/{profile}/readings")
        self.assertEqual(reply.status_code, 200, reply.text)
        return checked(reply, PROFILES + "/{id}/readings", "get")

    def store(self, ident: str, change: Callable[[str], str]) -> None:
        """Puts another review in place of the stored one, as an older build would have left it."""
        key = self.hand().key
        row = self.admin.execute(
            "SELECT tuvi.profile_decrypt(encrypted_review,%s) FROM tuvi.readings WHERE id=%s",
            (key, ident),
        ).fetchone()
        assert row
        self.admin.execute(
            "UPDATE tuvi.readings SET encrypted_review=tuvi.profile_encrypt(%s,%s) WHERE id=%s",
            (change(row[0]), key, ident),
        )

    # --- The worker

    def hand(
        self, *, key: str = "", models: Mapping[str, Model] = MODELS, pause: float = 0.0
    ) -> worker.Hand:
        """What the worker process holds: its own database role and the reading key."""
        db = self.enterContext(self.connect("tuvi_worker"))
        key = key or reading_key((Path(self.socket) / "profile_key").read_text().strip())
        return worker.Hand(db, key, models, pause)

    def work(self, hand: worker.Hand | None = None, limit: int = 20) -> list[str]:
        """Runs the worker until nothing is due."""
        hand, states = hand or self.hand(), []
        while state := worker.step(hand):
            states.append(state)
            self.assertLess(len(states), limit)
        return states

    def switch(self, on: bool, name: str = "enabled") -> Any:
        """The way the staff page does it. Returns the board."""
        now = self.boss.get(AI).json()["settings"]
        del now["changed_at"]
        reply = self.boss.put(AI, headers=AUTH, json=now | {name: on, "reason": "Bộ thử"})
        self.assertEqual(reply.status_code, 200, reply.text)
        return checked(reply, AI, "put")

    def sweep(self) -> int:
        """What the worker for deletions runs every few seconds."""
        with self.connect("tuvi_worker") as db:
            row = db.execute("SELECT tuvi.end_waiting_readings()").fetchone()
        assert row
        return int(row[0])

    def age(self, ident: str, minutes: int) -> None:
        self.admin.execute("ALTER TABLE tuvi.readings DISABLE TRIGGER frozen")
        self.admin.execute(
            "UPDATE tuvi.readings SET created_at=created_at-%s*interval '1 minute' WHERE id=%s",
            (minutes, ident),
        )
        self.admin.execute("ALTER TABLE tuvi.readings ENABLE TRIGGER frozen")
        self.admin.execute(
            "UPDATE tuvi.turns SET at=at-%s*interval '1 minute' WHERE reading_id=%s",
            (minutes, ident),
        )

    def set(self, **values: Any) -> None:
        names = ",".join(f"{name}=%s" for name in values)
        self.admin.execute(f"UPDATE tuvi.ai_settings SET {names}", tuple(values.values()))

    def row(self, ident: str) -> dict[str, Any]:
        with self.admin.cursor(row_factory=psycopg.rows.dict_row) as cursor:
            found = cursor.execute("SELECT * FROM tuvi.readings WHERE id=%s", (ident,)).fetchone()
        assert found
        return found

    def calls(self) -> list[dict[str, Any]]:
        with self.admin.cursor(row_factory=psycopg.rows.dict_row) as cursor:
            return cursor.execute("SELECT * FROM tuvi.llm_calls ORDER BY id").fetchall()


class Scripted:
    """A model that does what the test says, one answer or exception after the other.

    The same one reads what it wrote, and sorts a question before. It finds nothing wrong and sorts
    like the simulated one unless the test says so.
    """

    def __init__(self, *answers: Any, read: Iterable[Any] = (), sort: Iterable[Any] = ()) -> None:
        self.answers, self.read, self.sort = list(answers), list(read), list(sort)
        self.asked: list[Call] = []
        self.reread: list[Call] = []
        self.sorted: list[Call] = []

    def write(self, call: Call) -> Reply:
        kinds = {
            READER_PROMPT: (self.reread, self.read or [good]),
            SORTER_PROMPT: (self.sorted, self.sort or [good]),
        }
        calls, answers = kinds.get(call.system, (self.asked, self.answers))
        calls.append(call)
        answer = answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        if callable(answer):
            answer = answer(call)
        assert isinstance(answer, Reply)
        return answer

    def models(self) -> dict[str, Model]:
        return {"gia-lap": Model("gia-lap", "Theo kịch bản", True, 100, 500, lambda: self)}


def good(call: Call) -> Reply:
    return MODELS["gia-lap"].make().write(call)


def wrong(call: Call) -> Reply:
    return MODELS["gia-lap-sai"].make().write(call)


def faulty(*found: int, fault: str = "nguoc", why: str = "chữ này ngược ý") -> Callable[..., Reply]:
    """A reader that finds fault with these items. 0 is the summary, claims start at 1."""

    def reader(call: Call) -> Reply:
        checks = [
            {"n": item["n"], "why": why, "fault": fault}
            if item["n"] in found
            else {"n": item["n"], "why": "", "fault": "khong"}
            for item in json.loads(call.content)["items"]
        ]
        return Reply("done", json.dumps({"checks": checks}), 900, 90)

    return reader


# Code lets this through only if the reader agrees, and it says so. Made up, like all of it.
UNSURE = "Khi cân nhắc mua nhà, hãy đọc kỹ giấy tờ."


def doubtful(call: Call) -> Reply:
    reply = good(call)
    article = json.loads(reply.text)
    article["claims"][0]["advice"] = UNSURE
    return replace(reply, text=json.dumps(article, ensure_ascii=False))


def weighing(broken: bool | None) -> Callable[..., Reply]:
    """A reader that finds the claims good and says this of every doubt, or skips them all."""

    def reader(call: Call) -> Reply:
        asked = json.loads(call.content)
        answer: dict[str, Any] = {
            "checks": [{"n": item["n"], "why": "", "fault": "khong"} for item in asked["items"]]
        }
        if broken is not None:
            doubts = asked.get("doubts", [])
            answer["doubts"] = [{"k": item["k"], "broken": broken} for item in doubts]
        return Reply("done", json.dumps(answer), 900, 90)

    return reader


def spoiled(reply: Reply, words: str) -> Reply:
    """The reply with these characters, taken literally, inside its first piece of text."""
    if "HALF" in reply.text:
        return replace(reply, text=reply.text.replace("HALF", words))
    article = json.loads(reply.text)
    article["claims"][0]["source_ids"].append("HALF")
    return replace(reply, text=json.dumps(article).replace("HALF", words))


class AdmissionTest(ReadingCase):
    def test_a_reading_is_queued_once_and_shows_its_evidence_at_once(self) -> None:
        client, profile = self.customer()
        before = self.desk(client, profile)
        self.assertEqual((before["state"], before["consent"], before["items"]), ("on", True, []))
        self.assertEqual(before["turns"], {"per_day": 3, "left": 3, "next_at": None})
        self.assertTrue(before["simulated"])
        by_palace = {item["id"]: item for item in before["palaces"]}
        self.assertTrue(by_palace[PALACE]["enough"])
        self.assertFalse(by_palace["tat_ach"]["enough"])

        key = str(uuid4())
        first = self.ask(client, profile, key=key)
        self.assertEqual(
            (first["state"], first["article"], first["reason"]), ("queued", None, None)
        )
        # One of the three rests on the birth alone: the customer reads it, no model does.
        shown = len(first["evidence"]["statements"])
        self.assertEqual((shown, by_palace[PALACE]["statements"]), (3, 2))
        self.assertLessEqual(by_palace[PALACE]["own"], 2)
        self.assertEqual({item["own"] for item in before["palaces"] if not item["statements"]}, {0})
        self.assertEqual([source["id"] for source in first["sources"]], ["sach-gia"])
        # The same key, another key for the same palace, and the plain read are one reading.
        self.assertEqual(self.ask(client, profile, key=key)["id"], first["id"])
        self.assertEqual(self.ask(client, profile)["id"], first["id"])
        self.assertEqual(self.read(client, first["id"]), first)
        after = self.desk(client, profile)
        self.assertEqual([item["id"] for item in after["items"]], [first["id"]])
        self.assertEqual(after["turns"]["left"], 2)
        # A key says what was asked. It cannot ask for something else.
        self.assertEqual(
            self.ask(client, profile, "quan_loc", 409, key)["code"], "IDEMPOTENCY_CONFLICT"
        )

    def test_every_refusal_says_why_and_costs_nothing(self) -> None:
        client, profile = self.customer()
        stranger, _ = self.customer()
        self.assertEqual(self.ask(stranger, profile, status=404)["code"], "NOT_FOUND")
        self.assertEqual(self.ask(client, profile, "tat_ach", 409)["code"], "NOT_ENOUGH_EVIDENCE")
        self.set(reading_enabled=False)
        self.assertEqual(self.ask(client, profile, status=503)["code"], "AI_OFF")
        self.assertEqual(self.desk(client, profile)["state"], "off")
        self.set(reading_enabled=True, monthly_budget_cents=0)
        self.assertEqual(self.ask(client, profile, status=503)["code"], "AI_BUDGET_REACHED")
        self.assertEqual(self.desk(client, profile)["state"], "budget")
        self.set(monthly_budget_cents=1000, daily_turns=0)
        self.assertEqual(self.ask(client, profile, status=429)["code"], "NO_TURNS_LEFT")
        self.set(daily_turns=3)
        self.allow(client, yes=False)
        self.assertEqual(self.ask(client, profile, status=403)["code"], "CONSENT_REQUIRED")
        self.assertFalse(self.desk(client, profile)["consent"])
        self.allow(client)
        for body, header in (
            ({"profile_id": profile, "palace": "than"}, str(uuid4())),
            ({"profile_id": profile, "palace": ["menh"]}, str(uuid4())),
            ({"profile_id": profile}, str(uuid4())),
            ({"profile_id": "x", "palace": PALACE}, str(uuid4())),
            ({"profile_id": profile, "palace": PALACE}, "not-a-key"),
        ):
            reply = client.post(READINGS, headers={**AUTH, "Idempotency-Key": header}, json=body)
            self.assertEqual(reply.status_code, 422, body)
            checked(reply, READINGS, "post")
        reply = client.post(READINGS, headers=AUTH, json={"profile_id": profile, "palace": PALACE})
        self.assertEqual(reply.status_code, 422)
        rows = self.admin.execute("SELECT count(*) FROM tuvi.readings").fetchone()
        self.assertEqual(rows, (0,))
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 3)

    def test_without_a_book_there_is_nothing_to_write_from(self) -> None:
        client, profile = self.customer()
        self.server("off")
        self.assertEqual(
            {item["statements"] for item in self.desk(client, profile)["palaces"]}, {0}
        )
        self.assertEqual(self.ask(client, profile, status=409)["code"], "NOT_ENOUGH_EVIDENCE")

    def test_a_profile_without_a_chart_has_no_readings(self) -> None:
        client = self.account()
        self.allow(client, "profile_storage")
        self.allow(client)
        saved = self.claim(client, self.draft(client, sex="male"))
        profile = saved.json()["id"]
        self.assertEqual(self.ask(client, profile, status=404)["code"], "NOT_FOUND")
        self.assertEqual(client.get(f"{PROFILES}/{profile}/readings").status_code, 404)

    def test_two_browsers_at_once_get_one_reading_and_one_turn(self) -> None:
        client, profile = self.customer()
        cookies = dict(client.cookies)

        def send(wanted: tuple[str, str]) -> Response:
            other = TestClient(client.app, base_url="https://testserver", cookies=cookies)
            return other.post(
                READINGS,
                headers={**AUTH, "Idempotency-Key": str(uuid4())},
                json={"profile_id": wanted[0], "palace": wanted[1]},
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(send, [(profile, PALACE)] * 4))
        self.assertEqual({reply.status_code for reply in replies}, {202})
        self.assertEqual(len({reply.json()["id"] for reply in replies}), 1)
        # One turn left and two palaces of two profiles asked for at the same moment.
        self.set(daily_turns=2)
        second = self.save(client, "Hồ sơ hai")
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(send, [(profile, "quan_loc"), (second, "quan_loc")]))
        self.assertEqual(sorted(reply.status_code for reply in replies), [202, 429])

    def test_a_turn_comes_back_after_a_day(self) -> None:
        client, profile = self.customer()
        self.set(daily_turns=1)
        first = self.ask(client, profile)
        self.assertEqual(self.work(), ["ready"])
        board = self.desk(client, profile)
        self.assertEqual(board["turns"]["left"], 0)
        self.assertIsNotNone(board["turns"]["next_at"])
        self.assertEqual(self.ask(client, profile, "quan_loc", 429)["code"], "NO_TURNS_LEFT")
        # Reading again what is there never needs a turn.
        self.assertEqual(self.ask(client, profile, status=200)["id"], first["id"])
        self.age(first["id"], 25 * 60)
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 1)

    def test_what_this_build_does_not_know_is_like_switched_off(self) -> None:
        """A setting outlives the build that offered it, for example after a rollback."""
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        for values in ({"prompt": "cung-9"}, {"model": "mo-hinh-khac"}, {"reader": "nguoi-khac"}):
            with self.subTest(values):
                known = {"prompt": "cung-2", "model": "gia-lap", "reader": "gia-lap"}
                self.set(**known | values)
                self.assertEqual(self.desk(client, profile)["state"], "off")
                self.assertEqual(self.ask(client, profile, "quan_loc", 503)["code"], "AI_OFF")
                self.assertEqual(self.boss.get(AI).json()["state"], "off")
        # The same for a job that was queued by another build.
        self.admin.execute("UPDATE tuvi.readings SET prompt='cung-9'")
        self.assertEqual(self.work(), ["canceled"])
        self.assertEqual((self.read(client, ident)["reason"], self.calls()), ("off", []))
        # One from before the second reader has nobody to read it, so nobody writes it either.
        self.set(**known)
        ident = self.ask(client, profile)["id"]
        self.admin.execute("UPDATE tuvi.readings SET reader=NULL WHERE finished_at IS NULL")
        self.assertEqual(self.work(), ["canceled"])
        self.assertEqual((self.read(client, ident)["reason"], self.calls()), ("off", []))

    def test_a_palace_that_failed_twice_today_is_not_paid_for_again(self) -> None:
        client, profile = self.customer()
        failed = []
        for _ in range(2):
            failed.append(self.ask(client, profile)["id"])
            model = Scripted(wrong, wrong)
            self.assertEqual(self.work(self.hand(models=model.models())), ["needs_review"])
        self.assertNotEqual(*failed)
        self.assertEqual(self.ask(client, profile, status=200)["id"], failed[1])
        self.assertEqual((len(self.calls()), self.desk(client, profile)["turns"]["left"]), (4, 3))
        # Another palace, another model or another day is another matter.
        self.ask(client, profile, "quan_loc")
        self.set(model="gia-lap-sua")
        self.ask(client, profile)
        self.assertEqual(self.work(), ["ready", "ready"])
        self.set(model="gia-lap")
        for ident in failed:
            self.age(ident, 25 * 60)
        self.assertNotIn(self.ask(client, profile)["id"], failed)

    def test_a_silent_provider_may_be_asked_again_at_once(self) -> None:
        client, profile = self.customer()
        for _ in range(3):
            self.ask(client, profile)
            down = Scripted(*[WriterDown()] * 3)
            states = self.work(self.hand(models=down.models()))
            self.assertEqual(states[-1], "needs_review")

    def test_a_chart_from_before_the_real_engine_has_nothing_to_read(self) -> None:
        client, profile = self.customer()
        key = (Path(self.socket) / "profile_key").read_text().strip()
        saved = self.admin.execute(
            "SELECT tuvi.profile_decrypt(encrypted_data,%s) FROM tuvi.profiles WHERE id=%s",
            (key, profile),
        ).fetchone()
        assert saved
        values = json.loads(saved[0])
        for name in ("options", "tu_hoa", "heaven"):
            del values["chart"][name]
        self.admin.execute(
            "UPDATE tuvi.profiles SET encrypted_data=tuvi.profile_encrypt(%s,%s) WHERE id=%s",
            (json.dumps(values), key, profile),
        )
        self.assertEqual(client.get(f"{PROFILES}/{profile}").status_code, 200)
        self.assertEqual(client.get(f"{PROFILES}/{profile}/overview").status_code, 404)
        self.assertEqual(client.get(f"{PROFILES}/{profile}/readings").status_code, 404)
        self.assertEqual(self.ask(client, profile, status=404)["code"], "NOT_FOUND")


class WorkerTest(ReadingCase):
    def test_an_article_reaches_its_owner_and_nobody_else(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.assertEqual(self.work(), ["ready"])
        done = self.read(client, ident)
        self.assertEqual((done["state"], done["reason"], done["simulated"]), ("ready", None, True))
        shown = {row["id"] for row in done["evidence"]["statements"]}
        self.assertGreater(len(done["article"]["claims"]), 0)
        for claim in done["article"]["claims"]:
            self.assertLessEqual(set(claim["statements"]), shown)
            self.assertTrue(claim["facts"])
        self.assertEqual((done["prompt"], done["knowledge_version"]), ("cung-2", "thu-1"))
        self.assertEqual((done["model"], done["reader"]), ("gia-lap", "gia-lap"))
        self.assertTrue(done["article"]["summary"]["facts"])
        stranger, _ = self.customer()
        self.assertEqual(self.read(stranger, ident, 404)["code"], "NOT_FOUND")
        row = self.row(ident)
        self.assertEqual((row["reserved"], row["answers"]), (0, 1))
        self.assertEqual((row["encrypted_draft"], row["encrypted_review"]), (None, None))
        calls = self.calls()
        self.assertEqual(
            [(call["phase"], call["prompt"], call["outcome"]) for call in calls],
            [("write", "cung-2", "done"), ("reread", "soat-4", "done")],
        )
        for call in calls:
            price = MODELS["gia-lap"].cost(call["input_tokens"], call["output_tokens"])
            self.assertEqual(call["cost"], price)
        # The evidence has not changed, so asking again returns the same article for nothing.
        self.assertEqual(self.ask(client, profile, status=200)["id"], ident)
        self.assertEqual((len(self.calls()), self.work()), (2, []))

    def test_one_mistake_is_repaired_once(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        model = Scripted(wrong, good)
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        first, second = (json.loads(call.content) for call in model.asked)
        self.assertNotIn("draft", first)
        self.assertIn("2031", second["draft"])
        self.assertTrue(second["problems"])
        phases = [call["phase"] for call in self.calls()]
        self.assertEqual(phases, ["write", "repair", "reread"])
        row = self.row(ident)
        self.assertEqual(row["answers"], 2)
        self.assertLessEqual({"absolute", "time", "money"}, set(row["problems"]))

    def test_an_article_that_stays_wrong_is_never_shown_and_the_turn_returns(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        model = Scripted(wrong, wrong)
        self.assertEqual(self.work(self.hand(models=model.models())), ["needs_review"])
        self.assertEqual(len(model.asked), 2)
        failed = self.read(client, ident)
        self.assertEqual(
            (failed["state"], failed["reason"], failed["article"]),
            ("needs_review", "failed_check", None),
        )
        # What code printed is still there to read.
        self.assertTrue(failed["evidence"]["statements"])
        self.assertNotIn("2031", json.dumps(failed, ensure_ascii=False))
        self.assertIsNone(self.row(ident)["encrypted_draft"])
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 3)
        # Trying again is a new reading with a new turn.
        self.assertNotEqual(self.ask(client, profile)["id"], ident)

    def test_a_model_that_declines_or_runs_out_of_room(self) -> None:
        cases: dict[str, tuple[list[Any], str, str | None, int]] = {
            "declines": ([Reply("refusal", "", 10, 0)], "needs_review", "refused", 1),
            "cut twice": ([Reply("cut", '{"claims":[', 10, 3000)] * 2, "needs_review", "cut", 2),
            "cut once": ([Reply("cut", '{"claims":[', 10, 3000), good], "ready", None, 2),
            "no shape": ([Reply("schema", "", 10, 5)] * 2, "needs_review", "failed_check", 2),
            "not json": ([Reply("done", "Xin chào", 10, 5)] * 2, "needs_review", "failed_check", 2),
        }
        for name, (answers, state, reason, calls) in cases.items():
            with self.subTest(name):
                client, profile = self.customer()
                ident = self.ask(client, profile)["id"]
                model = Scripted(*answers)
                self.assertEqual(self.work(self.hand(models=model.models())), [state])
                self.assertEqual(self.read(client, ident)["reason"], reason)
                self.assertEqual(len(model.asked), calls)

    def test_an_answer_the_database_cannot_hold_is_a_wrong_answer(self) -> None:
        """Otherwise the ledger would be rolled back with it and the call paid for again."""
        client, profile = self.customer()
        self.ask(client, profile)
        model = Scripted(Reply("done", '{"claims":"\0 \ud800"}', 10, 5), good)
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        self.assertEqual(
            [(call["phase"], call["outcome"]) for call in self.calls()],
            [("write", "done"), ("repair", "done"), ("reread", "done")],
        )

    def test_half_a_character_in_an_answer_never_reaches_the_staff_board(self) -> None:
        """An escape like this is plain text until it is decoded. The board could not send it, so
        it could neither be opened nor used to switch the AI off."""
        half = "\\ud800"
        body = {"sample": SAMPLE, "palace": PALACE, "prompt": "cung-2"}
        body |= {"model": "gia-lap", "reader": "gia-lap"}
        for model in (
            Scripted(*[lambda call: spoiled(good(call), half)] * 2),
            Scripted(good, read=[faulty(0, why="HALF")] * 2),
        ):
            for at, answer in enumerate(model.read):
                model.read[at] = lambda call, answer=answer: spoiled(answer(call), half)
            reply = self.boss.post(AI + "/trial", headers=AUTH, json=body)
            self.assertEqual(reply.status_code, 202, reply.text)
            self.work(self.hand(models=model.models()))
            self.assertFalse(self.switch(False)["settings"]["enabled"])

    def test_a_claim_the_reader_finds_fault_with_is_never_shown(self) -> None:
        # Three claims. Two left are too few before the one repair, and enough after it.
        client, profile = self.customer(**RICH)
        ident = self.ask(client, profile)["id"]
        model = Scripted(good, good, read=[faulty(1), faulty(2, fault="them")])
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        repair = json.loads(model.asked[1].content)
        self.assertEqual(
            [(item["at"], "chữ này ngược ý" in item["detail"]) for item in repair["problems"]],
            [("claims.0", True)],
        )
        phases = [call["phase"] for call in self.calls()]
        self.assertEqual(phases, ["write", "reread", "repair", "reread"])
        written = json.loads(good(model.asked[1]).text)["claims"]
        shown = self.read(client, ident)["article"]
        self.assertEqual(len(written), 3)
        self.assertEqual(
            [claim["interpretation"] for claim in shown["claims"]],
            [written[0]["interpretation"], written[2]["interpretation"]],
        )
        self.assertEqual(set(self.row(ident)["problems"]), {"reread_added", "reread_opposite"})
        # The reader gets the passages and the claims, and nothing about the person.
        asked = json.loads(model.reread[0].content)
        self.assertEqual(set(asked), {"quotes", "items"})
        self.assertEqual([item["n"] for item in asked["items"]], [0, 1, 2, 3])

    def test_an_article_whose_summary_stays_wrong_is_not_shown(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        model = Scripted(good, good, read=[faulty(0), faulty(0)])
        self.assertEqual(self.work(self.hand(models=model.models())), ["needs_review"])
        failed = self.read(client, ident)
        self.assertEqual((failed["reason"], failed["article"]), ("failed_check", None))
        self.assertIsNone(self.row(ident)["encrypted_review"])
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 3)

    def test_an_article_nobody_has_read_waits_and_is_not_written_again(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        answers = [Reply("done", "Bài này hay.", 900, 9), Reply("refusal", "", 900, 1), good]
        model = Scripted(good, read=answers)
        hand = self.hand(models=model.models())
        with patch.object(worker, "event") as event:
            self.assertEqual(self.work(hand), ["retry_wait", "retry_wait", "ready"])
        self.assertEqual(
            [call.args for call in event.call_args_list],
            [("readings", "reread_schema"), ("readings", "reread_refusal")],
        )
        self.assertEqual((len(model.asked), len(model.reread)), (1, 3))
        outcomes = [(call["phase"], call["outcome"]) for call in self.calls()]
        read = [("reread", "schema"), ("reread", "refusal"), ("reread", "done")]
        self.assertEqual(outcomes, [("write", "done"), *read])
        self.assertTrue(self.read(client, ident)["article"]["claims"])
        # Silent for good: no article, and no turn lost.
        other = self.ask(client, profile, "quan_loc")["id"]
        model = Scripted(good, read=[WriterDown()] * 3)
        states = self.work(self.hand(models=model.models()))
        self.assertEqual(states, ["retry_wait", "retry_wait", "needs_review"])
        failed = self.read(client, other)
        self.assertEqual((failed["reason"], failed["article"]), ("unavailable", None))
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 2)

    def test_a_reader_that_never_judges_is_the_article_failing_and_not_the_line(self) -> None:
        """Otherwise asking again would cost its owner nothing, and us four calls each time."""
        client, profile = self.customer()
        for answer, reason in ((Reply("refusal", "", 900, 1), "refused"),
                               (Reply("cut", "{", 900, 9), "failed_check"),
                               (Reply("done", "Bài này hay.", 900, 9), "failed_check")):  # fmt: skip
            with self.subTest(answer=answer.stop):
                self.empty()
                ident = self.ask(client, profile)["id"]
                model = Scripted(good, read=[answer] * 3)
                states = self.work(self.hand(models=model.models()))
                self.assertEqual(states, ["retry_wait", "retry_wait", "needs_review"])
                self.assertEqual(self.read(client, ident)["reason"], reason)
                self.assertEqual(self.desk(client, profile)["turns"]["left"], 3)
                # The second failure of the day is the last one that is paid for.
                again = self.ask(client, profile)["id"]
                self.work(self.hand(models=Scripted(good, read=[answer] * 3).models()))
                self.assertEqual(self.ask(client, profile, status=200)["id"], again)

    def empty(self) -> None:
        self.admin.execute("DELETE FROM tuvi.readings")

    def test_what_a_reader_said_is_not_paid_for_twice(self) -> None:
        class Killed(BaseException):
            pass

        client, profile = self.customer()
        self.ask(client, profile)
        model = Scripted(good)
        with patch.object(worker, "_publish", side_effect=Killed), self.assertRaises(Killed):
            worker.step(self.hand(models=model.models()))
        self.expire()
        idle = Scripted()
        self.assertEqual(self.work(self.hand(models=idle.models())), ["ready"])
        self.assertEqual((idle.asked, idle.reread), ([], []))

    def advice(self, client: TestClient, ident: str) -> list[str]:
        article = self.read(client, ident)["article"]
        return [claim["advice"] for claim in article["claims"]] if article else []

    def test_a_doubt_the_reader_clears_is_shown_and_leaves_its_codes(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        model = Scripted(doubtful, read=[weighing(False)])
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        (doubt,) = json.loads(model.reread[0].content)["doubts"]
        self.assertEqual((doubt["n"], doubt["part"], doubt["rule"]), (1, "advice", "money"))
        self.assertIn(UNSURE, self.advice(client, ident))
        # Codes, and not one word of the article, which is kept encrypted.
        self.assertEqual(self.row(ident)["problems"], ["doubt_money", "cleared_money"])

    def test_a_doubt_the_reader_shares_goes_back_to_the_writer(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        model = Scripted(doubtful, good, read=[weighing(True), weighing(False)])
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        repair = json.loads(model.asked[1].content)
        self.assertEqual([item["at"] for item in repair["problems"]], ["claims.0"])
        self.assertNotIn(UNSURE, self.advice(client, ident))
        self.assertEqual(set(self.row(ident)["problems"]), {"doubt_money", "money"})
        # Written again after that, it is never shown.
        other = self.ask(client, profile, "quan_loc")["id"]
        model = Scripted(doubtful, doubtful, read=[weighing(True), weighing(True)])
        self.work(self.hand(models=model.models()))
        self.assertNotIn(UNSURE, self.advice(client, other))
        self.assertNotIn("cleared_money", self.row(other)["problems"])

    def test_a_reader_that_skips_a_doubt_has_judged_nothing(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        model = Scripted(doubtful, read=[weighing(None), weighing(False)])
        states = self.work(self.hand(models=model.models()))
        self.assertEqual((states, len(model.asked)), (["retry_wait", "ready"], 1))
        self.assertIn(UNSURE, self.advice(client, ident))
        other = self.ask(client, profile, "quan_loc")["id"]
        model = Scripted(doubtful, read=[weighing(None)] * 3)
        states = self.work(self.hand(models=model.models()))
        self.assertEqual(states, ["retry_wait", "retry_wait", "needs_review"])
        failed = self.read(client, other)
        self.assertEqual((failed["reason"], failed["article"]), ("failed_check", None))
        self.assertEqual(self.row(other)["problems"], ["doubt_money"])

    def test_an_answer_to_other_questions_is_asked_for_again(self) -> None:
        """A build that doubts other words, or asks with another prompt, finds the answer of the
        last one. It judges nothing here, and it is no reason to give the article up."""

        class Killed(BaseException):
            pass

        def unstamped(review: str) -> str:
            return str(json.loads(review)["answer"])

        def of_another_prompt(review: str) -> str:
            return json.dumps(json.loads(review) | {"reader": "soat-0"})

        def to_others(review: str) -> str:
            return json.dumps(json.loads(review) | {"asked": "0" * 64})

        for left in (unstamped, of_another_prompt, to_others, lambda review: "{}"):
            with self.subTest(left):
                self.empty()
                client, profile = self.customer()
                ident = self.ask(client, profile)["id"]
                model = Scripted(doubtful, read=[weighing(False)])
                with (
                    patch.object(worker, "_publish", side_effect=Killed),
                    self.assertRaises(Killed),
                ):
                    worker.step(self.hand(models=model.models()))
                self.store(ident, left)
                self.expire()
                second = Scripted(read=[weighing(False)])
                self.assertEqual(self.work(self.hand(models=second.models())), ["ready"])
                self.assertEqual((len(second.asked), len(second.reread)), (0, 1))
                self.assertIn(UNSURE, self.advice(client, ident))

    def test_a_worker_shows_it_is_alive_before_every_call(self) -> None:
        client, profile = self.customer()
        self.ask(client, profile)
        beats: list[int] = []
        hand = self.hand(models=Scripted(wrong, good).models())
        self.assertEqual(self.work(replace(hand, beat=lambda: beats.append(1))), ["ready"])
        self.assertEqual(len(beats), 3)

    def test_a_worker_told_to_stop_makes_no_further_call_and_loses_nothing(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        first = Scripted(good)
        hand = replace(self.hand(models=first.models()), stopping=lambda: bool(first.asked))
        self.assertEqual(worker.step(hand), "given_back")
        self.assertEqual((len(first.asked), len(first.reread)), (1, 0))
        self.assertEqual(self.row(ident)["attempt"], 0)
        # The next one goes on from the article that is paid for.
        second = Scripted()
        self.assertEqual(self.work(self.hand(models=second.models())), ["ready"])
        self.assertEqual((len(second.asked), len(second.reread)), (0, 1))

    def test_an_answer_without_a_bill_keeps_the_highest_price(self) -> None:
        client, profile = self.customer()
        self.ask(client, profile)
        silent = Scripted(lambda call: replace(good(call), input_tokens=None, output_tokens=None))
        self.assertEqual(self.work(self.hand(models=silent.models())), ["ready"])
        first, second = self.calls()
        self.assertEqual((first["input_tokens"], first["output_tokens"]), (None, None))
        self.assertGreater(first["cost"], 1_000)
        self.assertLess(second["cost"], first["cost"])

    def test_a_purge_that_meets_an_answer_waits_for_it(self) -> None:
        """Both touch the reading first. The other way round they would block each other."""
        client, profile = self.customer()
        self.ask(client, profile)
        settle = worker._settle
        purge = "SELECT tuvi.purge_profile_batch()"

        def purged() -> Any:
            with self.connect("tuvi_worker") as db:
                return db.execute(purge).fetchone()

        def deleted(call: Call) -> Reply:
            reply = client.request(
                "DELETE", f"{PROFILES}/{profile}", headers=AUTH, json={"password": PASSWORD}
            )
            self.assertEqual(reply.status_code, 202)
            return good(call)

        with ThreadPoolExecutor(max_workers=1) as pool:
            waiting: list[Any] = []

            def slowly(*args: Any) -> None:
                settle(*args)
                waiting.append(pool.submit(purged))
                for _ in range(40):
                    blocked = self.admin.execute(
                        "SELECT count(*) FROM pg_stat_activity WHERE query=%s "
                        "AND wait_event_type='Lock'",
                        (purge,),
                    ).fetchone()
                    if blocked != (0,):
                        return
                    time.sleep(0.05)
                self.fail("The purge never met the worker")

            model = Scripted(deleted)
            with patch.object(worker, "_settle", slowly):
                states = self.work(self.hand(models=model.models()))
            self.assertEqual(waiting[0].result(timeout=5), (1,))
        self.assertIn(states, (["lost"], ["canceled"]))
        self.assertEqual(model.reread, [])
        self.assertEqual([call["outcome"] for call in self.calls()], ["done"])

    def test_a_lost_connection_is_tried_three_times_with_growing_waits(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        down = Scripted(*[WriterDown()] * 3)
        hand = self.hand(models=down.models(), pause=5.0)
        self.assertEqual(self.work(hand), ["retry_wait"])
        waiting = self.row(ident)
        wait = (waiting["retry_at"] - waiting["created_at"]).total_seconds()
        self.assertTrue(3 < wait < 15, wait)
        self.assertEqual(self.read(client, ident)["state"], "queued")
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 2)
        self.assertEqual(self.work(self.hand(models=down.models())), [])
        self.admin.execute("UPDATE tuvi.readings SET retry_at=clock_timestamp()")
        self.assertEqual(self.work(self.hand(models=down.models())), ["retry_wait", "needs_review"])
        self.assertEqual(self.read(client, ident)["reason"], "unavailable")
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 3)
        # Nothing was billed, so nothing is counted.
        self.assertEqual([(c["outcome"], c["cost"]) for c in self.calls()], [("error", 0)] * 3)

    def test_an_answer_that_may_have_been_billed_keeps_its_price(self) -> None:
        client, profile = self.customer()
        self.ask(client, profile)
        model = Scripted(WriterDown(billed=True), good)
        self.assertEqual(self.work(self.hand(models=model.models())), ["retry_wait", "ready"])
        lost, kept, _ = self.calls()
        self.assertEqual((lost["outcome"], kept["outcome"]), ("error", "done"))
        self.assertGreater(lost["cost"], kept["cost"])

    def test_a_worker_that_dies_loses_neither_the_turn_nor_a_paid_answer(self) -> None:
        class Killed(BaseException):
            pass

        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        # Dead while the model was writing. What it cost is unknown, so the worst is assumed.
        model = Scripted(Killed(), good)
        with self.assertRaises(Killed):
            worker.step(self.hand(models=model.models()))
        self.assertEqual(self.read(client, ident)["state"], "running")
        self.assertEqual(self.work(self.hand(models=model.models())), [])
        self.expire()
        # Dead again, after the answer was saved and before it was checked.
        with patch.object(worker, "verify", side_effect=Killed), self.assertRaises(Killed):
            worker.step(self.hand(models=model.models()))
        self.assertEqual(self.row(ident)["state"], "validating")
        self.expire()
        idle = Scripted()
        self.assertEqual(self.work(self.hand(models=idle.models())), ["ready"])
        self.assertEqual((idle.asked, len(idle.reread)), ([], 1))
        phases = [(call["phase"], call["outcome"]) for call in self.calls()]
        self.assertEqual(phases, [("write", "sent"), ("write", "done"), ("reread", "done")])
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 2)

    def expire(self) -> None:
        self.admin.execute(
            "UPDATE tuvi.readings SET lease_until=clock_timestamp()-interval '1 second'"
        )

    def test_a_worker_that_lost_its_lease_cannot_write(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        fast = self.hand()

        def overtaken(call: Call) -> Reply:
            self.expire()
            self.assertEqual(self.work(fast), ["ready"])
            return wrong(call)

        slow = Scripted(overtaken)
        self.assertEqual(worker.step(self.hand(models=slow.models())), "lost")
        self.assertEqual(self.read(client, ident)["state"], "ready")
        self.assertEqual(self.row(ident)["attempt"], 2)
        # Every call was paid for and is on record.
        self.assertEqual([call["outcome"] for call in self.calls()], ["done"] * 3)

    def test_two_workers_share_the_queue(self) -> None:
        self.set(daily_turns=10)
        client, profile = self.customer()
        for owned in (profile, self.save(client, "Hồ sơ hai"), self.save(client, "Hồ sơ ba")):
            for palace in (PALACE, "quan_loc"):
                self.ask(client, owned, palace)
        hands = [self.hand() for _ in range(3)]
        with ThreadPoolExecutor(max_workers=3) as pool:
            states = [state for part in pool.map(self.work, hands) for state in part]
        self.assertEqual(states, ["ready"] * 6)
        self.assertEqual(len(self.calls()), 12)

    def test_a_job_that_always_kills_the_worker_is_given_up(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.admin.execute("UPDATE tuvi.readings SET attempt=3, state='running'")
        self.expire()
        self.assertEqual(self.work(), ["needs_review"])
        self.assertEqual(self.read(client, ident)["reason"], "unavailable")
        self.assertEqual(self.calls(), [])


class StopTest(ReadingCase):
    """The switch, the budget, a withdrawn consent and a revoked book, before and during work."""

    def stopped(self, change: Callable[[TestClient], object], reason: str) -> None:
        """change happens while the model writes. The article it returns is good, and refused."""
        with self.subTest(reason):
            client, profile = self.customer()
            ident = self.ask(client, profile)["id"]

            def meanwhile(call: Call) -> Reply:
                change(client)
                return good(call)

            model = Scripted(meanwhile)
            self.assertEqual(self.work(self.hand(models=model.models())), ["canceled"])
            row = self.row(ident)
            self.assertEqual((row["reason"], row["encrypted_article"]), (reason, None))

    def test_nothing_is_published_after_the_ground_is_gone(self) -> None:
        self.stopped(lambda client: self.allow(client, yes=False), "consent")
        self.stopped(lambda _: self.set(reading_enabled=False), "off")
        self.set(reading_enabled=True)
        self.stopped(
            lambda _: self.change(self.boss, "/sources/sach-gia", revoked=True), "source_revoked"
        )

    def test_a_job_that_may_not_run_makes_no_call(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.set(reading_enabled=False)
        self.assertEqual(self.work(), ["canceled"])
        self.assertEqual(self.read(client, ident)["reason"], "off")
        self.set(reading_enabled=True)
        ident = self.ask(client, profile)["id"]
        self.set(monthly_budget_cents=0)
        self.assertEqual(self.work(), ["canceled"])
        self.assertEqual(self.read(client, ident)["reason"], "budget")
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 3)

    def test_switching_off_ends_what_waits_with_no_worker_there(self) -> None:
        client, profile = self.customer()
        idents = [self.ask(client, profile, palace)["id"] for palace in (PALACE, "quan_loc")]
        body = {"sample": SAMPLE, "palace": PALACE, "model": "gia-lap", "reader": "gia-lap"}
        body |= {"prompt": "cung-2"}
        self.assertEqual(self.boss.post(AI + "/trial", headers=AUTH, json=body).status_code, 202)
        board = self.switch(False)
        # A trial runs with the switch off as well.
        self.assertEqual((board["state"], board["queue"]["waiting"]), ("off", 1))
        for ident in idents:
            stopped = self.read(client, ident)
            self.assertEqual((stopped["state"], stopped["reason"]), ("canceled", "off"))
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 3)
        self.assertEqual(self.work(), ["ready"])
        self.assertEqual(self.switch(True)["month"]["reserved_micro"], 0)
        self.assertEqual(self.work(), [])

    def test_the_switch_catches_a_worker_in_the_middle_of_a_call(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]

        def meanwhile(call: Call) -> Reply:
            self.switch(False)
            return good(call)

        model = Scripted(meanwhile)
        self.assertEqual(self.work(self.hand(models=model.models())), ["lost"])
        row = self.row(ident)
        self.assertEqual((row["state"], row["reason"]), ("canceled", "off"))
        self.assertIsNone(row["encrypted_draft"])
        # The call was made, so it is on the books.
        (call,) = self.calls()
        self.assertEqual(call["outcome"], "done")
        self.assertGreater(call["cost"], 0)

    def test_a_job_nobody_takes_ends_after_half_an_hour(self) -> None:
        client, profile = self.customer()
        fresh, late = (self.ask(client, profile, palace)["id"] for palace in (PALACE, "quan_loc"))
        self.age(late, 31)
        self.assertEqual((self.sweep(), self.sweep()), (1, 0))
        ended = self.read(client, late)
        self.assertEqual((ended["state"], ended["reason"]), ("canceled", "overdue"))
        self.assertEqual(self.row(late)["reserved"], 0)
        self.assertEqual(self.read(client, fresh)["state"], "queued")
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 2)
        self.assertNotEqual(self.ask(client, profile, "quan_loc")["id"], late)

    def test_a_job_somebody_holds_is_left_alone(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.age(ident, 31)
        seen: list[int] = []

        def meanwhile(call: Call) -> Reply:
            seen.append(self.sweep())
            return good(call)

        self.assertEqual(self.work(self.hand(models=Scripted(meanwhile).models())), ["ready"])
        self.assertEqual(seen, [0])
        # One that waits for another attempt, or whose worker died, belongs to nobody.
        for change in (
            "state='retry_wait', retry_at=clock_timestamp()+interval '1 hour'",
            "state='running', lease_until=clock_timestamp()-interval '1 second'",
        ):
            with self.subTest(change):
                other = self.ask(client, profile, "quan_loc")["id"]
                self.age(other, 31)
                self.admin.execute(f"UPDATE tuvi.readings SET {change} WHERE id=%s", (other,))
                self.assertEqual(self.sweep(), 1)
                self.assertEqual(self.row(other)["reason"], "overdue")

    def test_the_regular_sweep_ends_forgotten_jobs(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.age(ident, 31)
        with patch("apps.worker.profile_purge.event") as said:
            ProfilePurge(Settings("test", "b" * 40, "redis", 6379, "")).run()
        self.assertEqual([call.args[1] for call in said.call_args_list], ["readings_ended"])
        self.assertEqual(self.read(client, ident)["reason"], "overdue")

    def test_the_same_words_from_another_book_make_a_new_article(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.work()
        self.server("import", pack=book("sach-gia-hai"))
        packs = {item["source"]: item["id"] for item in self.board(self.boss)["packs"]}
        self.assertEqual(self.publish(self.boss, "thu-2", packs["sach-gia-hai"]).status_code, 201)
        self.change(self.boss, "/sources/sach-gia", revoked=True)
        self.assertEqual(self.read(client, ident)["article"]["claims"], [])
        fresh = self.ask(client, profile)
        self.assertNotEqual(fresh["id"], ident)
        self.assertEqual(self.work(), ["ready"])
        self.assertTrue(self.read(client, fresh["id"])["article"]["claims"])

    def test_a_restored_copy_opens_with_the_library_and_the_ai_off(self) -> None:
        """Books withdrawn and a switch turned off after the backup would be back otherwise."""
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        with self.admin.transaction(force_rollback=True):
            self.admin.execute(
                "CREATE TEMP TABLE deletion_journal(id uuid, owner_id uuid, requested_at timestamptz)"
            )
            staff = self.admin.execute("SELECT 0::bigint, count(*) FROM tuvi.staff_roles")
            rights = staff.fetchone()
            done = self.admin.execute("SELECT * FROM tuvi.close_restore()").fetchone()
            self.assertEqual(done, rights)
            state = self.admin.execute("""
                SELECT (SELECT release_id FROM tuvi.kb_channel), reading_enabled,
                    tuvi.ai_committed() FROM tuvi.ai_settings
            """).fetchone()
            self.assertEqual(state, (None, False, 0))
            self.assertEqual(self.row(ident)["reason"], "off")
            # The releases are still there: one step serves the last one again.
            kept = self.admin.execute("SELECT version FROM tuvi.kb_releases").fetchall()
            self.assertEqual(kept, [("thu-1",)])

    def test_old_articles_stay_when_the_ai_is_off_or_out_of_money(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.work()
        for values in ({"reading_enabled": False}, {"monthly_budget_cents": 0}):
            self.set(**values)
            self.assertIsNotNone(self.read(client, ident)["article"])
            self.assertEqual(self.ask(client, profile, status=200)["id"], ident)

    def test_the_budget_counts_what_is_spent_and_what_may_still_be(self) -> None:
        client, profile = self.customer()
        self.ask(client, profile)
        row = self.admin.execute("SELECT reserved FROM tuvi.readings").fetchone()
        assert row
        reserved = row[0]
        self.assertGreater(reserved, 0)
        # Room for this job and not for a second one like it.
        self.set(monthly_budget_cents=-(-reserved // 10_000))
        refused = self.ask(client, profile, "quan_loc", 503)
        self.assertEqual(refused["code"], "AI_BUDGET_REACHED")
        self.assertEqual(self.work(), ["ready"])
        spent = sum(call["cost"] for call in self.calls())
        self.assertLess(spent, reserved)
        total = self.admin.execute("SELECT tuvi.ai_committed()").fetchone()
        self.assertEqual(total, (spent,))
        # Last month's money does not count.
        self.admin.execute("UPDATE tuvi.llm_calls SET at=at-interval '32 days'")
        self.assertEqual(self.admin.execute("SELECT tuvi.ai_committed()").fetchone(), (0,))

    def test_a_withdrawn_consent_hides_what_was_written(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.work()
        self.allow(client, yes=False)
        self.assertEqual(self.read(client, ident, 403)["code"], "CONSENT_REQUIRED")
        self.assertEqual(self.desk(client, profile)["items"], [])
        exported = self.export(client, profile)
        self.assertEqual((exported["readings"], exported["readings_hidden"]), ([], 1))
        self.allow(client)
        self.assertIsNotNone(self.read(client, ident)["article"])

    def export(self, client: TestClient, profile: str) -> Any:
        path = f"{PROFILES}/{profile}/export"
        reply = client.post(path, headers=AUTH, json={"password": PASSWORD})
        self.assertEqual(reply.status_code, 200, reply.text)
        return checked(reply, PROFILES + "/{id}/export", "post")

    def test_a_revoked_book_leaves_old_articles_and_new_ones(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.work()
        whole = self.read(client, ident)
        self.assertEqual(self.change(self.boss, "/sources/sach-gia", revoked=True).status_code, 200)
        bare = self.read(client, ident)
        self.assertEqual(bare["article"]["claims"], [])
        self.assertEqual(bare["article"]["withdrawn"], len(whole["article"]["claims"]))
        self.assertEqual(bare["evidence"]["statements"], [])
        self.assertTrue(bare["evidence"]["facts"])
        self.assertEqual(self.ask(client, profile, status=409)["code"], "NOT_ENOUGH_EVIDENCE")
        self.assertEqual(
            self.change(self.boss, "/sources/sach-gia", revoked=False).status_code, 200
        )
        self.assertEqual(self.read(client, ident), whole)

    def test_a_statement_an_expert_rejects_goes_with_its_claims(self) -> None:
        # Three statements about this palace, so two are left to write from.
        client, profile = self.customer(**RICH)
        ident = self.ask(client, profile)["id"]
        self.work()
        whole = self.read(client, ident)
        gone = whole["article"]["claims"][0]["statements"][0]
        self.server(
            "review", gone, "rejected", "--reviewer", "Người thử", "--reference",
            "Sách giả, trang 3", "--on", "2026-12-31",
        )  # fmt: skip
        after = self.read(client, ident)
        self.assertGreater(after["article"]["withdrawn"], 0)
        self.assertNotIn(gone, json.dumps(after))
        # The evidence is different now, so a new article may be asked for.
        self.assertNotEqual(self.ask(client, profile)["id"], ident)

    def test_a_deleted_profile_takes_its_readings_along(self) -> None:
        client, profile = self.customer()
        self.ask(client, profile)
        self.work()
        self.ask(client, profile, "quan_loc")
        impact = client.get(f"{PROFILES}/{profile}/impact")
        self.assertEqual(checked(impact, PROFILES + "/{id}/impact", "get")["readings"], 2)
        exported = self.export(client, profile)
        self.assertEqual(len(exported["readings"]), 2)
        deleted = client.request(
            "DELETE", f"{PROFILES}/{profile}", headers=AUTH, json={"password": PASSWORD}
        )
        self.assertEqual(deleted.status_code, 202)
        # Between the request and the clean-up nothing new is written about it.
        self.assertEqual(self.work(), ["canceled"])
        self.assertEqual(client.get(f"{PROFILES}/{profile}/readings").status_code, 404)
        with self.connect("tuvi_worker") as db:
            db.execute("SELECT tuvi.purge_profile_batch()")
        self.assertEqual(self.admin.execute("SELECT count(*) FROM tuvi.readings").fetchone(), (0,))
        # The money stays on record, tied to nobody.
        self.assertEqual([call["reading_id"] for call in self.calls()], [None, None])


class PrivacyTest(ReadingCase):
    def test_nothing_stored_in_clear_tells_one_birth_from_another(self) -> None:
        """The books lie in the same database and births are few enough to try them all.

        So a mark needs the key, and a size may not tell which quotations were chosen.
        """
        client, profile = self.customer(**SOLAR)
        other = self.save(client, "Hồ sơ hai", **SOLAR | {"date": "1991-03-15"})
        rows = [self.row(self.ask(client, owned)["id"]) for owned in (profile, other)]
        key = self.hand().key
        packs = []
        for row in rows:
            found = self.admin.execute(
                "SELECT tuvi.profile_decrypt(%s,%s)", (row["encrypted_pack"], key)
            ).fetchone()
            assert found
            packs.append(json.loads(found[0]))
        self.assertNotEqual(*(len(message(pack).encode()) for pack in packs))
        for row, pack in zip(rows, packs, strict=True):
            asked = [row["model"], row["prompt"], message(pack)]
            self.assertNotEqual(row["fingerprint"], sha256(json.dumps(asked).encode()).hexdigest())
        self.assertEqual(*(len(row["encrypted_pack"]) for row in rows))
        self.assertEqual(*(row["reserved"] for row in rows))
        self.assertEqual(self.work(), ["ready", "ready"])
        sizes = {(call["phase"], call["input_tokens"]) for call in self.calls()}
        self.assertEqual(len(sizes), 2)

    def test_the_database_holds_no_readable_word_of_a_reading(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        model = Scripted(wrong, good)
        seen: list[bytes] = []

        def spy(call: Call) -> Reply:
            seen.append(b"".join(bytes(v) for v in self.row(ident).values() if type(v) is bytes))
            return wrong(call)

        model.answers[0] = spy
        self.work(self.hand(models=model.models()))
        shown = self.read(client, ident)
        self.assertTrue(shown["simulated"])
        words = [
            shown["article"]["claims"][0]["interpretation"][:30],
            shown["evidence"]["statements"][0]["quote"][:20],
            "Cung Mệnh",
        ]
        dump = "\n".join(
            str(row)
            for table in ("readings", "llm_calls")
            for row in self.admin.execute(f"SELECT t::text FROM tuvi.{table} t").fetchall()
        )
        for word in words:
            self.assertNotIn(word, dump)
            self.assertNotIn(word.encode().hex(), dump)
            self.assertNotIn(word.encode(), seen[0])
        # What left for the model names nobody.
        for call in (*model.asked, *model.reread):
            for private in ("QA_PRIVATE_NAME", profile, ident, "example.test"):
                self.assertNotIn(private, call.system + call.content)
            self.assertNotRegex(call.content, r"(19|20)\d\d-\d\d")

    def test_each_role_can_do_its_own_part_only(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.work()
        denied: Iterable[tuple[str, str]] = (
            ("tuvi_api", "UPDATE tuvi.readings SET state='ready'"),
            ("tuvi_api", "DELETE FROM tuvi.readings"),
            ("tuvi_api", "INSERT INTO tuvi.readings(state) VALUES ('ready')"),
            ("tuvi_api", "INSERT INTO tuvi.readings(encrypted_article) VALUES ('')"),
            ("tuvi_api", "INSERT INTO tuvi.llm_calls(model) VALUES ('x')"),
            ("tuvi_api", "DELETE FROM tuvi.llm_calls"),
            ("tuvi_worker", "SELECT * FROM tuvi.profiles"),
            ("tuvi_worker", "SELECT * FROM tuvi.profile_consents"),
            ("tuvi_worker", "INSERT INTO tuvi.readings(palace) VALUES ('menh')"),
            ("tuvi_worker", "UPDATE tuvi.readings SET owner_id=owner_id"),
            ("tuvi_worker", "DELETE FROM tuvi.readings"),
            ("tuvi_worker", "UPDATE tuvi.ai_settings SET reading_enabled=true"),
            ("tuvi_worker", "DELETE FROM tuvi.llm_calls"),
            ("tuvi_worker", "SELECT * FROM tuvi.close_restore()"),
            ("tuvi_api", "SELECT * FROM tuvi.close_restore()"),
            ("tuvi_backup", "UPDATE tuvi.readings SET state='ready'"),
        )
        for role, sql in denied:
            with (
                self.subTest(role=role, sql=sql),
                self.connect(role) as db,
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
            ):
                db.execute(sql)
        with self.connect("tuvi_worker") as db, self.assertRaises(psycopg.errors.RaiseException):
            db.execute("UPDATE tuvi.readings SET problems='{}' WHERE id=%s", (ident,))
        # Nor does what an article rests on, from the moment it is asked for.
        self.ask(client, profile, "quan_loc")
        for change in ("encrypted_pack=''", "palace='menh'"):
            with (
                self.connect("tuvi_worker") as db,
                self.assertRaisesRegex(psycopg.errors.RaiseException, "rests on"),
            ):
                db.execute(f"UPDATE tuvi.readings SET {change} WHERE finished_at IS NULL")
        with self.connect("tuvi_backup") as db:
            for table in ("readings", "llm_calls", "ai_settings"):
                db.execute(f"SELECT * FROM tuvi.{table}")

    def test_a_failed_statement_of_the_worker_stays_out_of_the_log(self) -> None:
        marker = "QA_PRIVATE_DRAFT"
        with self.connect("tuvi_worker") as db, self.assertRaises(psycopg.errors.DivisionByZero):
            for option in ("log_parameter_max_length", "log_parameter_max_length_on_error"):
                self.assertEqual(db.execute(f"SHOW {option}").fetchone(), ("0",))
            db.execute("SELECT %s::text, 1/0", (marker,))
        self.assertNotIn(marker, (Path(self.socket) / "log").read_text())

    def test_a_real_model_can_be_chosen_only_where_it_is_turned_on(self) -> None:
        def names(client: TestClient) -> set[str]:
            return {item["id"] for item in client.get(AI).json()["models"] if not item["simulated"]}

        self.assertEqual(names(self.boss), set())
        with patch.dict(os.environ, {"WRITER_ENABLED": "1"}):
            later = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
        later.cookies = self.boss.cookies
        self.assertEqual(names(later), {"gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra"})
        client, profile = self.customer()
        customer = self.enterContext(TestClient(later.app, base_url="https://testserver"))
        customer.cookies = client.cookies
        # A program that finds no faults may not read for a real writer.
        self.set(model="gpt-6.3-astra")
        self.assertEqual(self.desk(customer, profile)["state"], "off")
        self.set(reader="gpt-6.2-sol")
        # The setting outlives the switch, and then nobody is promised an article.
        self.assertEqual(self.desk(client, profile)["state"], "off")
        board = self.desk(customer, profile)
        self.assertEqual((board["state"], board["simulated"]), ("on", False))

    def test_the_log_says_why_a_provider_gave_nothing(self) -> None:
        client, profile = self.customer()
        self.ask(client, profile)
        with patch.object(worker, "event") as event:
            self.work(self.hand(models=Scripted(WriterDown(why="http_402"), good).models()))
        event.assert_called_once_with("readings", "provider_http_402")

    def test_an_answer_past_the_limit_is_billed_as_it_was(self) -> None:
        client, profile = self.customer()
        self.ask(client, profile)
        long = Reply("done", "{}", 1000, 50_000)
        self.work(self.hand(models=Scripted(long, good).models()))
        first = self.calls()[0]
        self.assertEqual((first["output_tokens"], first["cost"]), (50_000, 251_000))

    def test_a_simulated_article_says_so_after_its_model_is_gone(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.work()
        with patch.dict(MODELS, clear=True):
            later = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
        later.cookies = client.cookies
        self.assertEqual(self.desk(later, profile)["state"], "off")
        self.assertTrue(self.read(later, ident)["simulated"])

    def test_the_wrong_key_gives_up_instead_of_guessing(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile)["id"]
        self.assertEqual(
            self.work(self.hand(key="0" * 64)), ["retry_wait", "retry_wait", "needs_review"]
        )
        self.assertEqual(self.read(client, ident)["reason"], "unavailable")
        self.assertEqual(self.calls(), [])


class StaffTest(ReadingCase):
    CHANGE = {
        "enabled": True, "model": "gia-lap-sua", "reader": "gia-lap-soat", "prompt": "cung-2",
        "max_tokens": 2000,
        "timeout_seconds": 30, "monthly_budget_cents": 500, "daily_turns": 5,
        "chat_enabled": True, "daily_questions": 7,
        "revision": 1, "reason": "Bộ thử",
    }  # fmt: skip

    def ai(self, client: TestClient) -> Any:
        reply = client.get(AI)
        self.assertEqual(reply.status_code, 200, reply.text)
        return checked(reply, AI, "get")

    def put(self, client: TestClient, status: int = 200, **changes: Any) -> Any:
        reply = client.put(AI, headers=AUTH, json={**self.CHANGE, **changes})
        self.assertEqual(reply.status_code, status, (changes, reply.text))
        return reply.json()

    def test_settings_are_changed_by_admins_one_at_a_time(self) -> None:
        editor = self.member("editor")
        self.assertEqual(self.ai(editor)["settings"]["model"], "gia-lap")
        self.put(editor, 403)
        self.assertEqual(self.member("support").get(AI).status_code, 403)
        board = self.put(self.boss)
        want = {key: value for key, value in self.CHANGE.items() if key != "reason"}
        got = {key: value for key, value in board["settings"].items() if key != "changed_at"}
        self.assertEqual(got, want | {"revision": 2})
        self.assertEqual(self.put(self.boss, 409)["code"], "SETTINGS_CHANGED")
        trail = self.admin.execute(
            "SELECT action, object, reason FROM tuvi.audit_log WHERE action LIKE 'ai.%'"
        ).fetchall()
        self.assertEqual(len(trail), 1)
        self.assertEqual((trail[0][0], trail[0][2]), ("ai.settings", "Bộ thử"))
        self.assertIn("gia-lap-sua", trail[0][1])
        for bad in (
            {"model": "claude-khong-co"},
            {"reader": "claude-khong-co"},
            {"reader": "gpt-6.2-sol"},
            {"prompt": "cung-0"},
            {"max_tokens": 499},
            {"max_tokens": 16001},
            {"timeout_seconds": 9},
            {"monthly_budget_cents": -1},
            {"monthly_budget_cents": 1.5},
            {"daily_turns": 101},
            {"enabled": 1},
            {"reason": ""},
        ):
            self.put(self.boss, 422, **{"revision": 2, **bad})

    def test_a_trial_needs_no_customer_and_shows_what_went_wrong(self) -> None:
        self.set(reading_enabled=False)
        body = {"sample": SAMPLE, "palace": PALACE, "model": "gia-lap-sai", "reader": "gia-lap"}
        body |= {"prompt": "cung-2"}
        self.assertEqual(
            self.member("editor").post(AI + "/trial", headers=AUTH, json=body).status_code, 403
        )
        reply = self.boss.post(AI + "/trial", headers=AUTH, json=body)
        self.assertEqual(reply.status_code, 202, reply.text)
        (trial,) = reply.json()["trials"]
        self.assertEqual((trial["state"], trial["sample"], trial["calls"]), ("queued", SAMPLE, 0))
        again = self.boss.post(AI + "/trial", headers=AUTH, json=body)
        self.assertEqual((again.status_code, again.json()["code"]), (409, "TRIAL_RUNNING"))
        self.assertEqual(self.work(), ["needs_review"])
        (trial,) = self.ai(self.boss)["trials"]
        self.assertEqual((trial["reason"], trial["calls"]), ("failed_check", 2))
        self.assertIn("2031", trial["draft"])
        self.assertIn("absolute", {problem["code"] for problem in trial["problems"]})
        self.assertGreater(trial["cost_micro"], 0)

        good_one = self.boss.post(AI + "/trial", headers=AUTH, json=body | {"model": "gia-lap"})
        self.assertEqual(good_one.status_code, 202)
        self.assertEqual(self.work(), ["ready"])
        board = self.ai(self.boss)
        self.assertEqual([item["state"] for item in board["trials"]], ["ready", "needs_review"])
        self.assertTrue(board["trials"][0]["article"]["claims"])
        self.assertEqual(board["month"]["calls"], 4)
        # Trials are not customers.
        self.assertEqual(board["week"]["ready"], 0)
        for bad in (
            body | {"sample": 0},
            body | {"sample": 241},
            body | {"palace": "than"},
            body | {"model": "x"},
            body | {"reader": "x"},
        ):
            reply = self.boss.post(AI + "/trial", headers=AUTH, json=bad)
            self.assertEqual(reply.status_code, 422, bad)
        none = self.boss.post(AI + "/trial", headers=AUTH, json=body | {"palace": "tat_ach"})
        self.assertEqual((none.status_code, none.json()["code"]), (409, "NOT_ENOUGH_EVIDENCE"))
        self.set(monthly_budget_cents=0)
        poor = self.boss.post(AI + "/trial", headers=AUTH, json=body)
        self.assertEqual((poor.status_code, poor.json()["code"]), (503, "AI_BUDGET_REACHED"))

    def test_a_trial_shows_what_the_reader_found(self) -> None:
        body = {"sample": SAMPLE, "palace": PALACE, "model": "gia-lap", "reader": "gia-lap-soat"}
        body |= {"prompt": "cung-2"}
        self.assertEqual(self.boss.post(AI + "/trial", headers=AUTH, json=body).status_code, 202)
        # Two claims at first and after the repair, and one of them faulty: too little is left.
        self.assertEqual(self.work(), ["needs_review"])
        (trial,) = self.ai(self.boss)["trials"]
        self.assertEqual((trial["reader"], trial["calls"]), ("gia-lap-soat", 4))
        found = [(item["code"], item["at"]) for item in trial["problems"]]
        self.assertEqual(found, [("reread_opposite", "claims.0")])
        self.assertIsNone(trial["article"])

    def tried(self, model: Scripted) -> Any:
        body = {"sample": SAMPLE, "palace": PALACE, "model": "gia-lap", "reader": "gia-lap"}
        body |= {"prompt": "cung-2"}
        self.assertEqual(self.boss.post(AI + "/trial", headers=AUTH, json=body).status_code, 202)
        self.work(self.hand(models=model.models()))
        return self.ai(self.boss)["trials"][0]

    def test_a_trial_shows_what_became_of_a_doubt(self) -> None:
        def found(trial: Any) -> list[tuple[str, str]]:
            return [(item["code"], item["at"]) for item in trial["problems"]]

        held = self.tried(Scripted(doubtful, read=[weighing(None)] * 3))
        self.assertEqual((held["state"], held["reason"]), ("needs_review", "failed_check"))
        self.assertEqual(found(held), [("doubt_money", "claims.0.advice")])
        self.assertIn("mua nhà", held["problems"][0]["detail"])
        passed = self.tried(Scripted(doubtful, read=[weighing(False)]))
        self.assertEqual(passed["state"], "ready")
        self.assertEqual(found(passed), [("cleared_money", "claims.0.advice")])
        shared = self.tried(Scripted(doubtful, doubtful, read=[weighing(True)] * 2))
        self.assertEqual(shared["state"], "needs_review")
        self.assertEqual(found(shared), [("money", "claims.0")])

    def test_a_review_from_before_the_stamps_is_still_shown(self) -> None:
        trial = self.tried(Scripted(good, good, read=[faulty(0), faulty(0)]))
        self.assertEqual([item["code"] for item in trial["problems"]], ["reread_opposite"])
        self.admin.execute("ALTER TABLE tuvi.readings DISABLE TRIGGER USER")
        self.store(trial["id"], lambda review: str(json.loads(review)["answer"]))
        self.admin.execute("ALTER TABLE tuvi.readings ENABLE TRIGGER USER")
        self.assertEqual(self.ai(self.boss)["trials"][0]["problems"], trial["problems"])

    def test_the_board_counts_doubts_raised_and_cleared(self) -> None:
        self.set(daily_turns=10)
        client, profile = self.customer()
        for palace, broken in ((PALACE, False), ("quan_loc", True)):
            self.ask(client, profile, palace)
            model = Scripted(doubtful, good, read=[weighing(broken), weighing(False)])
            self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        board = self.ai(self.boss)
        counted = {item["code"]: item["count"] for item in board["week"]["problems"]}
        self.assertEqual(counted, {"doubt_money": 2, "cleared_money": 1, "money": 1})
        self.assertNotIn(UNSURE, json.dumps(board, ensure_ascii=False))

    def test_the_board_says_what_a_customer_meets(self) -> None:
        """Well below the budget, yet with no room for one more article, nobody gets in."""
        client, profile = self.customer()
        self.set(monthly_budget_cents=4, max_tokens=8000)
        self.assertEqual(self.ask(client, profile, status=503)["code"], "AI_BUDGET_REACHED")
        for person in (self.boss.get(AI).json(), self.desk(client, profile)):
            self.assertEqual(person["state"], "budget")
        self.assertEqual(self.ai(self.boss)["month"]["spent_micro"], 0)

    def test_a_board_that_is_asked_again_does_not_check_a_draft_again(self) -> None:
        body = {"sample": SAMPLE, "palace": PALACE, "model": "gia-lap-sai", "reader": "gia-lap"}
        body |= {"prompt": "cung-2"}
        self.boss.post(AI + "/trial", headers=AUTH, json=body)
        self.work()
        first = self.ai(self.boss)["trials"]
        self.assertTrue(first[0]["problems"])
        with patch("src.adapters.readings.verify", side_effect=AssertionError):
            self.assertEqual(self.ai(self.boss)["trials"], first)

    def test_the_board_counts_money_waiting_work_and_reasons(self) -> None:
        self.set(daily_turns=10)
        client, profile = self.customer()
        self.ask(client, profile)
        board = self.ai(self.boss)
        self.assertEqual(board["state"], "on")
        self.assertEqual((board["queue"]["waiting"], board["queue"]["running"]), (1, 0))
        self.assertGreaterEqual(board["queue"]["oldest_seconds"], 0)
        self.assertGreater(board["month"]["reserved_micro"], 0)
        self.assertEqual(board["month"]["spent_micro"], 0)
        self.work(self.hand(models=Scripted(wrong, good).models()))
        self.ask(client, profile, "quan_loc")
        self.work(self.hand(models=Scripted(wrong, wrong).models()))
        board = self.ai(self.boss)
        week = board["week"]
        self.assertEqual((week["ready"], week["repaired"], week["needs_review"]), (1, 1, 1))
        self.assertEqual(week["reasons"], [{"code": "failed_check", "count": 1}])
        self.assertIn("absolute", {item["code"] for item in week["problems"]})
        self.assertIsNotNone(week["median_seconds"])
        self.assertEqual(board["month"]["reserved_micro"], 0)
        self.assertEqual(board["month"]["spent_micro"], sum(call["cost"] for call in self.calls()))
        self.assertEqual(board["queue"], {"waiting": 0, "running": 0, "oldest_seconds": None})
        self.assertNotIn("QA_PRIVATE", json.dumps(board, ensure_ascii=False))


class ProcessTest(ReadingCase):
    def test_the_worker_process_starts_with_its_own_secrets_only(self) -> None:
        key = reading_key((Path(self.socket) / "profile_key").read_text().strip())
        (Path(self.socket) / "reading_key").write_text(key + "\n")
        environment = {"READING_ALIVE": str(Path(self.socket) / "alive")}
        with patch.dict(os.environ, environment):
            desk = worker.Desk.load()
            self.assertEqual((desk.key, desk.environment), (key, "test"))
            client, profile = self.customer()
            ident = self.ask(client, profile)["id"]
            stop = Event()
            with patch.object(worker, "event", lambda *parts, **more: stop.set()):
                worker.run(desk, stop)
            self.assertEqual(self.read(client, ident)["state"], "ready")
            self.assertTrue((Path(self.socket) / "alive").is_file())
        self.assertFalse(desk.real)
        # Turned on without a key it does not start, and with one it knows the real models.
        real = {"WRITER_ENABLED": "1", "WRITER_URL": "https://api.example.test/v1"}
        with patch.dict(os.environ, real):
            with self.assertRaisesRegex(ValueError, "writer_key"):
                worker.Desk.load()
            (Path(self.socket) / "writer_key").write_text("k" * 40 + "\n")
            self.assertTrue(worker.Desk.load().real)
        with patch.dict(os.environ, real | {"WRITER_ENABLED": "yes"}):
            with self.assertRaisesRegex(ValueError, "WRITER_ENABLED"):
                worker.Desk.load()
        for name in ("worker", "reading_key"):
            path = Path(self.socket) / name
            kept = path.read_text()
            path.write_text("short")
            with self.subTest(name), self.assertRaises(ValueError):
                worker.Desk.load()
            path.write_text(kept)
