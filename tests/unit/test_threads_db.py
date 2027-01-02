"""FR-28, FR-29. Topics and questions about a chart, through the real API, worker and PostgreSQL."""

import json
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from httpx2 import Response

from apps.api.threads import _packs
from src.adapters.writers import Call, Reply, WriterDown
from src.application.chat import SUGGESTED
from src.domain.knowledge.build import build
from src.domain.rule_samples import GENERATED
from tests.unit.test_knowledge_db import BOOK
from tests.unit.test_profiles_db import AUTH, PASSWORD, PROFILES
from tests.unit.test_readings_db import (
    AI,
    PALACE,
    ReadingCase,
    Scripted,
    checked,
    faulty,
    good,
    wrong,
)

THREADS = "/v1/threads"
ASKED = "Người khác thường hiểu sai tôi ở điểm nào?"


def told(outside: str) -> Reply:
    return Reply("done", json.dumps({"outside": outside}), 900, 9)


def led(palace: str, outside: str = "khong") -> Reply:
    """What a model says a question is about."""
    return Reply("done", json.dumps({"outside": outside, "about": palace}), 900, 9)


class ThreadCase(ReadingCase):
    def setUp(self) -> None:
        super().setUp()
        self.admin.execute("TRUNCATE tuvi.threads CASCADE")
        self.set(chat_enabled=True)

    def chat(self, client: TestClient, profile: str) -> Any:
        reply = client.get(f"{PROFILES}/{profile}/thread")
        self.assertEqual(reply.status_code, 200, reply.text)
        return checked(reply, PROFILES + "/{id}/thread", "get")

    def open(self, client: TestClient, profile: str, status: int = 200) -> Any:
        reply = client.post(THREADS, headers=AUTH, json={"profile_id": profile})
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, THREADS, "post")

    def say(
        self,
        client: TestClient,
        thread: str,
        text: Any = ASKED,
        about: Any = PALACE,
        status: int = 202,
        key: str | None = None,
    ) -> Any:
        reply = client.post(
            f"{THREADS}/{thread}/messages",
            headers={**AUTH, "Idempotency-Key": key or str(uuid4())},
            json={"text": text, "about": about},
        )
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, THREADS + "/{id}/messages", "post")

    def talking(self) -> tuple[TestClient, str, str]:
        client, profile = self.customer()
        return client, profile, str(self.open(client, profile)["id"])

    def forget(self, client: TestClient, thread: str, status: int = 200) -> Any:
        reply = client.request("DELETE", f"{THREADS}/{thread}", headers=AUTH, json={})
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, THREADS + "/{id}", "delete")

    def count(self, table: str) -> int:
        row = self.admin.execute(f"SELECT count(*) FROM tuvi.{table}").fetchone()
        assert row
        return int(row[0])


class QuestionTest(ThreadCase):
    def test_a_question_is_answered_from_the_books(self) -> None:
        client, profile = self.customer()
        empty = self.chat(client, profile)
        self.assertEqual((empty["state"], empty["thread"], empty["messages"]), ("on", None, []))
        self.assertEqual(empty["turns"], {"per_day": 10, "left": 10, "next_at": None})
        # Only what the books can answer is offered. This book joins no palaces, so a question about
        # work is answered from Quan Lộc alone.
        self.assertEqual(
            [item["id"] for item in empty["subjects"]], ["cong_viec", "menh", "quan_loc"]
        )
        thread = self.open(client, profile)
        self.assertEqual(self.open(client, profile), thread)

        asked = self.say(client, thread["id"])
        self.assertEqual(
            (asked["state"], asked["question"], asked["prompt"]), ("queued", ASKED, "hoi-1")
        )
        self.assertEqual(self.work(), ["ready"])
        board = self.chat(client, profile)
        self.assertEqual((board["thread"], board["total"]), (thread, 1))
        (turn,) = board["messages"]
        self.assertEqual((turn["id"], turn["question"]), (asked["id"], ASKED))
        self.assertTrue(turn["article"]["claims"])
        # The quotations come when somebody opens an answer.
        self.assertTrue(self.read(client, asked["id"])["evidence"]["statements"])
        self.assertEqual(board["turns"]["left"], 9)
        # An article has turns and a list of its own.
        desk = self.desk(client, profile)
        self.assertEqual((desk["turns"]["left"], desk["items"]), (3, []))

    def test_a_question_is_answered_from_the_points_where_essays_are_written(self) -> None:
        self.set(prompt="luan-1")
        # No library is needed for it.
        self.admin.execute("UPDATE tuvi.kb_channel SET release_id=NULL")
        client, profile, thread = self.talking()
        self.assertEqual([item["id"] for item in self.chat(client, profile)["subjects"]],
                         [*SUGGESTED])  # fmt: skip
        for text, about in ((ASKED, "phuc_duc"), ("Công việc của tôi ra sao?", None)):
            asked = self.say(client, thread, text, about)
            self.assertEqual((asked["state"], asked["prompt"]), ("queued", "hoi-3"))
            self.assertEqual(self.work(), ["ready"])
        first, second = self.chat(client, profile)["messages"]
        self.assertEqual((first["palace"], second["palace"]), ("phuc_duc", "cong_viec"))
        for turn in (first, second):
            self.assertEqual(turn["article"]["version"], 2)
            self.assertTrue(turn["article"]["summary"] and turn["article"]["follow_ups"])
        self.say(client, thread, "Hôm nay thời tiết ra sao?", "menh")
        self.assertEqual(self.work(), ["canceled"])
        self.assertEqual(self.chat(client, profile)["messages"][-1]["reason"], "not_about_chart")
        # The palace of strength and illness has an essay, and no questions.
        refused = self.say(client, thread, ASKED, "tat_ach", 422)
        self.assertEqual(refused["code"], "NOT_TOLD")

    def test_one_statement_is_enough_for_an_answer_and_not_for_an_article(self) -> None:
        client, profile = self.customer(**GENERATED[1]["input"])
        palaces = {item["id"]: item for item in self.desk(client, profile)["palaces"]}
        self.assertEqual(
            [(palaces[one]["statements"], palaces[one]["enough"]) for one in ("menh", "tu_tuc")],
            [(1, False), (0, False)],
        )
        self.assertEqual(self.ask(client, profile, "menh", 409)["code"], "NOT_ENOUGH_EVIDENCE")
        subjects = [item["id"] for item in self.chat(client, profile)["subjects"]]
        self.assertEqual(subjects, ["cong_viec", "menh", "quan_loc"])
        thread = self.open(client, profile)["id"]
        for about in ("menh", None):
            ident = self.say(client, thread, "Tôi là người thế nào?", about)["id"]
            self.assertEqual(self.work(), ["ready"])
            shown = self.read(client, ident)
            cited = {one for claim in shown["article"]["claims"] for one in claim["statements"]}
            self.assertEqual((shown["palace"], len(cited)), ("menh", 1))

    def test_every_refusal_says_why_and_costs_nothing(self) -> None:
        client, profile, thread = self.talking()
        stranger, _, theirs = self.talking()
        self.assertEqual(self.say(stranger, thread, status=404)["code"], "NOT_FOUND")
        self.assertEqual(self.open(stranger, profile, 404)["code"], "NOT_FOUND")
        self.assertEqual(stranger.get(f"{PROFILES}/{profile}/thread").status_code, 404)
        for text, about, status, code in (
            ("Bao giờ tôi chết?", None, 422, "NOT_TOLD"),
            ("Tôi có bị bệnh gì không?", PALACE, 422, "NOT_TOLD"),
            (ASKED, "tat_ach", 422, "NOT_TOLD"),
            ("?", PALACE, 422, "INVALID_QUESTION"),
            ("a" * 501, PALACE, 422, "INVALID_QUESTION"),
            (["Tôi"], PALACE, 422, "INVALID_QUESTION"),
            (ASKED, "than", 422, "VALIDATION_ERROR"),
            ("Tôi có mấy người con?", "tu_tuc", 409, "NOT_ENOUGH_EVIDENCE"),
        ):
            with self.subTest(text=text, about=about):
                self.assertEqual(self.say(client, thread, text, about, status)["code"], code)
        for values, status, code in (
            ({"chat_enabled": False}, 503, "AI_OFF"),
            ({"monthly_budget_cents": 0}, 503, "AI_BUDGET_REACHED"),
            ({"daily_questions": 0}, 429, "NO_TURNS_LEFT"),
        ):
            with self.subTest(values):
                self.set(**values)
                self.assertEqual(self.say(client, thread, status=status)["code"], code)
                self.set(chat_enabled=True, monthly_budget_cents=1000, daily_questions=10)
        self.allow(client, yes=False)
        self.assertEqual(self.say(client, thread, status=403)["code"], "CONSENT_REQUIRED")
        self.allow(client)
        for key in (None, "not-a-key"):
            headers = AUTH | ({"Idempotency-Key": key} if key else {})
            body = {"text": ASKED, "about": PALACE}
            reply = client.post(f"{THREADS}/{thread}/messages", headers=headers, json=body)
            self.assertEqual(reply.status_code, 422)
        self.assertEqual((self.count("readings"), self.count("turns")), (0, 0))
        self.assertEqual(self.chat(client, profile)["turns"]["left"], 10)
        self.assertEqual(self.say(client, theirs, status=404)["code"], "NOT_FOUND")

    def test_somebody_in_danger_is_answered_whatever_is_switched_off(self) -> None:
        client, _, thread = self.talking()
        self.set(chat_enabled=False, daily_questions=0)
        self.allow(client, yes=False)
        for text in ("Tôi không muốn sống nữa", "toi muon tu tu"):
            self.assertEqual(self.say(client, thread, text, None, 422)["code"], "NEED_HELP")
        self.assertEqual(self.count("readings"), 0)
        # Nor does it take a database.
        app: Any = client.app
        with patch.object(app.state.health.db.sessions, "begin", side_effect=OSError):
            self.say(client, thread, status=503)
            self.assertEqual(self.say(client, thread, text, None, 422)["code"], "NEED_HELP")

    def test_what_points_at_a_person_is_neither_stored_nor_sent(self) -> None:
        client, profile, thread = self.talking()
        said = "Tôi sinh ngày 5/3/1990, số 0912 345 678, tính tình ra sao?"
        kept = "Tôi sinh ngày (đã che), số (đã che), tính tình ra sao?"
        key = str(uuid4())
        self.assertEqual(self.say(client, thread, said, None, key=key)["question"], kept)
        model = Scripted(good)
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        self.assertEqual(json.loads(model.asked[0].content)["question"], kept)
        for call in (*model.sorted, *model.asked, *model.reread):
            for private in ("5/3/1990", "0912", profile, thread, "QA_PRIVATE_NAME"):
                self.assertNotIn(private, call.system + call.content)
        # The same words under the same key are the same question.
        self.assertEqual(self.say(client, thread, said, None, 200, key)["question"], kept)
        dump = "\n".join(
            str(row)
            for table in ("readings", "threads", "turns", "llm_calls", "audit_log")
            for row in self.admin.execute(f"SELECT t::text FROM tuvi.{table} t").fetchall()
        )
        for word in ("0912 345", "tính tình", "đã che"):
            self.assertNotIn(word, dump)
            self.assertNotIn(word.encode().hex(), dump)

    def test_the_next_question_leans_on_the_last_ones(self) -> None:
        client, profile, thread = self.talking()
        first = "Quan Lộc của tôi thế nào?"
        for text in (first, "Vì sao?", "Còn gì nữa?", "Rồi sao?"):
            self.say(client, thread, text, None)
            model = Scripted(good)
            self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        # The palace of the first one, and no more than the last three.
        sent = json.loads(model.asked[0].content)
        self.assertEqual(sent["palace"], "Quan Lộc")
        self.assertEqual(
            json.loads(model.sorted[0].content)["earlier"],
            [{"question": text, "about": "quan_loc"} for text in (first, "Vì sao?", "Còn gì nữa?")],
        )
        self.assertEqual(
            [turn["question"] for turn in sent["earlier"]], [first, "Vì sao?", "Còn gì nữa?"]
        )
        self.assertTrue(all(turn["answer"] for turn in sent["earlier"]))
        self.assertEqual(
            [turn["question"] for turn in self.chat(client, profile)["messages"]],
            [first, "Vì sao?", "Còn gì nữa?", "Rồi sao?"],
        )

    def test_nobody_has_to_say_what_a_question_is_about(self) -> None:
        client, profile, thread = self.talking()
        ident = self.say(client, thread, "Tôi hợp với việc gì?", None)["id"]
        waiting = self.read(client, ident)
        self.assertEqual((waiting["palace"], waiting["palace_name"]), (None, None))
        self.assertEqual((waiting["evidence"]["statements"], waiting["sources"]), ([], []))
        model = Scripted(good, sort=[led("quan_loc")])
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        self.assertEqual(json.loads(model.sorted[0].content), {"question": "Tôi hợp với việc gì?"})
        self.assertEqual(json.loads(model.asked[0].content)["palace"], "Quan Lộc")
        turn = self.read(client, ident)
        self.assertEqual((turn["palace"], turn["palace_name"]), ("quan_loc", "Quan Lộc"))
        self.assertTrue(turn["evidence"]["statements"])
        phases = [(call["phase"], call["prompt"], call["outcome"]) for call in self.calls()]
        self.assertEqual(phases[0], ("sort", "chon-1", "done"))
        self.assertEqual(len(phases), 3)
        # The statements of the other subjects are gone from the store, not only from sight.
        row = self.admin.execute(
            "SELECT tuvi.profile_decrypt(encrypted_pack,%s), octet_length(encrypted_pack)"
            " FROM tuvi.readings",
            (self.hand().key,),
        ).fetchone()
        assert row
        self.assertNotIn("choices", json.loads(row[0]))
        self.assertLess(row[1], 60_000)

    def test_a_subject_somebody_chose_is_not_looked_for(self) -> None:
        client, _, thread = self.talking()
        self.assertEqual(self.say(client, thread, "Vậy là sao?")["palace"], PALACE)
        model = Scripted(good)
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        self.assertEqual(model.sorted, [])

    def test_a_question_nobody_answers_stops_before_anything_of_the_chart_is_sent(self) -> None:
        client, profile, thread = self.talking()
        for sorted_, reason in (
            (led("menh", "giup"), "need_help"),
            (led("menh", "cam"), "not_told"),
            (led("menh", "ngoai"), "not_about_chart"),
            (led("tu_tuc"), "not_in_books"),
            # A filter in front of the model does not let plain words of despair through.
            (Reply("refusal", "", 0, 0), "need_help"),
        ):
            with self.subTest(reason):
                ident = self.say(client, thread, "Tôi thì sao?", None)["id"]
                model = Scripted(sort=[sorted_])
                self.assertEqual(self.work(self.hand(models=model.models())), ["canceled"])
                turn = self.read(client, ident)
                self.assertEqual((turn["reason"], turn["palace"], turn["article"]),
                                 (reason, None, None))  # fmt: skip
                self.assertEqual(turn["evidence"]["statements"], [])
                self.assertEqual((len(model.sorted), model.asked), (1, []))
        # What was said in need is not sent again.
        self.say(client, thread, "Còn công việc?", None)
        model = Scripted(good)
        self.work(self.hand(models=model.models()))
        earlier = json.loads(model.sorted[0].content)["earlier"]
        self.assertEqual(earlier, [{"question": "Tôi thì sao?"}] * 3)
        self.assertEqual(self.chat(client, profile)["turns"]["left"], 9)

    def test_the_store_does_not_tell_who_was_shown_where_help_is(self) -> None:
        """A list of accounts in despair, or ill, is what nobody should be able to read or copy."""
        client, _, thread = self.talking()
        for word in ("giup", "cam"):
            self.say(client, thread, "Tôi thì sao?", None)
            self.work(self.hand(models=Scripted(sort=[led("menh", word)]).models()))
            self.say(client, thread)
            self.work(self.hand(models=Scripted(told(word)).models()))
        rows = self.admin.execute(
            "SELECT state, reason, octet_length(encrypted_draft), octet_length(encrypted_review)"
            " FROM tuvi.readings"
        ).fetchall()
        self.assertEqual((len(rows), len(set(rows))), (4, 1), rows)
        self.assertEqual(rows[0][:2], ("canceled", "not_told"))

    def test_a_model_that_refuses_a_question_leads_to_help(self) -> None:
        client, _, thread = self.talking()
        ident = self.say(client, thread)["id"]
        model = Scripted(Reply("refusal", "", 0, 0))
        self.assertEqual(self.work(self.hand(models=model.models())), ["canceled"])
        self.assertEqual(self.read(client, ident)["reason"], "need_help")

    def test_a_question_that_cannot_be_sorted_is_tried_again_and_then_given_up(self) -> None:
        client, _, thread = self.talking()
        ident = self.say(client, thread, "Tôi thì sao?", None)["id"]
        lost, garbled = WriterDown(), Reply("done", "không rõ", 900, 9)
        model = Scripted(good, sort=[lost, garbled, led("menh")])
        self.assertEqual(self.work(self.hand(models=model.models())),
                         ["retry_wait", "retry_wait", "ready"])  # fmt: skip
        self.assertEqual(self.read(client, ident)["palace"], "menh")
        ident = self.say(client, thread, "Tôi thì sao?", None)["id"]
        model = Scripted(sort=[garbled] * 3)
        self.assertEqual(self.work(self.hand(models=model.models()))[-1], "needs_review")
        self.assertEqual(self.read(client, ident)["reason"], "failed_check")

    def test_a_worker_that_dies_after_sorting_does_not_sort_again(self) -> None:
        client, _, thread = self.talking()
        ident = self.say(client, thread, "Tôi thì sao?", None)["id"]
        model = Scripted(WriterDown(), good, sort=[led("quan_loc")])
        self.assertEqual(self.work(self.hand(models=model.models())), ["retry_wait", "ready"])
        self.assertEqual((len(model.sorted), len(model.asked)), (1, 2))
        self.assertEqual(self.read(client, ident)["palace"], "quan_loc")

    def test_what_the_books_do_not_say_is_said_by_us_and_free(self) -> None:
        client, profile, thread = self.talking()
        for word, reason in (
            ("thieu", "not_in_books"),
            ("cam", "not_told"),
            ("ngoai", "not_about_chart"),
            ("giup", "need_help"),
        ):
            with self.subTest(word):
                ident = self.say(client, thread)["id"]
                model = Scripted(told(word))
                self.assertEqual(self.work(self.hand(models=model.models())), ["canceled"])
                turn = self.read(client, ident)
                self.assertEqual((turn["reason"], turn["article"]), (reason, None))
                # One call. There is nothing to read again.
                self.assertEqual((len(model.asked), len(model.reread)), (1, 0))
                self.assertEqual(self.chat(client, profile)["turns"]["left"], 10)
        # The simulated writer does the same, so the whole way can be tried without a real one.
        self.say(client, thread, "Ngày mai thời tiết thế nào?")
        self.assertEqual(self.work(), ["canceled"])

    def test_one_question_at_a_time_and_each_only_once(self) -> None:
        client, profile, thread = self.talking()
        key = str(uuid4())
        first = self.say(client, thread, key=key)
        self.assertEqual(self.say(client, thread, key=key)["id"], first["id"])
        self.assertEqual(
            self.say(client, thread, "Tôi mạnh ở đâu?", status=409, key=key)["code"],
            "IDEMPOTENCY_CONFLICT",
        )
        # So are the same words about something else.
        for about in ("quan_loc", None):
            self.assertEqual(
                self.say(client, thread, about=about, status=409, key=key)["code"],
                "IDEMPOTENCY_CONFLICT",
            )
        self.assertEqual(self.say(client, thread, status=409)["code"], "QUESTION_RUNNING")
        # A key that named an article names no question, and the other way round.
        self.assertEqual(self.ask(client, profile, status=409, key=key)["code"],
                         "IDEMPOTENCY_CONFLICT")  # fmt: skip
        self.assertEqual(self.work(), ["ready"])
        self.assertEqual(self.say(client, thread, status=200, key=key)["id"], first["id"])
        # The same words again are a new question: somebody may want another answer.
        cookies = dict(client.cookies)

        def send(_: int) -> Response:
            other = TestClient(client.app, base_url="https://testserver", cookies=cookies)
            return other.post(
                f"{THREADS}/{thread}/messages",
                headers={**AUTH, "Idempotency-Key": str(uuid4())},
                json={"text": ASKED, "about": PALACE},
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = sorted(reply.status_code for reply in pool.map(send, range(4)))
        self.assertEqual(replies, [202, 409, 409, 409])
        self.assertEqual(self.chat(client, profile)["turns"]["left"], 8)

    def test_somebody_waiting_for_an_answer_goes_first(self) -> None:
        client, profile, thread = self.talking()
        article = self.ask(client, profile)["id"]
        self.say(client, thread)
        model = Scripted(good, good)
        hand = self.hand(models=model.models())
        self.assertEqual(self.work(hand), ["ready", "ready"])
        self.assertEqual(["question" in json.loads(call.content) for call in model.asked],
                         [True, False])  # fmt: skip
        self.assertEqual(self.read(client, article)["question"], None)

    def test_one_sound_claim_is_an_answer(self) -> None:
        client, _, thread = self.talking()
        ident = self.say(client, thread)["id"]

        def rest(call: Call) -> Reply:
            """The reader finds fault with every claim but the first, both times."""
            items = [item["n"] for item in json.loads(call.content)["items"]]
            return faulty(*[n for n in items if n > 1])(call)

        model = Scripted(good, good, read=[rest, rest])
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        self.assertEqual(len(self.read(client, ident)["article"]["claims"]), 1)

    def test_sound_claims_are_shown_without_a_summary_that_went_too_far(self) -> None:
        client, profile, thread = self.talking()
        ident = self.say(client, thread)["id"]
        model = Scripted(good, good, read=[faulty(0), faulty(0)])
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        article = self.read(client, ident)["article"]
        self.assertTrue(article["claims"])
        self.assertIsNone(article["summary"])
        self.assertEqual((article["limitations"], article["next_question"]), ([], ""))
        # The next question leans on what was shown.
        self.say(client, thread)
        model = Scripted(good)
        self.work(self.hand(models=model.models()))
        self.assertIn("answer", json.loads(model.asked[0].content)["earlier"][0])

    def test_a_wrong_answer_is_never_shown_and_the_turn_returns(self) -> None:
        client, profile, thread = self.talking()
        for answers, reason in (([wrong, wrong], "failed_check"),
                                ([WriterDown()] * 3, "unavailable")):  # fmt: skip
            with self.subTest(reason):
                ident = self.say(client, thread)["id"]
                states = self.work(self.hand(models=Scripted(*answers).models()))
                self.assertEqual(states[-1], "needs_review")
                turn = self.read(client, ident)
                self.assertEqual((turn["reason"], turn["article"]), (reason, None))
                self.assertEqual(self.chat(client, profile)["turns"]["left"], 10)
        # The next question does not lean on what was never answered.
        self.say(client, thread)
        model = Scripted(good)
        self.work(self.hand(models=model.models()))
        self.assertNotIn("earlier", json.loads(model.asked[0].content))

    def test_attempts_that_bring_nothing_have_an_end_too(self) -> None:
        client, profile, thread = self.talking()
        self.set(daily_questions=1)
        for _ in range(3):
            self.assertEqual(self.chat(client, profile)["turns"]["left"], 1)
            ident = self.say(client, thread)["id"]
            self.work(self.hand(models=Scripted(told("ngoai")).models()))
        turns = self.chat(client, profile)["turns"]
        self.assertEqual(turns["left"], 0)
        self.assertIsNotNone(turns["next_at"])
        self.assertEqual(self.say(client, thread, status=429)["code"], "NO_TURNS_LEFT")
        self.age(ident, 25 * 60)
        self.assertEqual(self.chat(client, profile)["turns"]["left"], 1)


class ForgettingTest(ThreadCase):
    def test_a_question_deleted_before_its_answer_costs_no_turn(self) -> None:
        client, profile, thread = self.talking()
        self.say(client, thread)
        self.forget(client, thread)
        self.assertEqual(self.chat(client, profile)["turns"]["left"], 10)

    def test_a_conversation_deleted_while_a_question_is_sent_is_not_there(self) -> None:
        client, _, thread = self.talking()

        async def meanwhile(*args: Any) -> Any:
            packs = await _packs(*args)
            self.admin.execute(
                "SELECT tuvi.delete_thread(t.id,p.owner_id) FROM tuvi.threads t"
                " JOIN tuvi.profiles p ON p.id=t.profile_id"
            )
            return packs

        with patch("apps.api.threads._packs", meanwhile):
            self.assertEqual(self.say(client, thread, status=404)["code"], "NOT_FOUND")
        self.assertEqual(self.count("readings"), 0)

    def test_a_long_history_can_still_be_taken_along(self) -> None:
        client, profile, thread = self.talking()
        self.say(client, thread)
        self.assertEqual(self.work(), ["ready"])
        names = [
            str(row[0])
            for row in self.admin.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_schema='tuvi'"
                " AND table_name='readings' AND column_name NOT IN ('id','request_key')"
            )
        ]
        copied = ",".join(names)
        self.admin.execute(
            f"INSERT INTO tuvi.readings(id,request_key,{copied}) SELECT gen_random_uuid(),"
            f" gen_random_uuid(),{copied} FROM tuvi.readings, generate_series(1,2999)"
        )
        reply = client.post(
            f"{PROFILES}/{profile}/export", headers=AUTH, json={"password": PASSWORD}
        )
        self.assertEqual(reply.status_code, 200, reply.text[:200])
        self.assertEqual(len(reply.json()["readings"]), 3000)

    def test_a_deleted_conversation_is_gone_and_buys_no_turns(self) -> None:
        client, profile, thread = self.talking()
        self.set(daily_questions=2)
        self.say(client, thread)
        self.assertEqual(self.work(), ["ready"])
        ident = self.say(client, thread)["id"]
        self.work(self.hand(models=Scripted(told("ngoai")).models()))
        article = self.ask(client, profile)["id"]
        stranger, _, _ = self.talking()
        self.assertEqual(self.forget(stranger, thread, 404)["code"], "NOT_FOUND")
        self.assertEqual(self.forget(client, thread), {"id": thread, "status": "completed"})
        self.assertEqual(self.forget(client, thread, 404)["code"], "NOT_FOUND")
        self.assertEqual(self.read(client, ident, 404)["code"], "NOT_FOUND")
        self.assertEqual(self.read(client, article)["state"], "queued")
        after = self.chat(client, profile)
        self.assertEqual((after["thread"], after["total"], after["messages"]), (None, 0, []))
        # What was answered stays taken. What was not does not turn into a taken one either.
        self.assertEqual(after["turns"]["left"], 1)
        listed = self.admin.execute("SELECT id FROM tuvi.profile_deletions").fetchall()
        self.assertIn(thread, [str(row[0]) for row in listed])
        again = self.open(client, profile)["id"]
        self.assertNotEqual(again, thread)
        self.say(client, again)
        self.assertEqual(self.say(client, again, status=409)["code"], "QUESTION_RUNNING")

    def test_a_worker_in_the_middle_of_a_deleted_question_writes_nothing(self) -> None:
        client, _, thread = self.talking()
        self.say(client, thread)

        def meanwhile(call: Call) -> Reply:
            self.forget(client, thread)
            return good(call)

        model = Scripted(meanwhile)
        self.assertEqual(self.work(self.hand(models=model.models())), ["lost"])
        self.assertEqual(self.count("readings"), 0)
        # The call was made, so its price is on the books.
        self.assertGreater(self.calls()[0]["cost"], 0)

    def test_a_deleted_profile_takes_its_conversation_along(self) -> None:
        client, profile, thread = self.talking()
        self.say(client, thread)
        self.work()
        self.ask(client, profile)
        self.work()
        impact = client.get(f"{PROFILES}/{profile}/impact")
        impact = checked(impact, PROFILES + "/{id}/impact", "get")
        self.assertEqual((impact["readings"], impact["chat"]), (1, 1))
        body = {"password": PASSWORD}
        path = f"{PROFILES}/{profile}"
        reply = client.post(path + "/export", headers=AUTH, json=body)
        exported = checked(reply, PROFILES + "/{id}/export", "post")["readings"]
        self.assertEqual({item["question"] for item in exported}, {None, ASKED})
        self.assertEqual(client.request("DELETE", path, headers=AUTH, json=body).status_code, 202)
        self.assertEqual(self.say(client, thread, status=404)["code"], "NOT_FOUND")
        self.assertEqual(self.forget(client, thread, 404)["code"], "NOT_FOUND")
        with self.connect("tuvi_worker") as db:
            db.execute("SELECT tuvi.purge_profile_batch()")
        self.assertEqual((self.count("threads"), self.count("readings")), (0, 0))
        # Saving the same birth again does not buy new turns.
        other = self.save(client)
        self.assertEqual(self.chat(client, other)["turns"]["left"], 9)
        self.assertEqual(self.desk(client, other)["turns"]["left"], 2)

    def test_a_restored_copy_forgets_a_deleted_conversation_as_well(self) -> None:
        client, profile, thread = self.talking()
        ident = self.say(client, thread)["id"]
        kept, _, other = self.talking()
        self.say(kept, other)
        with self.admin.transaction(force_rollback=True):
            self.admin.execute(
                "CREATE TEMP TABLE deletion_journal(id uuid, owner_id uuid, requested_at timestamptz)"
            )
            self.admin.execute(
                "INSERT INTO deletion_journal SELECT %s, owner_id, now() FROM tuvi.readings"
                " WHERE id=%s",
                (thread, ident),
            )
            self.admin.execute("SELECT * FROM tuvi.close_restore()")
            rows = self.admin.execute("SELECT id FROM tuvi.threads").fetchall()
            self.assertEqual([str(row[0]) for row in rows], [other])
            state = self.admin.execute("SELECT chat_enabled, reading_enabled FROM tuvi.ai_settings")
            self.assertEqual(state.fetchone(), (False, False))
            (left,) = self.admin.execute("SELECT state, reason FROM tuvi.readings").fetchall()
            self.assertEqual(left, ("canceled", "off"))

    def test_each_switch_stops_its_own_kind(self) -> None:
        client, profile, thread = self.talking()
        for name, stopped, palace in (("chat_enabled", 1, PALACE), ("enabled", 0, "quan_loc")):
            with self.subTest(name):
                pair = self.ask(client, profile, palace)["id"], self.say(client, thread)["id"]
                board = self.switch(False, name)
                self.assertEqual(
                    (board["state"], board["chat_state"]),
                    (("on", "off") if stopped else ("off", "on")),
                )
                self.assertEqual(self.read(client, pair[stopped])["reason"], "off")
                self.assertEqual(self.read(client, pair[1 - stopped])["state"], "queued")
                self.assertEqual(self.work(), ["ready"])
                self.switch(True, name)

    def test_the_chat_switch_catches_a_worker_in_the_middle_of_a_call(self) -> None:
        client, _, thread = self.talking()
        ident = self.say(client, thread)["id"]

        def meanwhile(call: Call) -> Reply:
            self.set(chat_enabled=False)
            return good(call)

        self.assertEqual(self.work(self.hand(models=Scripted(meanwhile).models())), ["canceled"])
        self.assertEqual(self.read(client, ident)["reason"], "off")

    def test_a_withdrawn_consent_hides_the_conversation(self) -> None:
        client, profile, thread = self.talking()
        ident = self.say(client, thread)["id"]
        self.work()
        self.allow(client, yes=False)
        board = self.chat(client, profile)
        self.assertEqual((board["consent"], board["messages"], board["total"]), (False, [], 1))
        self.assertEqual(self.read(client, ident, 403)["code"], "CONSENT_REQUIRED")
        # What is there can still be deleted.
        self.forget(client, thread)

    def test_each_role_can_do_its_own_part_only(self) -> None:
        client, _, thread = self.talking()
        self.say(client, thread)
        for role, sql in (
            ("tuvi_api", "DELETE FROM tuvi.threads"),
            ("tuvi_api", "UPDATE tuvi.threads SET profile_id=profile_id"),
            ("tuvi_api", "DELETE FROM tuvi.turns"),
            ("tuvi_api", "UPDATE tuvi.turns SET returned=true"),
            ("tuvi_api", "INSERT INTO tuvi.turns(owner_id,kind,at) SELECT id,'question','2020-1-1'"
                         " FROM tuvi.accounts"),
            ("tuvi_worker", "SELECT * FROM tuvi.threads"),
            ("tuvi_worker", "SELECT * FROM tuvi.turns"),
            ("tuvi_worker", "SELECT tuvi.delete_thread(gen_random_uuid(),gen_random_uuid())"),
            ("tuvi_worker", "UPDATE tuvi.ai_settings SET chat_enabled=true"),
            ("tuvi_worker", "UPDATE tuvi.readings SET thread_id=NULL"),
            ("tuvi_api", "UPDATE tuvi.readings SET palace='menh'"),
            ("tuvi_backup", "DELETE FROM tuvi.threads"),
        ):  # fmt: skip
            with (
                self.subTest(role=role, sql=sql),
                self.connect(role) as db,
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
            ):
                db.execute(sql)
        # A question may be given its subject once, by the worker.
        for text, about, fixed in ((ASKED, PALACE, True), ("Tôi thì sao?", None, False)):
            self.admin.execute("TRUNCATE tuvi.readings CASCADE")
            self.say(client, thread, text, about)
            with self.subTest(about), self.connect("tuvi_worker") as db:
                change = "UPDATE tuvi.readings SET palace='quan_loc', encrypted_pack=encrypted_pack"
                if not fixed:
                    self.assertEqual(db.execute(change).rowcount, 1)
                with self.assertRaisesRegex(psycopg.errors.RaiseException, "rests on"):
                    db.execute(change)
        with self.connect("tuvi_backup") as db:
            for table in ("threads", "turns"):
                self.assertTrue(db.execute(f"SELECT * FROM tuvi.{table}").fetchall())


class TopicTest(ThreadCase):
    """The made-up book, with one line of the palace of the self that speaks of work."""

    def setUp(self) -> None:
        super().setUp()
        profile = tomllib.loads((BOOK / "sach-gia.toml").read_text(encoding="utf-8"))
        profile["source"]["id"] = "sach-viec"
        said = "được nhiều người giúp đỡ"
        text = Path(BOOK / "sach-gia.md").read_text(encoding="utf-8")
        self.assertIn(said, text)
        pack = build(text.replace(said, said + " trong công việc"), profile)
        self.server("import", pack=pack)
        (ident,) = [item["id"] for item in self.board(self.boss)["packs"]
                    if item["source"] == "sach-viec"]  # fmt: skip
        self.assertEqual(self.publish(self.boss, "thu-2", ident).status_code, 201)

    def test_a_topic_is_read_and_asked_about_like_a_palace(self) -> None:
        client, profile, thread = self.talking()
        topics = {item["id"]: item for item in self.desk(client, profile)["topics"]}
        self.assertEqual(
            {ident: item["enough"] for ident, item in topics.items()},
            {"cong_viec": True, "quan_he": False, "quan_ly_tien": False},
        )
        self.assertEqual(topics["cong_viec"]["statements"], 3)
        ident = self.ask(client, profile, "cong_viec")["id"]
        self.assertEqual(self.ask(client, profile, "quan_he", 409)["code"], "NOT_ENOUGH_EVIDENCE")
        model = Scripted(good)
        self.assertEqual(self.work(self.hand(models=model.models())), ["ready"])
        article = self.read(client, ident)
        self.assertEqual((article["palace"], article["palace_name"]), ("cong_viec", "Công việc"))
        self.assertEqual(article["prompt"], "chu-de-1")
        self.assertEqual(json.loads(model.asked[0].content)["topic"], "Công việc")
        (listed,) = self.desk(client, profile)["items"]
        self.assertEqual(listed["palace"], "cong_viec")

        self.assertEqual(self.chat(client, profile)["subjects"][0]["id"], "cong_viec")
        ident = self.say(client, thread, "Công việc của tôi ra sao?", None)["id"]
        self.assertEqual(self.work(), ["ready"])
        asked = self.read(client, ident)
        self.assertEqual((asked["palace"], asked["prompt"]), ("cong_viec", "hoi-1"))

    def test_a_topic_the_book_does_not_join_is_asked_of_its_main_palace(self) -> None:
        (plain,) = [item["id"] for item in self.board(self.boss)["packs"]
                    if item["source"] == "sach-gia"]  # fmt: skip
        self.assertEqual(self.publish(self.boss, "thu-3", plain).status_code, 201)
        client, _, thread = self.talking()
        asked = self.say(client, thread, "Tôi có nên đổi việc không?", "cong_viec")
        self.assertEqual(asked["palace"], "quan_loc")
        self.assertEqual(self.work(), ["ready"])
        ident = self.say(client, thread, "Công việc của tôi ra sao?", None)["id"]
        self.assertEqual(self.work(), ["ready"])
        self.assertEqual(self.read(client, ident)["palace"], "quan_loc")

    def test_staff_can_try_a_topic(self) -> None:
        body = {"sample": 86, "palace": "cong_viec", "model": "gia-lap", "reader": "gia-lap",
                "prompt": "cung-2"}  # fmt: skip
        reply = self.boss.post(AI + "/trial", headers=AUTH, json=body)
        self.assertEqual(checked(reply, AI + "/trial", "post")["queue"]["waiting"], 1)
        self.assertEqual(self.work(), ["ready"])
        (trial,) = checked(self.boss.get(AI), AI, "get")["trials"]
        self.assertEqual((trial["palace"], trial["prompt"]), ("cong_viec", "chu-de-1"))
