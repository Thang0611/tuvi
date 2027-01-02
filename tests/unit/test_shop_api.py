"""FR-57 to FR-61, FR-64, FR-76. Buying, reading what was bought and staff work, through the API."""

import hashlib
import hmac
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from httpx2 import Response

from apps.api.main import create_app
from src.adapters.shop import Shop
from src.application.shop import PRODUCTS, shop_key
from tests.unit.test_admin_db import ADMIN
from tests.unit.test_profiles_db import AUTH, PASSWORD, PROFILES
from tests.unit.test_readings_db import PALACE, READINGS, checked
from tests.unit.test_threads_db import ThreadCase

PRODUCTS_PATH = "/v1/products"
QUOTES = "/v1/quotes"
ORDERS = "/v1/orders"
WALLET = "/v1/wallet"
WEBHOOK = "/v1/payments/webhook"
SALES = ADMIN + "/sales"
TRANSFERS = ADMIN + "/transfers"
ACCOUNT = "0000000001"


class SaleCase(ThreadCase):
    """An open shop, a published book and a bank that says what the test wants."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.env |= {
            "SHOP_ENABLED": "1",
            "SHOP_BANK_BIN": "970400",
            "SHOP_BANK_NAME": "Ngân hàng thử",
            "SHOP_ACCOUNT_NUMBER": ACCOUNT,
            "SHOP_ACCOUNT_HOLDER": "TUVI THU NGHIEM",
        }
        (Path(cls.socket) / "sepay_webhook").write_text("5e" * 32)

    def setUp(self) -> None:
        super().setUp()
        self.admin.execute("TRUNCATE tuvi.orders, tuvi.transfers, tuvi.xu_entries CASCADE")
        self.mode("open")
        self.sent = 0

    def mode(self, value: str) -> None:
        self.admin.execute("UPDATE tuvi.shop_settings SET mode=%s", (value,))

    def quote(
        self,
        client: TestClient,
        product: str = "tron_la_so",
        profile: str | None = None,
        section: str | None = None,
        pay: str = "bank",
        status: int = 201,
    ) -> Any:
        body = {"product": product, "profile_id": profile, "section": section, "pay": pay}
        reply = client.post(QUOTES, headers=AUTH, json=body)
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, QUOTES, "post")

    def confirm(self, client: TestClient, quote: str, status: int = 200) -> Any:
        reply = client.post(ORDERS, headers=AUTH, json={"quote_id": quote})
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, ORDERS, "post")

    def buy(self, client: TestClient, *args: Any, **what: Any) -> Any:
        return self.confirm(client, self.quote(client, *args, **what)["id"])

    def order(self, client: TestClient, ident: str, status: int = 200) -> Any:
        reply = client.get(f"{ORDERS}/{ident}")
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, ORDERS + "/{id}", "get")

    def message(self, content: str, amount: int, **other: Any) -> dict[str, Any]:
        self.sent += 1
        now = datetime.now(timezone(timedelta(hours=7)))
        return {
            "id": self.sent,
            "gateway": "Ngân hàng thử",
            "transactionDate": now.strftime("%Y-%m-%d %H:%M:%S"),
            "accountNumber": ACCOUNT,
            "subAccount": None,
            "code": None,
            "content": content,
            "transferType": "in",
            "description": content,
            "transferAmount": amount,
            "accumulated": amount,
            "referenceCode": f"FT{self.sent}",
        } | other

    def tell(
        self, message: dict[str, Any], status: int = 200, secret: str = "5e" * 32, age: int = 0
    ) -> Any:
        raw, moment = json.dumps(message).encode(), str(int(time.time()) - age)
        mark = hmac.new(secret.encode(), f"{moment}.".encode() + raw, hashlib.sha256).hexdigest()
        headers = {
            "Content-Type": "application/json",
            "X-SePay-Signature": "sha256=" + mark,
            "X-SePay-Timestamp": moment,
        }
        reply = self.boss.post(WEBHOOK, headers=headers, content=raw)
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, WEBHOOK, "post")

    def pay(self, order: dict[str, Any], amount: int = 0) -> None:
        said = order["payment"]
        text = f"{said['content']} chuyen tien"
        self.tell(self.message(text, amount or said["amount_vnd"]))

    def topped_up(self, client: TestClient) -> None:
        self.pay(self.buy(client, "nap_vua"))

    def wallet(self, client: TestClient) -> Any:
        return checked(client.get(WALLET), WALLET, "get")

    def give_back(self, client: TestClient, grant: str, status: int = 200) -> Any:
        reply = client.post(f"/v1/grants/{grant}/return", headers=AUTH, json={})
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, "/v1/grants/{id}/return", "post")


class BuyingTest(SaleCase):
    def test_a_whole_chart_from_the_price_to_the_article(self) -> None:
        client, profile = self.customer()
        before = self.desk(client, profile)
        self.assertEqual(before["shop"], {"mode": "open", "open": [], "balance": 0})
        enough = [one["id"] for one in (*before["palaces"], *before["topics"]) if one["enough"]]
        self.assertGreater(len(enough), 1)
        self.assertEqual(self.ask(client, profile, status=402)["code"], "PAYMENT_REQUIRED")
        (price,) = [
            one
            for one in checked(client.get(PRODUCTS_PATH), PRODUCTS_PATH, "get")["products"]
            if one["id"] == "tron_la_so"
        ]
        quote = self.quote(client, profile=profile)
        self.assertEqual(quote["state"], "quoted")
        self.assertEqual([one["id"] for one in quote["sections"]], enough)
        self.assertEqual(quote["profile"], {"id": profile, "name": "QA_PRIVATE_NAME"})
        self.assertEqual(quote["unit_xu"], price["xu"])
        self.assertEqual(quote["total_vnd"], price["xu"] * len(enough) * 1000)
        self.assertEqual((quote["questions"], quote["code"]), (2 * len(enough), None))
        order = self.confirm(client, quote["id"])
        self.assertEqual((order["state"], order["id"]), ("waiting", quote["id"]))
        self.assertEqual(order["payment"]["amount_vnd"], quote["total_vnd"])
        # Coming back from a bank opens nothing.
        self.assertEqual(self.order(client, order["id"])["state"], "waiting")
        self.ask(client, profile, status=402)
        self.pay(order)
        paid = self.order(client, order["id"])
        self.assertEqual((paid["state"], paid["payment"]), ("paid", None))
        # Whoever asks about it later still has the code to name.
        self.assertEqual(paid["code"], order["payment"]["content"])
        self.assertEqual([one["outcome"] for one in paid["received"]], ["paid"])
        self.assertEqual(
            [one["section"] and one["section"]["id"] for one in paid["grants"]], [*enough, None]
        )
        # One palace is never sold and comes along with the whole chart.
        opened = self.desk(client, profile)["shop"]["open"]
        self.assertEqual(opened, sorted([*enough, "tat_ach"]))
        ident = self.ask(client, profile)["id"]
        self.work()
        self.assertEqual(self.read(client, ident)["state"], "ready")
        states = {
            one["section"]["id"]: one["returnable"]
            for one in self.order(client, order["id"])["grants"]
            if one["section"]
        }
        self.assertEqual(states, {one: one != PALACE for one in enough})
        listed = checked(client.get(ORDERS), ORDERS, "get")["items"]
        self.assertEqual([one["id"] for one in listed], [order["id"]])

    def test_the_gateway_repeats_itself(self) -> None:
        client, profile = self.customer()
        order = self.buy(client, profile=profile)
        said = self.message(order["payment"]["content"], order["payment"]["amount_vnd"])
        with ThreadPoolExecutor(5) as pool:
            replies = list(pool.map(lambda _: self.tell(said), range(10)))
        self.assertEqual(replies, [{"success": True}] * 10)
        paid = self.order(client, order["id"])
        self.assertEqual((len(paid["received"]), paid["balance"]), (1, 0))
        self.assertEqual(len(paid["grants"]), len(order["sections"]) + 1)

    def test_messages_that_are_not_from_the_gateway(self) -> None:
        client, profile = self.customer()
        order = self.buy(client, profile=profile)
        said = self.message(order["payment"]["content"], order["payment"]["amount_vnd"])
        self.assertEqual(self.tell(said, 401, secret="00" * 32)["code"], "INVALID_SIGNATURE")
        self.assertEqual(self.tell(said, 401, age=301)["code"], "INVALID_SIGNATURE")
        other = said | {"accountNumber": "0000000002"}
        self.assertEqual(self.tell(other, 422)["code"], "WRONG_ACCOUNT")
        self.assertEqual(
            self.tell(said | {"description": "x" * 9000}, 422)["code"], "VALIDATION_ERROR"
        )
        bare = self.boss.post(WEBHOOK, json=said)
        self.assertEqual(bare.status_code, 401)
        self.assertEqual(self.order(client, order["id"])["state"], "waiting")
        count = self.admin.execute("SELECT count(*) FROM tuvi.transfers").fetchone()
        self.assertEqual(count, (0,))

    def test_an_order_belongs_to_one_person(self) -> None:
        client, profile = self.customer()
        order = self.buy(client, profile=profile)
        self.pay(order)
        grant = self.order(client, order["id"])["grants"][0]["id"]
        stranger, own = self.customer()
        self.assertEqual(self.order(stranger, order["id"], 404)["code"], "NOT_FOUND")
        self.assertEqual(self.give_back(stranger, grant, 404)["code"], "NOT_FOUND")
        self.quote(stranger, profile=profile, status=404)
        waiting = self.quote(client, "nap_nho")
        self.confirm(stranger, waiting["id"], 404)
        reply = stranger.post(f"{ORDERS}/{waiting['id']}/cancel", headers=AUTH, json={})
        self.assertEqual(reply.status_code, 404)
        self.assertEqual(self.desk(stranger, own)["shop"]["open"], [])
        with TestClient(create_app(), base_url="https://testserver") as nobody:
            for path in (ORDERS, WALLET, f"{ORDERS}/{order['id']}"):
                self.assertEqual(nobody.get(path).status_code, 401)
            self.assertEqual(nobody.get(PRODUCTS_PATH).status_code, 200)

    def test_what_cannot_be_asked_for(self) -> None:
        client, profile = self.customer()
        cases: tuple[dict[str, Any], ...] = (
            {"product": "tron_la_so", "pay": "bank"},
            {"product": "nap_nho", "profile": profile},
            {"product": "nap_nho", "pay": "xu"},
            {"product": "mot_phan", "profile": profile, "section": PALACE, "pay": "bank"},
            {"product": "mot_phan", "profile": profile, "pay": "xu"},
            {"product": "mot_phan", "profile": profile, "section": "x", "pay": "xu"},
            {"product": "tron_la_so", "profile": profile, "section": PALACE},
            {"product": "x"},
            {"product": ["nap_nho"]},
            {"pay": "card", "product": "nap_nho"},
        )
        for body in cases:
            with self.subTest(body):
                self.assertEqual(
                    self.quote(client, **{"status": 422, **body})["code"], "VALIDATION_ERROR"
                )
        silent = {"product": "mot_phan", "profile": profile, "section": "tat_ach", "pay": "xu"}
        self.assertEqual(self.quote(client, **silent, status=409)["code"], "NOT_ENOUGH_EVIDENCE")
        self.allow(client, yes=False)
        for product, whose in (("tron_la_so", profile), ("cau_hoi", None)):
            refused = self.quote(client, product, whose, pay="xu", status=403)
            self.assertEqual(refused["code"], "CONSENT_REQUIRED")
        self.allow(client)
        self.switch(False)
        self.assertEqual(self.quote(client, profile=profile, status=503)["code"], "AI_OFF")
        self.quote(client, "nap_nho")
        for mode in ("paused", "off"):
            self.mode(mode)
            self.assertEqual(self.quote(client, "nap_nho", status=409)["code"], "SHOP_CLOSED")

    def test_a_new_price_leaves_old_quotes_alone(self) -> None:
        client, profile = self.customer()
        quote = self.quote(client, profile=profile)
        self.addCleanup(self.cheap_again)
        reply = self.boss.post(
            ADMIN + "/prices",
            headers=AUTH,
            json={"product": "tron_la_so", "xu": 12, "starts_at": None, "reason": "Thử giá"},
        )
        self.assertEqual(reply.status_code, 201, reply.text)
        checked(reply, ADMIN + "/prices", "post")
        self.assertEqual(self.confirm(client, quote["id"])["total_xu"], quote["total_xu"])
        listed = {
            one["id"]: one["xu"]
            for one in checked(client.get(PRODUCTS_PATH), PRODUCTS_PATH, "get")["products"]
        }
        again = self.quote(client, profile=profile)
        self.assertEqual((again["unit_xu"], listed["tron_la_so"]), (12, 12))

    def cheap_again(self) -> None:
        self.admin.execute("INSERT INTO tuvi.prices(product,xu) VALUES ('tron_la_so',9)")

    def test_wrong_money_becomes_xu_that_buys_the_same(self) -> None:
        client, profile = self.customer()
        order = self.buy(client, profile=profile)
        self.pay(order, 100_500)
        waiting = self.order(client, order["id"])
        self.assertEqual((waiting["state"], waiting["balance"]), ("waiting", 100))
        ((one),) = waiting["received"]
        self.assertEqual((one["outcome"], one["why"], one["xu"]), ("converted", "over", 100))
        bought = self.buy(client, profile=profile, pay="xu")
        self.assertEqual((bought["state"], bought["payment"]), ("paid", None))
        self.assertEqual(bought["balance"], 100 - bought["total_xu"])
        wallet = self.wallet(client)
        self.assertEqual([one["kind"] for one in wallet["entries"]], ["spent", "converted"])
        self.assertEqual(
            [one["order_id"] for one in wallet["entries"]], [bought["id"], order["id"]]
        )
        # What is left of the first order is canceled, and then again.
        for _ in range(2):
            reply = client.post(f"{ORDERS}/{order['id']}/cancel", headers=AUTH, json={})
            self.assertEqual(reply.status_code, 200, reply.text)
            self.assertEqual(checked(reply, ORDERS + "/{id}/cancel", "post")["state"], "canceled")
        reply = client.post(f"{ORDERS}/{bought['id']}/cancel", headers=AUTH, json={})
        self.assertEqual((reply.status_code, reply.json()["code"]), (409, "ALREADY_PAID"))

    def test_xu_that_are_not_there(self) -> None:
        client, profile = self.customer()
        quote = self.quote(client, "mot_phan", profile, PALACE, "xu")
        self.assertEqual(self.confirm(client, quote["id"], 409)["code"], "XU_SHORT")
        self.topped_up(client)
        self.assertEqual(self.wallet(client)["balance"], 105)
        self.assertEqual(self.confirm(client, quote["id"])["state"], "paid")
        self.assertEqual(
            self.desk(client, profile)["shop"], {"mode": "open", "open": [PALACE], "balance": 90}
        )
        self.assertEqual(
            self.quote(client, "mot_phan", profile, PALACE, "xu", 409)["code"], "ALREADY_OPEN"
        )
        whole = self.quote(client, profile=profile)
        self.assertNotIn(PALACE, [one["id"] for one in whole["sections"]])

    def test_nothing_is_sold_that_could_not_be_answered_today(self) -> None:
        client, profile = self.customer()
        self.topped_up(client)
        self.switch(False, "chat_enabled")
        for product in ("tron_la_so", "cau_hoi"):
            chart = profile if product == "tron_la_so" else None
            refused = self.quote(client, product, chart, pay="xu", status=503)
            self.assertEqual(refused["code"], "AI_OFF")
        # An article alone needs no chat.
        self.quote(client, "mot_phan", profile, PALACE, pay="xu")

    def test_one_customer_does_not_hold_up_the_money_of_all(self) -> None:
        """The answer is made once the books are free, and from no other chart of theirs."""
        client, profile = self.customer()
        self.topped_up(client)
        # Reading this one would fail.
        self.admin.execute(
            "INSERT INTO tuvi.profiles(owner_id,encrypted_data)"
            " SELECT owner_id,'x' FROM tuvi.profiles WHERE id=%s",
            (profile,),
        )
        held: list[int] = []
        whole = Shop.order

        async def order(shop: Shop, *args: Any) -> dict[str, Any]:
            row = self.admin.execute(
                "SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND objid=71014"
            ).fetchone()
            assert row
            held.append(row[0])
            return await whole(shop, *args)

        with patch.object(Shop, "order", order):
            waiting = self.buy(client, profile=profile)
            self.assertEqual(waiting["profile"]["id"], profile)
            reply = client.post(f"{ORDERS}/{waiting['id']}/cancel", headers=AUTH, json={})
            self.assertEqual(reply.status_code, 200, reply.text)
            bought = self.buy(client, profile=profile, pay="xu")
            self.give_back(client, bought["grants"][0]["id"])
            self.assertEqual(self.order(client, bought["id"])["profile"]["id"], profile)
        self.assertEqual(held, [0] * len(held))
        self.assertGreaterEqual(len(held), 6)
        listed = checked(client.get(ORDERS), ORDERS, "get")["items"]
        self.assertEqual([one["profile"] and one["profile"]["id"] for one in listed],
            [profile, profile, None])  # fmt: skip

    def test_an_expired_quote_is_asked_for_again(self) -> None:
        client, _ = self.customer()
        quote = self.quote(client, "nap_nho")
        self.admin.execute("UPDATE tuvi.orders SET expires_at=clock_timestamp()")
        self.assertEqual(self.confirm(client, quote["id"], 410)["code"], "QUOTE_EXPIRED")
        self.admin.execute(
            "INSERT INTO tuvi.orders(owner_id,product,product_version,tops_up,unit_xu,total_xu,pay,"
            "expires_at) SELECT owner_id,product,1,50,50,50,pay,now()+interval '9 minutes'"
            " FROM tuvi.orders, generate_series(1,60)"
        )
        self.assertEqual(self.quote(client, "nap_nho", status=429)["code"], "TOO_MANY_ORDERS")


class RightsTest(SaleCase):
    def test_nothing_changes_while_nothing_is_sold(self) -> None:
        self.mode("off")
        client, profile = self.customer()
        self.assertIsNone(self.desk(client, profile)["shop"])
        self.assertIsNone(self.chat(client, profile)["shop"])
        ident = self.ask(client, profile)["id"]
        self.work()
        self.assertEqual(self.read(client, ident)["state"], "ready")
        self.assertEqual(self.desk(client, profile)["turns"]["left"], 2)
        # What was written before stays readable, and is not sold again.
        self.mode("open")
        self.assertEqual(self.read(client, ident)["state"], "ready")
        self.assertEqual(self.desk(client, profile)["shop"]["open"], [PALACE])
        self.assertNotIn(
            PALACE, [one["id"] for one in self.quote(client, profile=profile)["sections"]]
        )

    def test_a_paused_shop_still_delivers(self) -> None:
        client, profile = self.customer()
        self.pay(self.buy(client, profile=profile))
        self.mode("paused")
        self.ask(client, profile)
        self.assertEqual(self.work(), ["ready"])
        other = self.customer()
        self.ask(*other, status=402)

    def test_the_free_limit_of_a_day_does_not_hold_up_what_was_paid(self) -> None:
        client, profile = self.customer()
        self.pay(self.buy(client, profile=profile))
        self.admin.execute("UPDATE tuvi.ai_settings SET daily_turns=0, daily_questions=0")
        self.ask(client, profile)
        self.assertEqual(self.work(), ["ready"])

    def test_an_unwritten_section_gives_its_xu_back(self) -> None:
        client, profile = self.customer()
        order = self.buy(client, profile=profile)
        self.pay(order)
        grants = self.order(client, order["id"])["grants"]
        mine = {one["section"]["id"]: one["id"] for one in grants if one["section"]}
        after = self.give_back(client, mine[PALACE])
        self.assertEqual(after["balance"], order["unit_xu"])
        (one,) = [one for one in after["grants"] if one["id"] == mine[PALACE]]
        self.assertEqual((one["state"], one["returnable"]), ("returned", False))
        self.assertEqual(self.ask(client, profile, status=402)["code"], "PAYMENT_REQUIRED")
        self.assertEqual(self.wallet(client)["entries"][0]["order_id"], order["id"])

    def test_a_written_section_is_not_taken_back(self) -> None:
        client, profile = self.customer()
        order = self.buy(client, profile=profile)
        self.pay(order)
        grants = self.order(client, order["id"])["grants"]
        mine = {one["section"]["id"]: one["id"] for one in grants if one["section"]}
        ident = self.ask(client, profile)["id"]
        self.assertEqual(self.give_back(client, mine[PALACE], 409)["code"], "READING_RUNNING")
        self.work()
        self.assertEqual(self.give_back(client, mine[PALACE], 409)["code"], "DELIVERED")
        self.assertEqual(self.read(client, ident)["state"], "ready")

    def test_every_answered_question_takes_one(self) -> None:
        client, profile = self.customer()
        thread = str(self.open(client, profile)["id"])
        self.assertEqual(
            self.chat(client, profile)["shop"], {"mode": "open", "questions_left": 0, "card": None}
        )
        refused = self.say(client, thread, status=402)
        self.assertEqual(refused["code"], "QUESTIONS_USED_UP")
        self.topped_up(client)
        self.buy(client, "cau_hoi", pay="xu")
        self.assertEqual(self.wallet(client)["questions_left"], 10)
        # Those that came with the chart go first.
        order = self.buy(client, profile=profile, pay="xu")
        along = order["questions"]
        self.assertEqual(self.chat(client, profile)["shop"]["questions_left"], 10 + along)
        self.say(client, thread)
        self.work()
        self.assertEqual(self.chat(client, profile)["shop"]["questions_left"], 9 + along)
        self.assertEqual(self.wallet(client)["questions_left"], 10)
        (pack,) = [
            one for one in self.order(client, order["id"])["grants"] if one["section"] is None
        ]
        self.assertEqual((pack["questions_left"], pack["returnable"]), (along - 1, False))
        # Another chart gets the general ones only.
        second = self.save(client)
        self.assertEqual(self.chat(client, second)["shop"]["questions_left"], 10)

    def test_a_question_without_an_answer_comes_back(self) -> None:
        client, profile = self.customer()
        thread = str(self.open(client, profile)["id"])
        self.topped_up(client)
        self.buy(client, "cau_hoi", pay="xu")
        self.say(client, thread)
        self.assertEqual(self.wallet(client)["questions_left"], 9)
        self.switch(False, "chat_enabled")
        self.assertEqual(self.wallet(client)["questions_left"], 10)

    def test_a_card_answers_three_a_day_about_its_own_chart(self) -> None:
        client, profile = self.customer()
        other, thread = self.save(client), str(self.open(client, profile)["id"])
        self.topped_up(client)
        self.buy(client, "cau_hoi", pay="xu")
        order = self.buy(client, "the_30_ngay", profile=profile, pay="xu")
        self.assertEqual((order["card_days"], order["questions"], order["total_xu"]), (30, 90, 49))
        (card,) = self.wallet(client)["cards"]
        self.assertEqual(
            (card["profile"]["id"], card["left_today"], card["questions_left"]), (profile, 3, 90)
        )
        shop = self.chat(client, profile)["shop"]
        self.assertEqual((shop["questions_left"], shop["card"]["left_today"]), (13, 3))
        self.assertEqual(
            self.chat(client, other)["shop"], {"mode": "open", "questions_left": 10, "card": None}
        )
        # Those that are gone tomorrow are used first.
        self.say(client, thread)
        self.work()
        shop = self.chat(client, profile)["shop"]
        self.assertEqual((shop["questions_left"], shop["card"]["left_today"]), (12, 2))
        self.assertEqual(self.wallet(client)["questions_left"], 10)
        (grant,) = self.order(client, order["id"])["grants"]
        self.assertEqual((grant["returnable"], grant["section"]), (False, None))
        self.assertEqual(
            self.quote(client, "the_30_ngay", profile=profile, status=409)["code"], "ALREADY_OPEN"
        )
        self.quote(client, "the_30_ngay", status=422)
        self.quote(client, "the_30_ngay", profile=profile, section=PALACE, status=422)
        impact = checked(
            client.get(f"{PROFILES}/{profile}/impact"), PROFILES + "/{id}/impact", "get"
        )
        self.assertEqual(impact["paid"], 1)

    def test_a_card_does_not_move_to_another_chart(self) -> None:
        client, profile = self.customer()
        other = self.save(client)
        self.topped_up(client)
        self.buy(client, "the_30_ngay", profile=profile, pay="xu")
        self.admin.execute("UPDATE tuvi.grants SET profile_id=NULL")
        self.assertEqual(self.chat(client, other)["shop"]["questions_left"], 0)
        self.assertEqual(self.wallet(client)["cards"], [])
        self.assertEqual(self.wallet(client)["questions_left"], 0)

    def redeem(self, client: TestClient, code: object, status: int = 200) -> Any:
        reply = client.post(WALLET + "/vouchers", headers=AUTH, json={"code": code})
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, WALLET + "/vouchers", "post")

    def test_a_code_from_staff_to_the_wallet(self) -> None:
        client, _ = self.customer()
        later = (datetime.now(UTC) + timedelta(days=3)).isoformat()
        body = {"code": "tet 2027", "campaign": "Tết", "xu": 10, "uses": 5, "starts_at": None}
        body |= {"ends_at": later, "reason": "Quà Tết"}
        path = ADMIN + "/vouchers"
        reply = self.boss.post(path, headers=AUTH, json=body)
        (made,) = checked(reply, path, "post")["items"]
        self.assertEqual((reply.status_code, made["code"], made["used"]), (201, "TET2027", 0))
        again = self.boss.post(path, headers=AUTH, json=body)
        self.assertEqual((again.status_code, again.json()["code"]), (409, "VOUCHER_EXISTS"))
        for wrong in ({"xu": 0}, {"uses": 10_001}, {"code": "a"}, {"ends_at": None}, {"more": 1}):
            self.assertEqual(self.boss.post(path, headers=AUTH, json=body | wrong).status_code, 422)
        finance = self.member("finance")
        self.assertEqual(finance.post(path, headers=AUTH, json=body).status_code, 403)

        self.assertEqual(self.redeem(client, " Tet2027 "), {"xu": 10, "balance": 10})
        self.assertEqual(self.redeem(client, "TET2027", 409)["code"], "VOUCHER_USED")
        (entry,) = self.wallet(client)["entries"]
        self.assertEqual((entry["kind"], entry["order_id"]), ("gifted", None))
        (made,) = checked(finance.get(path), path, "get")["items"]
        self.assertEqual(made["used"], 1)
        reply = self.boss.post(f"{path}/{made['id']}/close", headers=AUTH, json={"reason": "Xong"})
        (made,) = checked(reply, path + "/{id}/close", "post")["items"]
        self.assertIsNotNone(made["closed_at"])
        self.assertEqual(self.redeem(client, "TET2027", 409)["code"], "VOUCHER_USED")
        trail = self.admin.execute("SELECT action FROM tuvi.audit_log ORDER BY id").fetchall()
        made_by_hand = [row[0] for row in trail if row[0].startswith("voucher")]
        self.assertEqual(made_by_hand, ["voucher.make", "voucher.close"])

    def test_nobody_guesses_codes(self) -> None:
        client, _ = self.customer()
        for _ in range(10):
            self.assertEqual(self.redeem(client, "KHONGCO", 404)["code"], "VOUCHER_UNKNOWN")
        self.assertEqual(self.redeem(client, "KHONGCO", 429)["code"], "VOUCHER_TRIES")

    def test_deleting_a_chart_says_what_is_lost(self) -> None:
        client, profile = self.customer()
        order = self.buy(client, profile=profile)
        self.pay(order)
        impact = checked(
            client.get(f"{PROFILES}/{profile}/impact"), PROFILES + "/{id}/impact", "get"
        )
        self.assertEqual(impact["paid"], len(order["sections"]))
        gone = client.request(
            "DELETE", f"{PROFILES}/{profile}", headers=AUTH, json={"password": PASSWORD}
        )
        self.assertEqual(gone.status_code, 202, gone.text)
        kept = self.order(client, order["id"])
        self.assertEqual((kept["state"], kept["profile"]), ("paid", None))


class StaffTest(SaleCase):
    def work_on(self, person: TestClient, path: str, body: Any, status: int = 200) -> Any:
        reply = person.post(ADMIN + path, headers=AUTH, json=body)
        self.assertEqual(reply.status_code, status, reply.text)
        name = path
        for part in path.split("/"):
            if len(part) == 36:
                name = path.replace(part, "{id}")
        return checked(reply, ADMIN + name, "post")

    def transfers(self, person: TestClient, state: str | None = None) -> Any:
        reply = person.get(TRANSFERS, params={"state": state} if state else {})
        self.assertEqual(reply.status_code, 200, reply.text)
        return checked(reply, TRANSFERS, "get")

    def trail(self) -> list[str]:
        rows = self.admin.execute("SELECT action FROM tuvi.audit_log ORDER BY id").fetchall()
        return [row[0] for row in rows if row[0].split(".")[0] in TRAIL]

    def test_each_role_sees_and_does_its_own_part(self) -> None:
        finance, support, editor = (self.member(r) for r in ("finance", "support", "editor"))
        self.tell(self.message("NGUYEN VAN THU chuyen tien", 50_000))
        for person, seen in ((finance, "NGUYEN VAN THU chuyen tien"), (support, None)):
            (one,) = self.transfers(person, "unknown")["items"]
            self.assertEqual(one["content"], seen)
            self.assertEqual(
                checked(person.get(SALES), SALES, "get")["pending"]["unknown_transfers"], 1
            )
        self.assertEqual(self.trail(), ["transfers.read"])
        for path in (SALES, TRANSFERS, ADMIN + "/orders"):
            self.assertEqual(editor.get(path).status_code, 403)
        change = {"mode": "paused", "revision": 1, "reason": "Thử"}
        price = {"product": "cau_hoi", "xu": 1, "starts_at": None, "reason": "Thử"}
        for person in (finance, support, editor):
            self.assertEqual(person.put(SALES, headers=AUTH, json=change).status_code, 403)
            self.work_on(person, "/prices", price, 403)
        for person in (support, editor, self.boss):
            for path, body in (
                (f"/transfers/{one['id']}/settle", {"code": None, "reason": "Thử"}),
                (f"/transfers/{one['id']}/refund", {"reason": "Thử"}),
                (f"/refunds/{uuid4()}/cancel", {"reason": "Thử"}),
            ):
                self.work_on(person, path, body, 403)

    def test_the_switch(self) -> None:
        now = checked(self.boss.get(SALES), SALES, "get")
        body = {"mode": "off", "revision": now["settings"]["revision"], "reason": "Nghỉ"}
        reply = self.boss.put(SALES, headers=AUTH, json=body)
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(checked(reply, SALES, "put")["settings"]["mode"], "off")
        again = self.boss.put(SALES, headers=AUTH, json=body)
        self.assertEqual((again.status_code, again.json()["code"]), (409, "SETTINGS_CHANGED"))
        for wrong in ({"mode": "x"}, {"revision": "1"}, {"reason": ""}, {"more": 1}):
            reply = self.boss.put(SALES, headers=AUTH, json=body | wrong)
            self.assertEqual(reply.status_code, 422, reply.text)
        self.assertEqual(self.trail(), ["sales.mode"])
        # From now on nobody books money without the key that belongs to this shop.
        mark = self.admin.execute("SELECT key_mark FROM tuvi.shop_settings").fetchone()
        key = shop_key((Path(self.socket) / "profile_key").read_text().strip())
        self.assertEqual(mark, (hashlib.sha256(key.encode()).digest(),))
        client, _ = self.customer()
        self.tell(self.message("chuyen tien", 50_000))
        self.admin.execute("UPDATE tuvi.shop_settings SET key_mark=sha256('another')")
        self.addCleanup(self.admin.execute, "UPDATE tuvi.shop_settings SET key_mark=NULL")
        self.tell(self.message("chuyen tien", 50_000), 503)

    def test_a_price_for_later(self) -> None:
        soon = datetime.now(UTC).replace(microsecond=0) + timedelta(days=3)
        body = {"product": "cau_hoi", "xu": 25, "starts_at": soon.isoformat(), "reason": "Tết"}
        board = self.work_on(self.boss, "/prices", body, 201)
        (row,) = [one for one in board["prices"] if one["product"] == "cau_hoi"]
        self.assertEqual((row["xu"], row["next"]["xu"]), (20, 25))
        self.assertEqual(self.work_on(self.boss, "/prices", body, 409)["code"], "PRICE_EXISTS")
        for wrong in (
            {"starts_at": "2020-01-01T00:00:00Z"},
            {"starts_at": "2027-03-01T00:00:00"},
            {"starts_at": "mai"},
            {"xu": 0},
            {"xu": 2.5},
            {"product": "x"},
        ):
            with self.subTest(wrong):
                self.work_on(self.boss, "/prices", body | wrong, 422)
        client, _ = self.customer()
        self.assertEqual(self.quote(client, "cau_hoi", pay="xu")["total_xu"], 20)

    def test_money_without_a_code_finds_its_order(self) -> None:
        finance = self.member("finance")
        client, profile = self.customer()
        order = self.buy(client, profile=profile)
        self.tell(self.message("chuyen tien", order["total_vnd"]))
        (lost,) = self.transfers(finance, "unknown")["items"]
        path = f"/transfers/{lost['id']}/settle"
        code = order["payment"]["content"]
        for body, status, said in (
            ({"code": "TVA22222222", "reason": "Nhầm"}, 409, "CODE_UNKNOWN"),
            ({"code": "abc", "reason": "Nhầm"}, 422, "VALIDATION_ERROR"),
            ({"code": code, "reason": " "}, 422, "VALIDATION_ERROR"),
        ):
            self.assertEqual(self.work_on(finance, path, body, status)["code"], said)
        settled = self.work_on(finance, path, {"code": code, "reason": "Khách gửi biên lai"})
        self.assertEqual((settled["state"], settled["order_code"]), ("paid", code))
        self.assertIsNone(settled["content"])
        self.assertEqual(self.order(client, order["id"])["state"], "paid")
        self.assertEqual(
            self.work_on(finance, path, {"code": code, "reason": "Lại"}, 409)["code"],
            "ALREADY_SETTLED",
        )
        self.assertEqual(self.trail(), ["transfers.read", "transfer.settle"])

    def test_a_refund_from_the_request_to_the_money(self) -> None:
        finance = self.member("finance")
        client, profile = self.customer()
        order = self.buy(client, profile=profile)
        self.pay(order)
        code = order["payment"]["content"]
        ident = self.ask(client, profile)["id"]
        self.work()
        listed = finance.get(ADMIN + "/orders", params={"code": code})
        (found,) = checked(listed, ADMIN + "/orders", "get")["items"]
        self.assertEqual((found["opened"], found["delivered"]), (len(order["sections"]), 1))
        (paid,) = found["transfers"]
        path = f"/transfers/{paid['id']}/refund"
        refunding = self.work_on(finance, path, {"reason": "Khách đổi ý"})
        refund = refunding["refund"]
        self.assertEqual(
            (refunding["state"], refund["amount_vnd"]), ("refunding", paid["amount_vnd"])
        )
        # Closed at once, the article too.
        self.assertEqual(client.get(f"{READINGS}/{ident}").status_code, 402)
        canceled = self.work_on(finance, f"/refunds/{refund['id']}/cancel", {"reason": "Nhầm"})
        self.assertEqual(canceled["state"], "paid")
        self.assertEqual(client.get(f"{READINGS}/{ident}").status_code, 200)
        refund = self.work_on(finance, path, {"reason": "Khách đổi ý"})["refund"]
        self.tell(self.message(f"hoan {refund['code']}", refund["amount_vnd"], transferType="out"))
        for query in (code, refund["code"]):
            (found,) = finance.get(ADMIN + "/orders", params={"code": query}).json()["items"]
            self.assertEqual(found["transfers"][0]["state"], "refunded")
        # The money that left names what it closed, so nobody tries to find that out again.
        (left,) = [
            one for one in self.transfers(finance, "refunded")["items"] if one["direction"] == "out"
        ]
        self.assertEqual((left["refund"]["id"], left["refund"]["state"]), (refund["id"], "done"))
        self.assertIsNone(left["content"])
        self.assertEqual(finance.get(SALES).json()["pending"]["unknown_out"], 0)
        kept = self.order(client, order["id"])
        self.assertEqual({one["state"] for one in kept["grants"]}, {"refunded"})
        self.assertEqual(self.trail(), ["refund.open", "refund.cancel", "refund.open"])
        month = finance.get(SALES).json()["month"]
        self.assertEqual(month["received_vnd"], month["refunded_vnd"])

    def test_money_that_left_for_no_refund_is_shown(self) -> None:
        finance = self.member("finance")
        self.tell(self.message("phi dich vu", 11_000, transferType="out"))
        pending = checked(finance.get(SALES), SALES, "get")["pending"]
        self.assertEqual((pending["unknown_transfers"], pending["unknown_out"]), (0, 1))
        (fee,) = self.transfers(finance, "out")["items"]
        self.assertEqual((fee["content"], fee["refund"]), ("phi dich vu", None))
        path = f"/transfers/{fee['id']}/settle"
        settled = self.work_on(finance, path, {"code": None, "reason": "Phí ngân hàng"})
        self.assertEqual(settled["state"], "ignored")
        self.assertEqual(finance.get(SALES).json()["pending"]["unknown_out"], 0)

    def test_addresses_take_nothing_else(self) -> None:
        for path, params in (
            (SALES, {"x": "1"}),
            (TRANSFERS, {"state": "x"}),
            (TRANSFERS, {"code": "TVA22222222"}),
            (ADMIN + "/orders", {"code": "TVA1"}),
        ):
            self.assertEqual(self.boss.get(path, params=params).status_code, 422, path)


TRAIL = ("sales", "transfers", "transfer", "refund")


class PretendTest(SaleCase):
    """SHOP_PRETEND: a button of the customer takes the place of the bank."""

    def pretended(self, client: TestClient, ident: str, status: int = 200) -> Any:
        reply = client.post(f"{ORDERS}/{ident}/pretend-payment", headers=AUTH, json={})
        self.assertEqual(reply.status_code, status, reply.text)
        return checked(reply, ORDERS + "/{id}/pretend-payment", "post")

    def switched(self, client: TestClient, on: str = "1") -> TestClient:
        self.enterContext(patch.dict(os.environ, {"SHOP_PRETEND": on}))
        return self.enterContext(
            TestClient(create_app(), base_url="https://testserver", cookies=client.cookies)
        )

    def test_a_button_pays_once(self) -> None:
        first = self.account()
        client = self.switched(first)
        order = self.buy(client, "nap_nho")
        self.assertIs(order["payment"]["pretend"], True)
        paid = self.pretended(client, order["id"])
        self.assertEqual((paid["state"], paid["balance"], paid["payment"]), ("paid", 50, None))
        self.assertEqual(self.pretended(client, order["id"])["balance"], 50)
        rows = self.admin.execute("SELECT amount, reference, state FROM tuvi.transfers").fetchall()
        self.assertEqual(rows, [(50000, "GIALAP-" + order["code"], "paid")])

    def test_two_at_once_pay_once(self) -> None:
        first = self.account()
        client = self.switched(first)
        order = self.buy(client, "nap_nho")
        with ThreadPoolExecutor(4) as pool:
            seen = [*pool.map(lambda _: self.pretended(client, order["id"])["balance"], range(4))]
        self.assertEqual(set(seen), {50})
        self.assertEqual(self.wallet(client)["balance"], 50)

    def test_what_it_does_not_pay(self) -> None:
        first = self.account()
        client = self.switched(first)
        order = self.buy(client, "nap_nho")
        stranger = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
        self.assertEqual(self.pretended(stranger, order["id"], 401)["code"], "UNAUTHENTICATED")
        self.assertEqual(self.pretended(client, str(uuid4()), 404)["code"], "NOT_FOUND")
        bare = client.post(f"{ORDERS}/{order['id']}/pretend-payment", json={})
        self.assertEqual(bare.status_code, 403)
        quote = self.quote(client, "nap_nho")
        self.assertEqual(self.pretended(client, quote["id"], 409)["code"], "ORDER_CLOSED")
        reply = client.post(f"{ORDERS}/{order['id']}/cancel", headers=AUTH, json={})
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(self.pretended(client, order["id"], 409)["code"], "ORDER_CLOSED")
        self.assertEqual(self.wallet(client)["balance"], 0)
        # No message of a bank is heard here.
        self.assertEqual(client.post(WEBHOOK, json={}).status_code, 404)

    def test_it_is_not_there_unless_switched_on(self) -> None:
        first = self.account()
        client = self.switched(first, "0")
        order = self.buy(client, "nap_nho")
        self.assertIs(order["payment"]["pretend"], False)
        reply = client.post(f"{ORDERS}/{order['id']}/pretend-payment", headers=AUTH, json={})
        self.assertEqual(reply.status_code, 404)
        self.assertEqual(self.order(client, order["id"])["state"], "waiting")


class SwitchTest(SaleCase):
    def test_prices_are_for_everybody_and_messages_of_the_bank_need_https(self) -> None:
        # The edge passes the price list on like the other public pages, without saying https.
        with TestClient(create_app(), base_url="http://testserver") as plain:
            self.assertEqual(plain.get(PRODUCTS_PATH).status_code, 200)
            self.assertEqual(plain.post(WEBHOOK, json={}).status_code, 403)

    def test_the_shop_needs_its_settings(self) -> None:
        for name, value in (
            ("SHOP_ENABLED", "yes"),
            ("ACCOUNTS_ENABLED", "0"),
            ("SHOP_BANK_BIN", "9704"),
            ("SHOP_ACCOUNT_NUMBER", ""),
            ("SHOP_ACCOUNT_HOLDER", ""),
        ):
            with self.subTest(name), patch.dict(os.environ, {name: value}):
                with self.assertRaises(ValueError):
                    create_app()
        with patch.dict(os.environ, {"SHOP_ENABLED": "0"}), self.client() as client:
            for path in (PRODUCTS_PATH, ORDERS, WALLET, SALES):
                self.assertEqual(client.get(path).status_code, 404)

    def client(self) -> TestClient:
        return TestClient(create_app(), base_url="https://testserver")

    def test_production_takes_no_real_money_and_no_strangers(self) -> None:
        right = {
            "APP_ENV": "production",
            "MAIL_ENABLED": "1",
            "ACCOUNT_EMAILS": "one@example.com,two@example.com",
            "SHOP_PRETEND": "1",
        }
        with patch.dict(os.environ, right):
            create_app()
            for wrong in (
                {"SHOP_PRETEND": "0"},
                {"SHOP_ENABLED": "0"},
                {"SHOP_PRETEND": "yes"},
                {"MAIL_ENABLED": "0"},
                {"ACCOUNT_EMAILS": "example.test"},
                {"ACCOUNT_EMAILS": "one@example.com,example.com"},
                {"ACCOUNT_EMAILS": ""},
            ):
                with self.subTest(wrong), patch.dict(os.environ, wrong):
                    with self.assertRaises(ValueError):
                        create_app()

    def test_every_product_has_a_price(self) -> None:
        reply: Response = self.boss.get(PRODUCTS_PATH)
        body = checked(reply, PRODUCTS_PATH, "get")
        self.assertEqual([one["id"] for one in body["products"]], [*PRODUCTS])
        self.assertNotIn("tat_ach", [one["id"] for one in body["sections"]])
