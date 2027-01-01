"""FR-57 to FR-61, FR-64. What money may do, asked of PostgreSQL itself, without the API."""

import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg

from tests.unit.test_db_foundation import TemporaryPostgres

KEY = "k" * 64
MOMENT = datetime(2027, 1, 1, 3, tzinfo=UTC)
BOUGHT = ["menh", "quan_loc", "phuc_duc"]


class ShopCase(TemporaryPostgres):
    """People with saved charts who order by SQL, the way the API does it."""

    db: psycopg.Connection[tuple[Any, ...]]

    def refund(self, transfer: UUID, staff: UUID) -> tuple[UUID | None, str | None]:
        row = self.api.execute(
            "SELECT * FROM tuvi.open_refund(%s,%s)", (transfer, staff)
        ).fetchone()
        assert row is not None
        return row[0], row[1]

    def setUp(self) -> None:
        self.db = self.enterContext(self.connect("bootstrap"))
        self.db.execute("TRUNCATE tuvi.accounts CASCADE")
        self.db.execute("UPDATE tuvi.shop_settings SET mode='open'")
        self.api = self.enterContext(self.connect("tuvi_api"))
        self.sent = 0

    def one(self, sql: str, *values: Any) -> Any:
        row = self.db.execute(sql, values).fetchone()
        assert row is not None
        return row[0] if len(row) == 1 else row

    def person(self, xu: int = 0) -> UUID:
        ident: UUID = self.one(
            "INSERT INTO tuvi.accounts(email,password_salt,password_digest,verified_at)"
            " VALUES (%s,decode(repeat('00',16),'hex'),sha256('x'),now()) RETURNING id",
            f"{uuid4().hex}@example.test",
        )
        if xu:
            order = self.order(ident, "nap_nho", tops_up=xu, total_xu=xu)
            self.pay(self.code(order), amount=xu * 1000)
            self.assertEqual(self.balance(ident), xu)
        return ident

    def profile(self, owner: UUID) -> UUID:
        ident: UUID = self.one(
            "INSERT INTO tuvi.profiles(owner_id,encrypted_data) VALUES (%s,'x') RETURNING id", owner
        )
        return ident

    def quote(
        self,
        owner: UUID,
        product: str = "tron_la_so",
        profile: UUID | None = None,
        sections: list[str] | None = None,
        questions: int = 0,
        tops_up: int = 0,
        total_xu: int = 27,
        pay: str = "bank",
    ) -> UUID:
        row = self.api.execute(
            """
            INSERT INTO tuvi.orders(owner_id,profile_id,product,product_version,sections,questions,
                tops_up,unit_xu,total_xu,pay,expires_at)
            VALUES (%s,%s,%s,1,%s,%s,%s,%s,%s,%s,clock_timestamp()+interval '15 minutes')
            RETURNING id
            """,
            (
                owner,
                profile,
                product,
                sections or [],
                questions,
                tops_up,
                total_xu // max(len(sections or []), 1),
                total_xu,
                pay,
            ),
        ).fetchone()
        assert row is not None
        ident: UUID = row[0]
        return ident

    def confirm(self, order: UUID, owner: UUID) -> tuple[UUID | None, str | None]:
        row = self.api.execute("SELECT * FROM tuvi.confirm_order(%s,%s)", (order, owner)).fetchone()
        assert row is not None
        return row[0], row[1]

    def order(self, owner: UUID, *args: Any, **what: Any) -> UUID:
        ident, refused = self.confirm(self.quote(owner, *args, **what), owner)
        self.assertIsNone(refused)
        assert ident is not None
        return ident

    def whole(self, owner: UUID, profile: UUID, pay: str = "bank") -> UUID:
        return self.order(owner, "tron_la_so", profile, BOUGHT, questions=6, pay=pay)

    def code(self, order: UUID) -> str:
        return str(self.one("SELECT code FROM tuvi.orders WHERE id=%s", order))

    def pay(
        self,
        *codes: str,
        amount: int,
        webhook: int | None = None,
        api: UUID | None = None,
        way: str = "in",
        reference: str = "FT1",
        moment: datetime = MOMENT,
        db: psycopg.Connection[tuple[Any, ...]] | None = None,
    ) -> tuple[UUID, str, bool]:
        if webhook is None and api is None:
            self.sent += 1
            webhook, reference = self.sent, f"FT-{self.sent}"
        row = (
            (db or self.api)
            .execute(
                "SELECT * FROM tuvi.book_transfer(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (webhook, api, way, amount, reference, moment, [*codes], "NGUYEN VAN THU", KEY),
            )
            .fetchone()
        )
        assert row is not None
        return row[0], row[1], row[2]

    def balance(self, owner: UUID) -> int:
        return int(self.one("SELECT tuvi.xu_balance(%s)", owner))

    def open(self, profile: UUID) -> set[str]:
        return {
            row[0]
            for row in self.db.execute(
                "SELECT section FROM tuvi.grants WHERE profile_id=%s AND returned_at IS NULL"
                " AND section IS NOT NULL",
                (profile,),
            )
        }

    def grant(self, order: UUID, section: str | None) -> UUID:
        ident: UUID = self.one(
            "SELECT id FROM tuvi.grants WHERE order_id=%s AND section IS NOT DISTINCT FROM %s",
            order,
            section,
        )
        return ident

    def give_back(self, grant: UUID, owner: UUID) -> str | None:
        row = self.api.execute("SELECT tuvi.return_grant(%s,%s)", (grant, owner)).fetchone()
        assert row is not None
        said: str | None = row[0]
        return said

    def reading(self, owner: UUID, profile: UUID | None, palace: str, state: str) -> UUID:
        """What the API and the worker would leave behind."""
        ended = state in ("ready", "needs_review", "canceled")
        ident: UUID = self.one(
            """
            INSERT INTO tuvi.readings(owner_id,profile_id,request_key,palace,fingerprint,
                knowledge_version,model,reader,simulated,prompt,max_tokens,timeout_seconds,
                encrypted_pack,reserved,state,finished_at,encrypted_article,reason)
            VALUES (%s,%s,gen_random_uuid(),%s,repeat('a',64),'v','m','m',true,'p',1000,30,'x',0,
                %s,CASE WHEN %s THEN now() END,CASE WHEN %s THEN 'x'::bytea END,
                CASE WHEN %s THEN 'off' END)
            RETURNING id
            """,
            owner,
            profile,
            palace,
            state,
            ended,
            state == "ready",
            ended and state != "ready",
        )
        return ident

    def ask(self, owner: UUID, grant: UUID, returned: bool = False) -> None:
        self.db.execute(
            "INSERT INTO tuvi.turns(owner_id,kind,grant_id,returned) VALUES (%s,'question',%s,%s)",
            (owner, grant, returned),
        )


class PaymentTest(ShopCase):
    def test_the_same_event_ten_times_opens_everything_once(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        code = self.code(self.whole(owner, profile))
        replies = [self.pay(code, amount=27_000, webhook=900) for _ in range(10)]
        self.assertEqual([fresh for *_, fresh in replies], [True] + [False] * 9)
        self.assertEqual({(ident, state) for ident, state, _ in replies}, {(replies[0][0], "paid")})
        self.assertEqual(self.open(profile), set(BOUGHT))
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.grants"), 4)
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.transfers"), 1)
        self.assertEqual(self.balance(owner), 0)

    def test_ten_at_the_same_moment_do_the_same(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        code = self.code(self.whole(owner, profile))

        def send(_: int) -> tuple[UUID, str, bool]:
            with self.connect("tuvi_api") as db:
                return self.pay(code, amount=27_000, webhook=901, db=db)

        with ThreadPoolExecutor(10) as pool:
            replies = list(pool.map(send, range(10)))
        self.assertEqual(sum(fresh for *_, fresh in replies), 1)
        self.assertEqual(self.open(profile), set(BOUGHT))
        self.assertEqual(self.balance(owner), 0)

    def test_money_that_does_not_fit_becomes_xu(self) -> None:
        for amount, why, worth in ((26_999, "short", 26), (30_500, "over", 30)):
            with self.subTest(why):
                owner = self.person()
                profile = self.profile(owner)
                order = self.whole(owner, profile)
                ident, state, _ = self.pay(self.code(order), amount=amount)
                self.assertEqual(state, "converted")
                self.assertEqual(
                    self.one("SELECT why,order_id FROM tuvi.transfers WHERE id=%s", ident),
                    (why, order),
                )
                self.assertEqual((self.balance(owner), self.open(profile)), (worth, set()))

    def test_a_second_payment_and_one_too_small(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        code = self.code(self.whole(owner, profile))
        self.assertEqual(self.pay(code, amount=27_000)[1], "paid")
        self.assertEqual(self.pay(code, amount=27_000)[1], "converted")
        self.assertEqual(self.balance(owner), 27)
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.grants WHERE section IS NOT NULL"), 3)
        self.assertEqual(self.pay(code, amount=900)[1], "ignored")
        self.assertEqual(self.balance(owner), 27)
        # A top-up has no section that could be in the way, and is not given out twice either.
        top_up = self.code(self.order(owner, "nap_vua", tops_up=105, total_xu=100))
        for state, balance in (("paid", 132), ("converted", 232)):
            ident, said, _ = self.pay(top_up, amount=100_000)
            self.assertEqual((said, self.balance(owner)), (state, balance))
        self.assertEqual(self.one("SELECT why FROM tuvi.transfers WHERE id=%s", ident), "second")

    def test_late_money_still_buys_even_after_the_order_was_canceled(self) -> None:
        for canceled in (False, True):
            with self.subTest(canceled=canceled):
                owner = self.person()
                profile = self.profile(owner)
                order = self.whole(owner, profile)
                if canceled:
                    self.assertTrue(
                        self.one("SELECT tuvi.cancel_order(%s,%s)", order, owner),
                    )
                else:
                    self.db.execute(
                        "UPDATE tuvi.orders SET expires_at=%s WHERE id=%s",
                        (datetime(2026, 1, 1, tzinfo=UTC), order),
                    )
                ident, state, _ = self.pay(self.code(order), amount=27_000)
                self.assertEqual(state, "paid")
                self.assertEqual(
                    self.one("SELECT why FROM tuvi.transfers WHERE id=%s", ident), "late"
                )
                self.assertEqual(self.open(profile), set(BOUGHT))

    def test_two_orders_for_one_section_open_it_once(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        whole = self.whole(owner, profile)
        other = self.order(owner, "tron_la_so", profile, ["menh"], questions=2, total_xu=9)
        self.assertEqual(self.pay(self.code(other), amount=9_000)[1], "paid")
        ident, state, _ = self.pay(self.code(whole), amount=27_000)
        self.assertEqual(state, "converted")
        self.assertEqual(self.one("SELECT why FROM tuvi.transfers WHERE id=%s", ident), "conflict")
        self.assertEqual((self.balance(owner), self.open(profile)), (27, {"menh"}))

    def test_a_chart_deleted_before_the_money_came(self) -> None:
        for gone in (
            "DELETE FROM tuvi.profiles WHERE id=%s",
            # Asked for, and not swept yet.
            "UPDATE tuvi.profiles SET deleted_at=now() WHERE id=%s",
        ):
            with self.subTest(gone):
                owner = self.person()
                profile = self.profile(owner)
                code = self.code(self.whole(owner, profile))
                self.db.execute(gone, (profile,))
                self.assertEqual(self.pay(code, amount=27_000)[1], "converted")
                self.assertEqual(self.balance(owner), 27)

    def test_the_message_and_the_list_tell_of_one_transfer(self) -> None:
        for first in ("webhook", "api"):
            with self.subTest(first):
                owner = self.person()
                profile = self.profile(owner)
                code, ref = self.code(self.whole(owner, profile)), uuid4().hex
                told: list[dict[str, Any]] = [
                    {"webhook": 7000 + len(first)},
                    {"api": uuid4()},
                ]
                if first == "api":
                    told.reverse()
                replies = [self.pay(code, amount=27_000, reference=ref, **who) for who in told * 2]
                self.assertEqual([fresh for *_, fresh in replies], [True, False, False, False])
                self.assertEqual(len({ident for ident, *_ in replies}), 1)
                self.assertEqual(self.balance(owner), 0)

    def test_one_transfer_told_in_other_words_waits_for_a_look(self) -> None:
        owner = self.person()
        code = self.code(self.whole(owner, self.profile(owner)))
        self.pay(code, amount=27_000, webhook=8000, reference="FT1")
        ident, state, _ = self.pay(code, amount=27_000, api=uuid4(), reference="")
        self.assertEqual(state, "unknown")
        self.assertEqual(self.one("SELECT why FROM tuvi.transfers WHERE id=%s", ident), "twin")
        self.assertEqual(self.balance(owner), 0)
        # Not even when the message about it comes after all.
        late = self.pay(code, amount=27_000, webhook=8001, reference="")
        self.assertEqual(late, (ident, "unknown", False))
        # Nor another one, until somebody has looked at the first.
        self.assertEqual(self.pay(code, amount=27_000, api=uuid4(), reference="FT9")[1], "unknown")

    def test_two_transfers_of_a_bank_without_references(self) -> None:
        owner = self.person()
        code = self.code(self.whole(owner, self.profile(owner)))
        self.pay(code, amount=27_000, webhook=8100, reference="")
        # Nobody merges them, or the second sum would be gone without a trace.
        later = MOMENT + timedelta(minutes=5)
        second = self.pay(code, amount=27_000, api=uuid4(), reference="", moment=later)
        self.assertEqual((second[1], second[2]), ("unknown", True))
        self.assertFalse(self.pay(code, amount=27_000, api=uuid4(), reference="")[2])

    def test_two_people_pay_the_same_in_the_same_second(self) -> None:
        codes, charts, owners = [], [], []
        for _ in range(2):
            owners.append(self.person())
            charts.append(self.profile(owners[-1]))
            codes.append(self.code(self.whole(owners[-1], charts[-1])))
        # The message about the second never came, and the list names that one first.
        self.pay(codes[0], amount=27_000, webhook=8200, reference="")
        told = [self.pay(code, amount=27_000, api=uuid4(), reference="") for code in codes[::-1]]
        self.assertEqual(
            [(state, fresh) for _, state, fresh in told], [("paid", True), ("paid", False)]
        )
        for owner, chart in zip(owners, charts, strict=True):
            self.assertEqual((self.balance(owner), self.open(chart)), (0, set(BOUGHT)))

    def test_the_list_knows_the_code_the_message_left_out(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        code = self.code(self.whole(owner, profile))
        first = self.pay(amount=27_000, webhook=8300, reference="R")
        self.assertEqual(first[1], "unknown")
        again = self.pay(code, amount=27_000, api=uuid4(), reference="R")
        self.assertEqual(again, (first[0], "paid", False))
        self.assertEqual((self.balance(owner), self.open(profile)), (0, set(BOUGHT)))
        # What staff have put aside stays where they put it.
        other = self.code(self.whole(owner, self.profile(owner)))
        aside = self.pay(amount=27_000, webhook=8301, reference="S")[0]
        self.assertIsNone(self.one("SELECT tuvi.settle_transfer(%s,NULL)", aside))
        told = self.pay(other, amount=27_000, api=uuid4(), reference="S")
        self.assertEqual(told, (aside, "ignored", False))

    def test_money_without_a_known_code_waits(self) -> None:
        self.assertEqual(self.pay("TVA22222222", amount=27_000)[1], "unknown")
        ident, state, _ = self.pay(amount=27_000)
        self.assertEqual(state, "unknown")
        self.assertNotIn(
            b"NGUYEN",
            bytes(self.one("SELECT encrypted_content FROM tuvi.transfers WHERE id=%s", ident)),
        )


class BuyingTest(ShopCase):
    def test_confirming_twice_and_from_a_second_tab(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        first, second = (
            self.quote(owner, "tron_la_so", profile, BOUGHT, questions=6) for _ in range(2)
        )

        def confirm(ident: UUID) -> tuple[Any, ...] | None:
            with self.connect("tuvi_api") as db:
                return db.execute(
                    "SELECT * FROM tuvi.confirm_order(%s,%s)", (ident, owner)
                ).fetchone()

        with ThreadPoolExecutor(2) as pool:
            replies = list(pool.map(confirm, (first, second)))
        self.assertEqual(len({*replies}), 1, replies)
        self.assertIsNone((replies[0] or (0, 0))[1])
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.orders"), 1)

    def test_an_order_that_ran_out_is_made_again(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        old = self.whole(owner, profile)
        self.db.execute("UPDATE tuvi.orders SET expires_at=now() WHERE id=%s", (old,))
        self.assertNotEqual(self.whole(owner, profile), old)

    def test_what_was_paid_is_not_canceled(self) -> None:
        owner = self.person()
        order = self.whole(owner, self.profile(owner))
        self.assertFalse(self.one("SELECT tuvi.cancel_order(%s,%s)", order, self.person()))
        self.pay(self.code(order), amount=27_000)
        self.assertFalse(self.one("SELECT tuvi.cancel_order(%s,%s)", order, owner))
        self.assertEqual(self.one("SELECT state FROM tuvi.orders WHERE id=%s", order), "paid")

    def test_two_tabs_cannot_spend_the_same_xu(self) -> None:
        owner = self.person(xu=27)
        profiles = [self.profile(owner) for _ in range(4)]
        quotes = [
            self.quote(owner, "mot_phan", p, ["menh"], total_xu=15, pay="xu") for p in profiles
        ]

        def confirm(ident: UUID) -> Any:
            with self.connect("tuvi_api") as db:
                row = db.execute(
                    "SELECT * FROM tuvi.confirm_order(%s,%s)", (ident, owner)
                ).fetchone()
                assert row
                return row[1]

        with ThreadPoolExecutor(4) as pool:
            refused = list(pool.map(confirm, quotes))
        self.assertEqual(sorted(map(str, refused)), ["None", "XU_SHORT", "XU_SHORT", "XU_SHORT"])
        self.assertEqual(self.balance(owner), 12)

    def test_what_is_refused(self) -> None:
        owner, stranger = self.person(xu=100), self.person()
        profile = self.profile(owner)
        quote = self.quote(owner, "mot_phan", profile, ["menh"], total_xu=15, pay="xu")
        self.assertEqual(self.confirm(quote, stranger), (None, "NOT_FOUND"))
        for mode in ("off", "paused"):
            self.db.execute("UPDATE tuvi.shop_settings SET mode=%s", (mode,))
            self.assertEqual(self.confirm(quote, owner), (None, "SHOP_CLOSED"))
        self.db.execute("UPDATE tuvi.shop_settings SET mode='open'")
        old = self.quote(owner, "mot_phan", profile, ["menh"], total_xu=15, pay="xu")
        self.db.execute("UPDATE tuvi.orders SET expires_at=now() WHERE id=%s", (old,))
        self.assertEqual(self.confirm(old, owner), (None, "QUOTE_EXPIRED"))
        self.assertEqual(self.confirm(quote, owner), (quote, None))
        again = self.quote(owner, "mot_phan", profile, ["menh"], total_xu=15, pay="xu")
        self.assertEqual(self.confirm(again, owner), (None, "ALREADY_OPEN"))
        self.assertEqual(self.balance(owner), 85)
        for _ in range(10):
            self.order(owner, "tron_la_so", self.profile(owner), ["menh"], total_xu=9)
        last = self.quote(owner, "tron_la_so", self.profile(owner), ["menh"], total_xu=9)
        self.assertEqual(self.confirm(last, owner), (None, "TOO_MANY_ORDERS"))

    def test_a_closed_shop_still_takes_money_for_old_orders(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        code = self.code(self.whole(owner, profile))
        self.db.execute("UPDATE tuvi.shop_settings SET mode='off'")
        self.assertEqual(self.pay(code, amount=27_000)[1], "paid")
        self.assertEqual(self.open(profile), set(BOUGHT))

    def test_only_quotes_are_swept(self) -> None:
        owner = self.person()
        waiting = self.whole(owner, self.profile(owner))
        self.quote(owner, "cau_hoi", questions=10, total_xu=20, pay="xu")
        self.db.execute("UPDATE tuvi.orders SET expires_at=now()-interval '2 hours'")
        self.api.execute("SELECT tuvi.purge_quotes()")
        self.assertEqual(self.one("SELECT array_agg(id) FROM tuvi.orders"), [waiting])


class ReturnTest(ShopCase):
    def bought(self) -> tuple[UUID, UUID, UUID]:
        owner = self.person(xu=27)
        profile = self.profile(owner)
        return owner, profile, self.whole(owner, profile, pay="xu")

    def test_a_section_nobody_wrote_gives_its_xu_back_once(self) -> None:
        owner, profile, order = self.bought()
        grant = self.grant(order, "menh")
        self.assertEqual(self.give_back(grant, self.person()), "NOT_FOUND")
        self.assertIsNone(self.give_back(grant, owner))
        self.assertIsNone(self.give_back(grant, owner))
        self.assertEqual(self.balance(owner), 9)
        self.assertEqual(self.open(profile), {"quan_loc", "phuc_duc"})
        self.assertEqual(self.one("SELECT tuvi.questions_left(%s)", self.grant(order, None)), 4)
        # It can be bought again.
        self.order(owner, "tron_la_so", profile, ["menh"], questions=2, total_xu=9, pay="xu")
        self.assertEqual(self.balance(owner), 0)

    def test_a_section_that_was_delivered_or_is_on_its_way(self) -> None:
        for state, said in (
            ("ready", "DELIVERED"),
            ("running", "READING_RUNNING"),
            ("needs_review", None),
            ("canceled", None),
        ):
            with self.subTest(state):
                owner, profile, order = self.bought()
                self.reading(owner, profile, "menh", state)
                self.assertEqual(self.give_back(self.grant(order, "menh"), owner), said)

    def test_questions_that_came_along_cannot_be_kept(self) -> None:
        """Otherwise whoever buys, asks and gives back again would ask for free for ever."""
        owner, _, order = self.bought()
        along = self.grant(order, None)
        self.ask(owner, along)
        self.ask(owner, along, returned=True)
        self.assertEqual(self.one("SELECT tuvi.questions_left(%s)", along), 5)
        said = [self.give_back(self.grant(order, section), owner) for section in BOUGHT]
        self.assertEqual(said, [None, None, "QUESTIONS_USED"])
        self.assertEqual(self.balance(owner), 18)
        self.assertEqual(self.one("SELECT tuvi.questions_left(%s)", along), 1)
        self.assertEqual(self.give_back(along, owner), "DELIVERED")

    def test_all_of_it_goes_back_with_its_questions(self) -> None:
        owner, profile, order = self.bought()
        for section in BOUGHT:
            self.assertIsNone(self.give_back(self.grant(order, section), owner))
        self.assertEqual((self.balance(owner), self.open(profile)), (27, set()))
        self.assertEqual(self.one("SELECT tuvi.questions_left(%s)", self.grant(order, None)), 0)

    def test_a_pack_of_questions(self) -> None:
        owner = self.person(xu=40)
        used, whole = (
            self.grant(self.order(owner, "cau_hoi", questions=10, total_xu=20, pay="xu"), None)
            for _ in range(2)
        )
        self.ask(owner, used)
        self.assertEqual(self.give_back(used, owner), "DELIVERED")
        self.assertIsNone(self.give_back(whole, owner))
        self.assertEqual(self.balance(owner), 20)

    def test_a_question_waits_while_its_pack_goes_back(self) -> None:
        owner = self.person(xu=20)
        pack = self.grant(self.order(owner, "cau_hoi", questions=10, total_xu=20, pay="xu"), None)
        with self.connect("tuvi_api") as asking, asking.transaction():
            asking.execute("SELECT pg_advisory_xact_lock(71007)")
            self.api.execute("SET lock_timeout='200ms'")
            with self.assertRaises(psycopg.errors.LockNotAvailable):
                self.give_back(pack, owner)


class CardTest(ShopCase):
    """FR-31. Three questions a day about one chart."""

    def card(self, owner: UUID, profile: UUID, pay: str = "xu", days: int = 30) -> UUID:
        quote = self.quote(owner, "the_30_ngay", profile, questions=3 * days, total_xu=49, pay=pay)
        # The API may write the days of a card only while it makes the quote.
        self.db.execute("UPDATE tuvi.orders SET card_days=%s WHERE id=%s", (days, quote))
        return quote

    def today(self, grant: UUID) -> int:
        row = self.api.execute("SELECT tuvi.questions_today(%s)", (grant,)).fetchone()
        assert row is not None
        return int(row[0])

    def test_three_a_day_and_over_at_the_end(self) -> None:
        owner = self.person(xu=50)
        profile = self.profile(owner)
        order, refused = self.confirm(self.card(owner, profile), owner)
        assert order is not None and refused is None
        grant = self.grant(order, None)
        self.assertEqual(
            self.one(
                "SELECT per_day, ends_at - granted_at > interval '29 days' FROM tuvi.grants"
                " WHERE id=%s",
                grant,
            ),
            (3, True),
        )
        self.assertEqual(self.today(grant), 3)
        for left in (2, 1, 0, 0):
            self.ask(owner, grant)
            self.assertEqual(self.today(grant), left)
        # An answer that failed gives its question back, and tomorrow is another day.
        self.ask(owner, grant, returned=True)
        self.assertEqual(self.today(grant), 0)
        self.db.execute("UPDATE tuvi.turns SET at=at-interval '1 day' WHERE grant_id=%s", (grant,))
        self.assertEqual(self.today(grant), 3)
        self.assertEqual(self.one("SELECT tuvi.questions_left(%s)", grant), 86)
        self.db.execute(
            "UPDATE tuvi.grants SET granted_at=granted_at-interval '31 days',"
            " ends_at=ends_at-interval '31 days' WHERE id=%s",
            (grant,),
        )
        self.assertEqual(
            (self.today(grant), self.one("SELECT tuvi.questions_left(%s)", grant)), (0, 0)
        )
        # Nothing comes back for days that are over, and the next card may begin.
        self.assertEqual(self.give_back(grant, owner), "DELIVERED")
        self.assertIsNone(self.confirm(self.card(owner, profile, "bank"), owner)[1])

    def test_one_card_at_a_time(self) -> None:
        owner = self.person(xu=150)
        profile, other = self.profile(owner), self.profile(owner)
        first, second = self.card(owner, profile), self.card(owner, profile)
        late = self.order_of(self.card(owner, profile, "bank"), owner)
        order = self.order_of(first, owner)
        self.assertEqual(self.confirm(second, owner), (None, "ALREADY_OPEN"))
        self.assertEqual(self.balance(owner), 101)
        # Money for a second one turns into xu.
        self.assertEqual(self.pay(self.code(late), amount=49_000)[1], "converted")
        self.assertEqual(self.balance(owner), 150)
        self.order_of(self.card(owner, other), owner)
        self.assertIsNone(self.give_back(self.grant(order, None), owner))
        self.assertEqual(self.balance(owner), 150)
        self.order_of(second, owner)

    def test_a_canceled_refund_never_gives_a_second_card(self) -> None:
        staff, owner = self.person(), self.person()
        profile = self.profile(owner)
        orders = [self.order_of(self.card(owner, profile, "bank"), owner)]
        paid, *_ = self.pay(self.code(orders[0]), amount=49_000)
        refund, _ = self.refund(paid, staff)
        # Nothing was bought meanwhile: the card runs on.
        self.assertIsNone(self.one("SELECT tuvi.cancel_refund(%s)", refund))
        refund, _ = self.refund(paid, staff)
        orders.append(self.order_of(self.card(owner, profile, "bank"), owner))
        self.assertEqual(self.pay(self.code(orders[1]), amount=49_000)[1], "paid")
        self.assertEqual(self.one("SELECT tuvi.cancel_refund(%s)", refund), "ALREADY_OPEN")
        running = "SELECT count(*) FROM tuvi.grants WHERE returned_at IS NULL AND ends_at > now()"
        self.assertEqual(self.one(running), 1)

    def order_of(self, quote: UUID, owner: UUID) -> UUID:
        ident, refused = self.confirm(quote, owner)
        self.assertIsNone(refused)
        assert ident is not None
        return ident

    def test_a_card_for_a_chart_that_is_gone(self) -> None:
        owner = self.person(xu=50)
        quote = self.card(owner, self.profile(owner))
        self.db.execute("UPDATE tuvi.profiles SET deleted_at=now()")
        self.assertEqual(self.confirm(quote, owner), (None, "ALREADY_OPEN"))
        self.assertEqual(self.balance(owner), 50)


class VoucherTest(ShopCase):
    """FR-60. Codes that give xu, once for each person and never more often than planned."""

    def voucher(self, code: str = "TETDINHMUI", uses: int = 2, xu: int = 10, **when: str) -> UUID:
        ident: UUID = self.one(
            "INSERT INTO tuvi.vouchers(code,campaign,xu,uses,starts_at,ends_at,made_by)"
            " VALUES (%s,'Tết',%s,%s,now()+%s::interval,now()+%s::interval,%s) RETURNING id",
            code,
            xu,
            uses,
            when.get("starts", "-1 day"),
            when.get("ends", "1 day"),
            self.person(),
        )
        return ident

    def redeem(
        self, owner: UUID, code: str = "TETDINHMUI", db: psycopg.Connection[Any] | None = None
    ) -> tuple[int | None, str | None]:
        row = (db or self.api).execute("SELECT * FROM tuvi.redeem_voucher(%s,%s)", (code, owner))
        said = row.fetchone()
        assert said is not None
        return said[0], said[1]

    def test_once_each_until_they_are_gone(self) -> None:
        self.voucher()
        first, second, third = (self.person() for _ in range(3))
        self.assertEqual(self.redeem(first), (10, None))
        self.assertEqual(self.redeem(first), (None, "VOUCHER_USED"))
        self.assertEqual(self.redeem(second), (10, None))
        self.assertEqual(self.redeem(third), (None, "VOUCHER_GONE"))
        self.assertEqual([self.balance(one) for one in (first, second, third)], [10, 10, 0])
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.xu_entries WHERE kind='gifted'"), 2)

    def test_ten_at_the_same_moment(self) -> None:
        self.voucher(uses=3)
        people = [self.person() for _ in range(10)]

        def ask(owner: UUID) -> int | None:
            with self.connect("tuvi_api") as db:
                return self.redeem(owner, db=db)[0]

        with ThreadPoolExecutor(10) as pool:
            given = [*pool.map(ask, people)]
        self.assertEqual(sorted(given, key=str), [10, 10, 10] + [None] * 7)
        with ThreadPoolExecutor(5) as pool:
            self.voucher("MOTLAN", uses=9)
            owner = self.person()

            def again(_: int) -> int | None:
                with self.connect("tuvi_api") as db:
                    return self.redeem(owner, "MOTLAN", db)[0]

            self.assertEqual(sum(one == 10 for one in pool.map(again, range(5))), 1)
        self.assertEqual(self.balance(owner), 10)

    def test_what_gives_nothing(self) -> None:
        owner = self.person()
        self.voucher("CHUADEN", starts="1 hour")
        self.voucher("HETHAN", ends="-1 hour")
        closed = self.voucher("DADONG")
        self.api.execute("UPDATE tuvi.vouchers SET closed_at=now() WHERE id=%s", (closed,))
        self.voucher("CONHAN")
        for code, why in (
            ("KHONGCO", "VOUCHER_UNKNOWN"),
            ("CHUADEN", "VOUCHER_EARLY"),
            ("HETHAN", "VOUCHER_EXPIRED"),
            ("DADONG", "VOUCHER_EXPIRED"),
        ):
            self.assertEqual(self.redeem(owner, code), (None, why))
        self.db.execute("UPDATE tuvi.shop_settings SET mode='paused'")
        self.assertEqual(self.redeem(owner, "CONHAN"), (None, "SHOP_CLOSED"))
        self.assertEqual(self.balance(owner), 0)

    def test_the_api_gives_no_xu_by_itself(self) -> None:
        voucher, owner = self.voucher(), self.person()
        for sql, values in (
            ("INSERT INTO tuvi.voucher_uses(voucher_id,owner_id) VALUES (%s,%s)", (voucher, owner)),
            ("DELETE FROM tuvi.voucher_uses", ()),
            ("UPDATE tuvi.vouchers SET xu=1000", ()),
            ("UPDATE tuvi.vouchers SET uses=1000", ()),
            (
                "INSERT INTO tuvi.xu_entries(owner_id,kind,ref,amount) VALUES (%s,'gifted',%s,5)",
                (owner, voucher),
            ),
        ):
            with self.subTest(sql), self.assertRaises(psycopg.errors.InsufficientPrivilege):
                self.api.execute(sql, values)


class RefundTest(ShopCase):
    def out(self, refund: UUID, amount: int) -> str:
        code = self.one("SELECT code FROM tuvi.refunds WHERE id=%s", refund)
        return self.pay(code, amount=amount, way="out")[1]

    def state(self, transfer: UUID) -> str:
        return str(self.one("SELECT state FROM tuvi.transfers WHERE id=%s", transfer))

    def test_money_goes_back_when_it_was_seen_leaving(self) -> None:
        staff, owner = self.person(), self.person()
        profile = self.profile(owner)
        paid, *_ = self.pay(self.code(self.whole(owner, profile)), amount=27_000)
        refund, refused = self.refund(paid, staff)
        self.assertIsNone(refused)
        assert refund
        self.assertEqual((self.state(paid), self.open(profile)), ("refunding", set()))
        self.assertEqual(self.refund(paid, staff), (None, "ALREADY_SETTLED"))
        # Another amount is another payment.
        self.out(refund, 26_000)
        self.assertEqual(self.state(paid), "refunding")
        self.out(refund, 27_000)
        self.assertEqual(self.state(paid), "refunded")
        self.out(refund, 27_000)
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.refunds WHERE state='done'"), 1)
        row = self.api.execute("SELECT tuvi.cancel_refund(%s)", (refund,)).fetchone()
        self.assertEqual(row, ("ALREADY_SETTLED",))

    def test_a_canceled_refund_puts_everything_back(self) -> None:
        staff, owner = self.person(), self.person()
        profile = self.profile(owner)
        paid, *_ = self.pay(self.code(self.whole(owner, profile)), amount=27_000)
        for _ in range(2):
            refund, _ = self.refund(paid, staff)
            self.assertIsNone(self.one("SELECT tuvi.cancel_refund(%s)", refund))
            self.assertEqual((self.state(paid), self.open(profile)), ("paid", set(BOUGHT)))
        refund, _ = self.refund(paid, staff)
        self.order(owner, "tron_la_so", profile, ["menh"], total_xu=9)
        self.pay(
            self.code(self.one("SELECT id FROM tuvi.orders WHERE state='waiting'")), amount=9_000
        )
        self.assertEqual(self.one("SELECT tuvi.cancel_refund(%s)", refund), "ALREADY_OPEN")

    def test_xu_of_a_transfer_is_taken_back_first(self) -> None:
        staff, owner = self.person(), self.person()
        profile = self.profile(owner)
        top, *_ = self.pay(
            self.code(self.order(owner, "nap_vua", tops_up=105, total_xu=100)), amount=100_000
        )
        self.assertEqual(self.balance(owner), 105)
        self.order(owner, "mot_phan", profile, ["menh"], total_xu=15, pay="xu")
        self.assertEqual(self.refund(top, staff), (None, "XU_SPENT"))
        self.assertIsNone(
            self.give_back(self.grant(self.one("SELECT order_id FROM tuvi.grants"), "menh"), owner)
        )
        refund, refused = self.refund(top, staff)
        self.assertIsNone(refused)
        self.assertEqual(self.balance(owner), 0)
        self.assertIsNone(self.one("SELECT tuvi.cancel_refund(%s)", refund))
        self.assertEqual(self.balance(owner), 105)

    def test_what_came_back_as_xu_is_not_paid_out_again(self) -> None:
        staff, owner = self.person(), self.person()
        order = self.whole(owner, self.profile(owner))
        paid, *_ = self.pay(self.code(order), amount=27_000)
        self.assertIsNone(self.give_back(self.grant(order, "menh"), owner))
        refund, _ = self.refund(paid, staff)
        self.assertEqual(self.one("SELECT amount FROM tuvi.refunds WHERE id=%s", refund), 18_000)
        self.assertEqual(self.balance(owner), 9)
        whole = self.whole(owner, self.profile(owner))
        paid, *_ = self.pay(self.code(whole), amount=27_000)
        for section in BOUGHT:
            self.assertIsNone(self.give_back(self.grant(whole, section), owner))
        self.assertEqual(self.refund(paid, staff), (None, "NOTHING_LEFT"))

    def settle(self, transfer: UUID, code: str | None) -> Any:
        row = self.api.execute("SELECT tuvi.settle_transfer(%s,%s)", (transfer, code)).fetchone()
        assert row is not None
        return row[0]

    def test_staff_find_the_order_of_a_transfer(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        code = self.code(self.whole(owner, profile))
        lost, *_ = self.pay(amount=27_000)
        self.assertEqual(self.settle(uuid4(), code), "NOT_FOUND")
        self.assertEqual(self.settle(lost, "TVA22222222"), "CODE_UNKNOWN")
        self.assertIsNone(self.settle(lost, None))
        self.assertEqual(self.settle(lost, None), "ALREADY_SETTLED")
        self.assertIsNone(self.settle(lost, code))
        self.assertEqual(self.settle(lost, code), "ALREADY_SETTLED")
        self.assertEqual(self.open(profile), set(BOUGHT))

    def test_money_of_nobody_can_go_back_too(self) -> None:
        staff = self.person()
        lost, *_ = self.pay(amount=50_000)
        refund, _ = self.refund(lost, staff)
        assert refund
        out, state, _ = self.pay(amount=50_000, way="out")
        self.assertEqual(state, "out")
        # Whoever sent it forgot the code.
        code = self.one("SELECT code FROM tuvi.refunds WHERE id=%s", refund)
        self.assertIsNone(self.settle(out, code))
        self.assertEqual((self.state(lost), self.state(out)), ("refunded", "refunded"))
        self.assertEqual(self.settle(out, code), "ALREADY_SETTLED")
        self.assertEqual(self.settle(out, None), "ALREADY_SETTLED")

    def test_the_list_knows_the_code_of_a_refund_the_message_left_out(self) -> None:
        lost, *_ = self.pay(amount=50_000)
        refund, _ = self.refund(lost, self.person())
        code = self.one("SELECT code FROM tuvi.refunds WHERE id=%s", refund)
        told: dict[str, Any] = {"amount": 50_000, "way": "out", "reference": "FT-OUT"}
        out, state, _ = self.pay(webhook=900, **told)
        self.assertEqual(state, "out")
        self.assertEqual(self.pay(code, api=uuid4(), **told), (out, "refunded", False))
        self.assertEqual(self.state(lost), "refunded")

    def test_money_that_left_for_no_refund_stays_in_sight(self) -> None:
        """Sent and then taken back, or sent twice: the customer has the money and somebody must see it."""
        staff, owner = self.person(), self.person()
        paid, *_ = self.pay(self.code(self.whole(owner, self.profile(owner))), amount=27_000)
        refund, _ = self.refund(paid, staff)
        code = self.one("SELECT code FROM tuvi.refunds WHERE id=%s", refund)
        self.assertIsNone(self.one("SELECT tuvi.cancel_refund(%s)", refund))
        gone, state, _ = self.pay(code, amount=27_000, way="out")
        self.assertEqual((state, self.settle(gone, code)), ("out", "CODE_UNKNOWN"))
        # Asked for again, it closes the new one.
        again, _ = self.refund(paid, staff)
        code = self.one("SELECT code FROM tuvi.refunds WHERE id=%s", again)
        self.assertIsNone(self.settle(gone, code))
        self.assertEqual((self.state(paid), self.state(gone)), ("refunded", "refunded"))
        twice, state, _ = self.pay(code, amount=27_000, way="out")
        self.assertEqual(state, "out")
        # Or it was a fee of the bank, and nobody has to look at it again.
        self.assertIsNone(self.settle(twice, None))
        self.assertEqual(self.state(twice), "ignored")
        self.assertEqual(self.settle(twice, None), "ALREADY_SETTLED")


class RightsTest(ShopCase):
    def test_nobody_writes_to_the_ledger(self) -> None:
        owner = self.person(xu=10)
        for role, sql in (
            (
                "tuvi_api",
                "INSERT INTO tuvi.xu_entries(owner_id,kind,ref,amount)"
                " SELECT owner_id,'returned',gen_random_uuid(),5 FROM tuvi.xu_entries",
            ),
            ("tuvi_api", "UPDATE tuvi.xu_entries SET amount=99"),
            ("tuvi_api", "DELETE FROM tuvi.xu_entries"),
            ("tuvi_api", "UPDATE tuvi.orders SET state='paid'"),
            ("tuvi_api", "DELETE FROM tuvi.orders"),
            ("tuvi_api", "INSERT INTO tuvi.orders(code) VALUES ('TVA22222222')"),
            ("tuvi_api", "INSERT INTO tuvi.orders(state) VALUES ('paid')"),
            ("tuvi_api", "INSERT INTO tuvi.grants(xu) VALUES (1)"),
            ("tuvi_api", "UPDATE tuvi.grants SET returned_at=NULL"),
            ("tuvi_api", "INSERT INTO tuvi.transfers(state) VALUES ('paid')"),
            ("tuvi_api", "UPDATE tuvi.transfers SET state='paid'"),
            ("tuvi_api", "UPDATE tuvi.refunds SET state='done'"),
            ("tuvi_api", "UPDATE tuvi.prices SET xu=1"),
            ("tuvi_api", "SELECT tuvi.deliver_order(gen_random_uuid())"),
            ("tuvi_api", "SELECT tuvi.settle_in(gen_random_uuid(),'x')"),
            ("tuvi_api", "SELECT tuvi.pay_code('TVA')"),
            ("tuvi_worker", "SELECT * FROM tuvi.orders"),
            ("tuvi_worker", "SELECT * FROM tuvi.transfers"),
            ("tuvi_worker", "SELECT * FROM tuvi.xu_entries"),
            ("tuvi_worker", "SELECT tuvi.return_grant(gen_random_uuid(),gen_random_uuid())"),
            ("tuvi_worker", "SELECT tuvi.open_refund(gen_random_uuid(),gen_random_uuid())"),
            ("tuvi_backup", "UPDATE tuvi.orders SET state='paid'"),
        ):
            with (
                self.subTest(role=role, sql=sql),
                self.connect(role) as db,
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
            ):
                db.execute(sql)
        self.assertEqual(self.balance(owner), 10)
        with self.connect("tuvi_backup") as db:
            for table in (
                "shop_settings",
                "prices",
                "orders",
                "grants",
                "transfers",
                "refunds",
                "xu_entries",
            ):
                db.execute(f"SELECT * FROM tuvi.{table}")

    def test_a_worker_without_the_key_of_the_shop_books_nothing(self) -> None:
        """The one that talks to the AI has the same role in the database."""
        code = self.code(self.order(self.person(), "nap_nho", tops_up=50, total_xu=50))
        self.db.execute("UPDATE tuvi.shop_settings SET key_mark=sha256(%s)", (KEY.encode(),))
        self.addCleanup(self.db.execute, "UPDATE tuvi.shop_settings SET key_mark=NULL")
        with self.connect("tuvi_worker") as db:
            for sql in (
                "SELECT tuvi.book_transfer(1,NULL,'in',50000,'',now(),ARRAY[%(code)s],'x',%(key)s)",
                "SELECT tuvi.bank_listed(%(key)s)",
            ):
                for wrong in ("l" * 64, "", None):
                    with (
                        self.subTest(sql=sql, wrong=wrong),
                        self.assertRaises(psycopg.errors.RaiseException),
                        db.transaction(),
                    ):
                        db.execute(sql, {"code": code, "key": wrong})
            self.assertEqual(self.one("SELECT count(*) FROM tuvi.transfers"), 0)
            self.assertEqual(self.pay(code, amount=50_000, db=db)[1], "paid")
            db.execute("SELECT tuvi.bank_listed(%s)", (KEY,))

    def test_even_the_owner_of_the_tables_only_adds(self) -> None:
        owner = self.person(xu=10)
        for sql in (
            "UPDATE tuvi.xu_entries SET amount=99",
            "DELETE FROM tuvi.xu_entries",
            "UPDATE tuvi.prices SET xu=1",
            "DELETE FROM tuvi.prices",
        ):
            with self.subTest(sql), self.assertRaises(psycopg.errors.RaiseException):
                self.db.execute(sql)
        with self.assertRaises(psycopg.errors.RaiseException):
            self.db.execute(
                "INSERT INTO tuvi.xu_entries(owner_id,kind,ref,amount)"
                " VALUES (%s,'spent',gen_random_uuid(),-11)",
                (owner,),
            )

    def test_a_worker_books_what_the_message_lost(self) -> None:
        owner = self.person()
        profile = self.profile(owner)
        code = self.code(self.whole(owner, profile))
        with self.connect("tuvi_worker") as db:
            self.assertEqual(self.pay(code, amount=27_000, api=uuid4(), db=db)[1], "paid")
            db.execute("SELECT tuvi.bank_listed(%s)", (KEY,))
        self.assertIsNotNone(self.one("SELECT listed_at FROM tuvi.shop_settings"))
        self.assertEqual(self.open(profile), set(BOUGHT))

    def test_codes_are_of_letters_people_do_not_mix_up(self) -> None:
        codes = {self.one("SELECT tuvi.pay_code('TVA')") for _ in range(200)}
        self.assertEqual(len(codes), 200)
        for code in codes:
            self.assertRegex(code, "^TVA[2-9A-HJ-NP-Z]{8}$")
        self.assertEqual(len({letter for code in codes for letter in code[3:]}), 32)


class RestoreTest(ShopCase):
    def test_a_restored_copy_sells_nothing(self) -> None:
        for before, after in (("open", "paused"), ("paused", "paused"), ("off", "off")):
            with self.subTest(before), self.db.transaction(force_rollback=True):
                self.db.execute("UPDATE tuvi.shop_settings SET mode=%s", (before,))
                self.db.execute(
                    "CREATE TEMP TABLE deletion_journal"
                    "(id uuid, owner_id uuid, requested_at timestamptz)"
                )
                self.db.execute("SELECT * FROM tuvi.close_restore()")
                self.assertEqual(self.one("SELECT mode FROM tuvi.shop_settings"), after)


class RollbackTest(ShopCase):
    def test_a_downgrade_does_not_drop_what_people_paid(self) -> None:
        owner = self.person(xu=10)
        with self.assertRaises(subprocess.CalledProcessError):
            self.migrate("downgrade", "0013_threads")
        self.assertEqual(self.balance(owner), 10)
        self.db.execute("TRUNCATE tuvi.accounts CASCADE")
        self.migrate("downgrade", "0013_threads")
        self.migrate("upgrade", "head")
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.prices"), 7)
