"""FR-31, FR-60, FR-65. Essays through the real API, worker and PostgreSQL, and who may open them."""

import json
from typing import Any

from src.adapters.writers import MODELS
from src.application.essay import ESSAY, ESSAY_READER, TOPIC_ESSAY
from tests.unit.test_profiles_db import AUTH
from tests.unit.test_readings_db import AI, PALACE, SAMPLE, ReadingCase, checked
from tests.unit.test_shop_api import PRODUCTS_PATH, SaleCase

# A subject that several palaces answer together.
TOPIC = "cong_viec"


def places(board: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in (*board["palaces"], *board["topics"])}


class EssayTest(ReadingCase):
    def setUp(self) -> None:
        super().setUp()
        self.set(prompt=ESSAY)

    def test_an_essay_is_asked_for_written_and_read(self) -> None:
        client, profile = self.customer()
        found = places(self.desk(client, profile))
        for here in ("quan_loc", "tat_ach", TOPIC):
            self.assertTrue(found[here]["enough"])
            self.assertIn(found[here]["coverage"], {"ready", "partial"})
        asked = {here: self.ask(client, profile, here) for here in ("tat_ach", "quan_loc")}
        self.assertEqual(asked["tat_ach"]["sources"], [])
        self.assertTrue(asked["tat_ach"]["evidence"]["facts"])
        self.assertEqual(self.work(), ["ready"] * 2)
        for here in asked:
            shown = self.read(client, asked[here]["id"])
            self.assertEqual((shown["prompt"], shown["article"]["version"]), (ESSAY, 2))
            self.assertTrue(all(part["facts"] for part in shown["article"]["sections"]))
        # The switch turned back: a palace gets its article in the way before, essays stay readable.
        self.set(prompt="cung-2")
        ident = self.ask(client, profile, PALACE)["id"]
        self.assertEqual(self.work(), ["ready"])
        plain = self.read(client, ident)
        self.assertEqual((plain["prompt"], plain["article"]["version"]), ("cung-2", 1))
        names = {call["prompt"] for call in self.calls()}
        self.assertEqual(names, {ESSAY, ESSAY_READER, "cung-2", "soat-5"})
        self.assertEqual(self.read(client, asked["tat_ach"]["id"])["article"]["version"], 2)
        # The same chart, models and prompt: the same essay.
        self.set(prompt=ESSAY)
        again = self.ask(client, profile, "tat_ach", 200)
        self.assertEqual(again["id"], asked["tat_ach"]["id"])

    def test_the_setting_is_the_switch(self) -> None:
        client, profile = self.customer()
        self.set(prompt="cung-2")
        found = places(self.desk(client, profile))
        self.assertEqual((found["tat_ach"]["enough"], found["tat_ach"]["coverage"]), (False, None))
        self.assertEqual(self.ask(client, profile, "tat_ach", 409)["code"], "NOT_ENOUGH_EVIDENCE")

    def test_an_essay_needs_no_library(self) -> None:
        client, profile = self.customer()
        self.admin.execute("UPDATE tuvi.kb_channel SET release_id=NULL")
        found = places(self.desk(client, profile))
        self.assertTrue(found["tat_ach"]["enough"] and found[TOPIC]["enough"])
        ident = self.ask(client, profile, "tat_ach")["id"]
        self.assertEqual(self.work(), ["ready"])
        self.assertEqual(self.read(client, ident)["article"]["withdrawn"], 0)

    def test_a_topic_is_an_essay_of_its_own(self) -> None:
        client, profile = self.customer()
        ident = self.ask(client, profile, TOPIC)["id"]
        self.assertEqual(self.work(), ["ready"])
        shown = self.read(client, ident)
        self.assertEqual((shown["palace"], shown["palace_name"]), (TOPIC, "Công việc"))
        self.assertEqual((shown["prompt"], shown["article"]["version"]), (TOPIC_ESSAY, 2))
        # The facts shown beside it are of the three palaces that answer.
        facts = " ".join(line["text"] for line in shown["evidence"]["facts"])
        for name in ("Quan Lộc", "Mệnh", "Thiên Di"):
            self.assertIn(f"Cung {name} ở", facts)
        self.set(prompt="cung-2")
        self.assertFalse(places(self.desk(client, profile))[TOPIC]["coverage"])

    def test_an_essay_that_stays_wrong_is_never_shown(self) -> None:
        client, profile = self.customer()
        self.set(model="gia-lap-sai")
        ident = self.ask(client, profile, "quan_loc")["id"]
        self.assertEqual(self.work(), ["needs_review"])
        shown = self.read(client, ident)
        self.assertEqual((shown["article"], shown["reason"]), (None, "failed_check"))
        self.assertTrue(shown["evidence"]["facts"])
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 3)

    def test_a_trial_shows_an_essay_and_its_faults(self) -> None:
        body = {"sample": SAMPLE, "palace": "tat_ach", "model": "gia-lap", "reader": "gia-lap-soat"}
        body |= {"prompt": ESSAY}
        self.set(prompt="cung-2")
        self.assertEqual(self.boss.post(AI + "/trial", headers=AUTH, json=body).status_code, 202)
        self.work()
        (trial,) = self.ai(self.boss)["trials"]
        self.assertEqual(trial["prompt"], ESSAY)
        self.assertTrue(trial["problems"])
        self.assertIn("sections", json.loads(trial["draft"]))

    def ai(self, client: Any) -> Any:
        return client.get(AI).json()


class EssaySaleTest(SaleCase):
    def setUp(self) -> None:
        super().setUp()
        self.set(prompt=ESSAY)

    def test_the_palace_of_illness_comes_along_and_is_never_sold(self) -> None:
        client, profile = self.customer()
        body = checked(client.get(PRODUCTS_PATH), PRODUCTS_PATH, "get")
        self.assertEqual(body["gifts"], [{"id": "tat_ach", "name": "Tật Ách"}])
        alone = {"product": "mot_phan", "profile": profile, "section": "tat_ach", "pay": "xu"}
        self.assertEqual(self.quote(client, **alone, status=409)["code"], "NOT_ENOUGH_EVIDENCE")
        self.assertEqual(self.ask(client, profile, "tat_ach", 402)["code"], "PAYMENT_REQUIRED")
        quote = self.quote(client, profile=profile)
        bought = [one["id"] for one in quote["sections"]]
        self.assertIn("quan_loc", bought)
        self.assertNotIn("tat_ach", bought)
        self.pay(self.confirm(client, quote["id"]))
        self.assertIn("tat_ach", self.desk(client, profile)["shop"]["open"])
        ident = self.ask(client, profile, "tat_ach")["id"]
        self.work()
        self.assertEqual(self.read(client, ident)["article"]["version"], 2)

    def test_nothing_comes_along_with_the_old_prompt(self) -> None:
        self.set(prompt="cung-2")
        body = self.boss.get(PRODUCTS_PATH).json()
        self.assertEqual(body["gifts"], [])


assert {"gia-lap", "gia-lap-sai", "gia-lap-soat"} <= set(MODELS)
