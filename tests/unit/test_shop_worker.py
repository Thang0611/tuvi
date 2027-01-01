"""FR-64. The worker that reads the gateway's list, against real PostgreSQL and a gateway on this
machine that says what it is told to. Then what stands around it: edge, Compose and secrets."""

import hmac
import json
import os
import re
import signal
import subprocess
import sys
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event
from typing import Any
from unittest.mock import patch
from uuid import UUID

import psycopg
import yaml

from apps.worker import shop as worker
from src.adapters.sepay import Down, Gateway, Incoming
from tests.unit.test_sepay import ACCOUNT, TOKEN, Stub, hear, item, listing, served, told
from tests.unit.test_shop_db import ShopCase

ROOT = Path(__file__).resolve().parents[2]
KEY = "ab" * 32


class ListCase(ShopCase):
    def setUp(self) -> None:
        super().setUp()
        self.db.execute("UPDATE tuvi.shop_settings SET listed_at=NULL")
        self.stub: Stub = self.enterContext(served())
        self.enterContext(patch("src.adapters.sepay._GAP", 0))
        self.alive = Path(self.socket) / "alive"
        self.alive.unlink(missing_ok=True)
        self.events: list[str] = []
        self.enterContext(
            patch.object(worker, "event", lambda service, name: self.events.append(name))
        )

    def desk(self, **other: Any) -> worker.Desk:
        password = (Path(self.socket) / "worker").read_text().strip()
        line = Gateway(self.stub.url, ACCOUNT, TOKEN)
        return replace(worker.Desk(self.socket, password, KEY, line, 600, self.alive), **other)

    def look(self, **other: Any) -> bool:
        return worker.look(self.desk(**other), datetime.now(UTC) - timedelta(days=3))

    def tell(self, given: Incoming) -> tuple[UUID, str, bool]:
        """What the API does with a message."""
        row = self.api.execute(
            "SELECT * FROM tuvi.book_transfer(%s,%s,%s,%s,%s,%s,%s,%s,%s)", (*given, KEY)
        ).fetchone()
        assert row is not None
        return row[0], row[1], row[2]

    def waiting(self) -> tuple[UUID, UUID, str]:
        """Somebody who ordered for 27 xu, with the chart and the code."""
        owner = self.person()
        profile = self.profile(owner)
        return owner, profile, self.code(self.whole(owner, profile))

    def booked(self) -> int:
        return int(self.one("SELECT count(*) FROM tuvi.transfers"))

    def listed_at(self) -> datetime | None:
        at: datetime | None = self.one("SELECT listed_at FROM tuvi.shop_settings")
        return at


class PassTest(ListCase):
    def test_money_no_message_told_of_is_found_and_booked_once(self) -> None:
        owner, profile, code = self.waiting()
        self.stub.says([item(1, transaction_content=f"{code} chuyen tien")])
        self.assertTrue(self.look())
        self.assertEqual(self.open(profile), {"menh", "quan_loc", "phuc_duc"})
        self.assertEqual(self.events, ["listed_1_new_1_bad_0"])
        for _ in range(10):
            self.assertTrue(self.look())
        self.assertEqual(self.events[1:], ["listed_1_new_0_bad_0"] * 10)
        self.assertEqual((self.booked(), self.balance(owner)), (1, 0))
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.grants"), 4)
        self.assertTrue(self.alive.is_file())
        # What the bank wrote opens with the key of the shop and is nowhere in clear.
        words = self.one("SELECT encrypted_content FROM tuvi.transfers")
        self.assertNotIn(code.encode(), bytes(words))
        self.assertEqual(
            self.one("SELECT tuvi.profile_decrypt(%s,%s)", words, KEY), f"{code} chuyen tien"
        )

    def test_the_message_and_the_list_in_either_order_are_one_transfer(self) -> None:
        for number, first in enumerate(("message", "list"), 1):
            with self.subTest(first):
                owner, profile, code = self.waiting()
                reference = f"FT-{number}"
                message = hear(told(id=number, content=code, referenceCode=reference))
                self.stub.says([item(number, transaction_content=code, reference_number=reference)])
                if first == "message":
                    self.assertTrue(self.tell(message)[2])
                    self.look()
                else:
                    self.look()
                    self.assertFalse(self.tell(message)[2])
                self.look()
                self.assertFalse(self.tell(message)[2])
                self.assertEqual(self.booked(), number)
                self.assertEqual(len(self.open(profile)), 3)
                self.assertEqual(self.balance(owner), 0)
        both = "SELECT count(*) FROM tuvi.transfers WHERE webhook_id IS NULL OR api_id IS NULL"
        self.assertEqual(self.one(both), 0)

    def test_every_page_is_read_before_the_pass_counts(self) -> None:
        codes = [self.waiting()[2] for _ in range(5)]
        items = [
            item(number, transaction_content=code, reference_number=f"FT-{number}")
            for number, code in enumerate(codes, 1)
        ]
        self.stub.says(items[:2], items[2:4], items[4:])
        whole, self.stub.pages[1] = self.stub.pages[1], b"{"
        with self.assertRaises(Down):
            self.look()
        self.assertEqual((self.booked(), self.listed_at()), (2, None))
        self.assertEqual(self.events, ["broken_off_2_new_2_bad_0"])
        self.stub.pages[1] = whole
        began = datetime.now(UTC)
        self.assertTrue(self.look())
        self.assertEqual(self.events[1:], ["listed_5_new_3_bad_0"])
        self.assertEqual(self.one("SELECT count(*) FROM tuvi.orders WHERE state='paid'"), 5)
        listed = self.listed_at()
        assert listed
        self.assertGreater(listed, began)

    def test_the_last_three_days_are_asked_for_and_whatever_comes_meanwhile(self) -> None:
        self.stub.says([])
        self.assertTrue(self.look())
        ((_, query, _, _),) = self.stub.asked
        since, until = (
            datetime.fromisoformat(query[f"transaction_date_{name}"][0] + "+07:00")
            for name in ("from", "to")
        )
        now = datetime.now(UTC)
        self.assertLess(abs(now - timedelta(days=3) - since), timedelta(seconds=30))
        self.assertGreater(until, now + timedelta(hours=1))
        self.assertIsNotNone(self.listed_at())

    def asked_from(self) -> datetime:
        _, query, _, _ = self.stub.asked[-1]
        return datetime.fromisoformat(query["transaction_date_from"][0] + "+07:00")

    def test_a_long_time_without_this_worker_leaves_no_gap(self) -> None:
        """Nobody has to remember how long it was away, or that a transfer could not be booked."""
        now, days = datetime.now(UTC), timedelta(days=1)
        *_, code = self.waiting()
        for at, listed, ordered in (
            (now - 9 * days, now - 9 * days, now - 30 * days),
            # Never read to its end: from the first order on.
            (now - 30 * days, None, now - 30 * days),
            # The clock of the database was ahead for a while.
            (now, now + 9 * days, now),
        ):
            with self.subTest(listed=listed):
                self.db.execute("UPDATE tuvi.shop_settings SET listed_at=%s", (listed,))
                self.db.execute("UPDATE tuvi.orders SET created_at=%s", (ordered,))
                self.stub.says([item(1, amount_in="27.000"), item(2, transaction_content=code)])
                self.assertFalse(worker.look(self.desk()))
                self.assertLess(abs(at - 3 * days - self.asked_from()), timedelta(seconds=30))
                # What could not be booked is asked for again, however long that takes.
                self.assertEqual(self.listed_at(), listed)
        self.db.execute("TRUNCATE tuvi.orders CASCADE")
        self.db.execute("UPDATE tuvi.shop_settings SET listed_at=NULL")
        self.stub.says([])
        self.assertTrue(worker.look(self.desk()))
        self.assertLess(abs(now - 3 * days - self.asked_from()), timedelta(seconds=30))

    def test_a_list_without_an_end_is_given_up(self) -> None:
        self.stub.says([item(1)], more=True)
        with patch.object(worker, "_PAGES", 3), self.assertRaises(Down) as down:
            self.look()
        self.assertEqual((down.exception.why, len(self.stub.asked)), ("endless", 3))
        self.assertIsNone(self.listed_at())

    def test_the_money_of_another_account_is_left_out(self) -> None:
        *_, code = self.waiting()
        self.stub.says([item(1, account_number="0000000002", transaction_content=code)])
        self.assertTrue(self.look())
        self.assertEqual((self.booked(), self.events), (0, ["listed_0_new_0_bad_0"]))

    def test_money_seen_leaving_closes_a_refund(self) -> None:
        owner, profile, code = self.waiting()
        paid, *_ = self.tell(hear(told(content=code)))
        self.api.execute("SELECT * FROM tuvi.open_refund(%s,%s)", (paid, self.person()))
        back = self.one("SELECT code FROM tuvi.refunds")
        self.stub.says([
            item(1, transaction_content=code),
            item(2, transfer_type="out", amount_in=0, amount_out=27000,
                transaction_content=f"{back} hoan tien", reference_number="FT-2"),
        ])  # fmt: skip
        for _ in range(2):
            self.assertTrue(self.look())
        self.assertEqual(self.one("SELECT state FROM tuvi.refunds"), "done")
        self.assertEqual(self.one("SELECT state FROM tuvi.transfers WHERE id=%s", paid), "refunded")
        self.assertEqual((self.open(profile), self.balance(owner)), (set(), 0))

    def test_one_bad_item_does_not_stop_the_others_but_shows(self) -> None:
        """Whether nobody can read it or the database will not have it."""
        self.db.execute("""
            CREATE FUNCTION tuvi.qa_refuse() RETURNS trigger LANGUAGE plpgsql AS
                $$ BEGIN RAISE EXCEPTION 'no'; END $$;
            CREATE TRIGGER qa_refuse BEFORE INSERT ON tuvi.transfers FOR EACH ROW
                WHEN (NEW.amount = 13000) EXECUTE FUNCTION tuvi.qa_refuse()
        """)
        self.addCleanup(self.db.execute, "DROP FUNCTION tuvi.qa_refuse() CASCADE")
        *_, code = self.waiting()
        good = item(3, transaction_content=code)
        for bad in (item(1, amount_in="27.000"), item(2, amount_in=13000, reference_number="x")):
            with self.subTest(bad["amount_in"]):
                self.events.clear()
                self.stub.says([bad, good])
                self.assertFalse(self.look())
                self.assertEqual(self.events[0][-6:], "_bad_1")
                # Nobody is told that all is well.
                self.assertIsNone(self.listed_at())
        self.assertEqual((self.booked(), self.one("SELECT state FROM tuvi.transfers")), (1, "paid"))

    def test_a_worker_told_to_stop_takes_no_further_item(self) -> None:
        self.stub.says([item(number, reference_number=f"FT-{number}") for number in range(1, 4)])
        asked = iter((False, True))
        since = datetime.now(UTC) - timedelta(days=3)
        self.assertFalse(worker.look(self.desk(), since, lambda: next(asked)))
        self.assertEqual((self.booked(), self.listed_at()), (1, None))

    def test_a_lost_database_ends_the_pass(self) -> None:
        self.stub.says([item(number, reference_number=f"FT-{number}") for number in range(1, 4)])
        end = "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename='tuvi_worker'"
        calls: list[bool] = []

        def cut() -> bool:
            calls.append(True)
            if len(calls) == 2:
                self.db.execute(end)
            return False

        since = datetime.now(UTC) - timedelta(days=3)
        with self.assertRaises(psycopg.OperationalError):
            worker.look(self.desk(), since, cut)
        self.assertEqual((self.booked(), len(calls)), (1, 2))


class RunTest(ListCase):
    def rounds(self, desk: worker.Desk, *answers: tuple[int, bytes]) -> list[float]:
        """Runs once for each answer, and gives the rests in between."""
        rests: list[float] = []
        stop, left = Event(), iter(answers)

        def following() -> None:
            try:
                self.stub.status, body = next(left)
                self.stub.pages = [body]
            except StopIteration:
                stop.set()

        def rest(desk: worker.Desk, stop: Event, seconds: float) -> None:
            rests.append(seconds)
            following()

        following()
        with patch.object(worker, "_rest", rest):
            worker.run(desk, stop)
        return rests

    def test_a_gateway_in_trouble_is_asked_again_less_and_less_often(self) -> None:
        *_, code = self.waiting()
        good = 200, listing([item(1, transaction_content=code)])
        secret = f"{TOKEN} {ACCOUNT} {code}".encode()
        troubles = [(429, secret), (500, secret), (200, secret), (200, b" " * 2_000_001)]
        rests = self.rounds(self.desk(every=30), *troubles, good, (503, b""), good)
        # Then as usual, and from the start with the next trouble.
        self.assertEqual(rests, [5, 10, 20, 30, 30, 5, 30])
        self.assertEqual(
            [name for name in self.events if not name.startswith("broken_off_0_new_0")],
            ["gateway_http_429", "gateway_http_500", "gateway_unreadable", "gateway_broken_off",
             "listed_1_new_1_bad_0", "gateway_http_503", "listed_1_new_0_bad_0"],
        )  # fmt: skip
        self.assertEqual(self.booked(), 1)

    def test_a_gateway_that_hangs_is_given_up(self) -> None:
        self.stub.wait = 1.5
        with patch("src.adapters.sepay._PATIENCE", 0.3):
            rests = self.rounds(self.desk(), (200, listing([])))
        self.assertEqual((rests, self.events[-1]), ([5], "gateway_broken_off"))

    def test_a_week_of_trouble_does_not_end_the_worker(self) -> None:
        with patch.object(worker, "look", side_effect=Down("http_500")):
            rests = self.rounds(self.desk(), *[(500, b"")] * 1100)
        self.assertEqual({*rests[7:]}, {600})

    def test_without_a_database_the_gateway_is_left_alone(self) -> None:
        rests = self.rounds(self.desk(host="/tmp/nowhere"), (200, b""), (200, b""))
        self.assertEqual((rests, self.stub.asked), ([5, 10], []))
        self.assertEqual(self.events[-1], "database_unavailable")

    def test_a_resting_worker_shows_that_it_is_alive_and_hears_the_end(self) -> None:
        stop, touched = Event(), 0

        def wait(seconds: float) -> None:
            nonlocal touched
            self.assertLessEqual(seconds, 10)
            touched += self.alive.exists()
            self.alive.unlink()
            if touched == 3:
                stop.set()

        began = time.monotonic()
        with patch.object(stop, "wait", wait):
            worker._rest(self.desk(), stop, 600)
        self.assertEqual(touched, 3)
        self.assertLess(time.monotonic() - began, 5)


class ProcessTest(ListCase):
    def environment(self) -> dict[str, str]:
        for name, value in (("shop_key", KEY), ("sepay_token", TOKEN)):
            (Path(self.socket) / name).write_text(value + "\n")
        return {
            "PATH": os.environ["PATH"],
            "APP_ENV": "test",
            "BUILD_SHA": "a" * 40,
            "DB_HOST": self.socket,
            "SECRETS_DIR": self.socket,
            "SHOP_ACCOUNT_NUMBER": ACCOUNT,
            "SHOP_ALIVE": str(self.alive),
            "SEPAY_API": self.stub.url,
        }

    def said(self, out: str) -> list[str]:
        """The events, once nothing private is in what the process printed."""
        for private in (TOKEN, KEY, ACCOUNT, "NGUYEN", "TVA", "127.0.0.1"):
            self.assertNotIn(private, out)
        rows = [json.loads(line) for line in out.splitlines()]
        self.assertEqual({row["service"] for row in rows}, {"shop"})
        return [row["event"] for row in rows]

    def once(self, *args: str, **changes: str) -> tuple[int, str]:
        done = subprocess.run(
            [sys.executable, "-m", "apps.worker.shop", *args],
            cwd=ROOT,
            env=self.environment() | changes,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=30,
        )
        return done.returncode, done.stdout

    def test_one_long_pass_after_a_restore(self) -> None:
        *_, code = self.waiting()
        self.stub.says([item(1, transaction_content=f"{code} NGUYEN VAN THU")])
        code_, out = self.once("--since", "2026-12-01")
        self.assertEqual(
            (code_, self.said(out)), (0, ["started", "listed_1_new_1_bad_0", "stopped"])
        )
        self.assertEqual(self.stub.asked[0][1]["transaction_date_from"], ["2026-12-01 00:00:00"])
        self.assertEqual(self.booked(), 1)
        # Somebody is waiting for the answer, so it does not try for hours.
        self.stub.status, self.stub.pages = 401, [f"{TOKEN} {code}".encode()]
        code_, out = self.once("--since", "2026-12-01")
        self.assertEqual(code_, 1)
        self.assertEqual(
            self.said(out), ["started", "broken_off_0_new_0_bad_0", "gateway_http_401", "failed"]
        )
        self.stub.status = 200
        self.stub.says([item(1, amount_in="NGUYEN")])
        code_, out = self.once("--since", "2026-12-01")
        self.assertEqual((code_, self.said(out)[1]), (1, "listed_1_new_0_bad_1"))

    def test_a_day_that_is_none_is_refused_before_anything(self) -> None:
        for day in ("yesterday", "2026-13-01", "2999-01-01"):
            code, out = self.once("--since", day)
            self.assertEqual(code, 2, out)
            self.assertIn("--since", out)
        self.assertEqual(self.stub.asked, [])

    def test_the_process_looks_again_and_again_until_it_is_told_to_stop(self) -> None:
        *_, code = self.waiting()
        self.stub.says([item(1, transaction_content=code)])
        process = subprocess.Popen(
            [sys.executable, "-m", "apps.worker.shop"],
            cwd=ROOT,
            env=self.environment() | {"SHOP_EVERY_SECONDS": "1"},
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        self.addCleanup(process.kill)
        end = time.monotonic() + 20
        while len(self.stub.asked) < 3 and time.monotonic() < end:
            time.sleep(0.05)
        process.send_signal(signal.SIGTERM)
        out, _ = process.communicate(timeout=20)
        names = self.said(out)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(names[:3], ["started", "listed_1_new_1_bad_0", "listed_1_new_0_bad_0"])
        self.assertEqual((names[-1], self.booked()), ("stopped", 1))
        self.assertLess(time.time() - self.alive.stat().st_mtime, 30)

    def test_it_starts_with_its_own_secrets_and_never_for_real_money(self) -> None:
        good = self.environment()
        with patch.dict(os.environ, good, clear=True):
            desk = worker.Desk.load()
            self.assertEqual((desk.key, desk.every, desk.alive), (KEY, 600, self.alive))
            self.assertEqual(desk.gateway, Gateway(self.stub.url, ACCOUNT, TOKEN))
            for private in (desk.password, KEY, TOKEN):
                self.assertNotIn(private, repr(desk))
            for name, wrong in (
                ("APP_ENV", "production"),
                ("BUILD_SHA", "abc"),
                ("DB_HOST", "a b"),
                ("SHOP_EVERY_SECONDS", "0"),
                ("SHOP_EVERY_SECONDS", "3601"),
                ("SHOP_EVERY_SECONDS", "ten"),
                ("SHOP_ACCOUNT_NUMBER", ""),
                ("SEPAY_API", "https://userapi.sepay.vn/v2"),
            ):
                with (
                    self.subTest(name=name, wrong=wrong),
                    patch.dict(os.environ, {name: wrong}),
                    self.assertRaises(ValueError),
                ):
                    worker.Desk.load()
            for name in ("worker", "shop_key", "sepay_token"):
                path = Path(self.socket) / name
                kept = path.read_text()
                path.write_text("short")
                with self.subTest(name), self.assertRaisesRegex(ValueError, name):
                    worker.Desk.load()
                path.write_text(kept)
        # Nothing but its name is said about a start that failed.
        code, out = self.once(SEPAY_API="https://userapi.sepay.vn/v2")
        self.assertEqual((code, self.said(out)), (1, ["failed"]))


# --- What stands around it: the edge, the layer of Compose and the secrets

IDENT = "65318b4c-9354-43ab-9b32-93c196c39a25"


def edge(name: str) -> str:
    return (ROOT / "ops" / name).read_text(encoding="utf-8")


def rules(variable: str) -> list[tuple[str, str]]:
    """The lines of a map in the edge, as a pattern and what it gives."""
    block = edge("nginx-http.conf").split(f"${variable} {{")[1].split("\n}")[0]
    return re.findall(r'^ +"?(~?[^"\s]+)"? "?([^";]+)"?;', block, re.M)


def test_the_message_of_the_gateway_passes_as_it_was_signed() -> None:
    (body,) = re.findall(
        r"location = /v1/payments/webhook \{\n(.*?)\n    \}", edge("nginx-routes.conf"), re.DOTALL
    )
    lines = [line.strip() for line in body.splitlines()]
    # Nothing a browser would say about itself: no cookie, no account, no password.
    assert sorted(line for line in lines if line.startswith("proxy_")) == [
        "proxy_pass http://$api/v1/payments/webhook;",
        "proxy_pass_request_body on;",
        "proxy_set_header Content-Type $http_content_type;",
        "proxy_set_header Host $http_host;",
        "proxy_set_header X-Forwarded-Proto $scheme;",
        "proxy_set_header X-Request-ID $rid;",
        "proxy_set_header X-SePay-Signature $http_x_sepay_signature;",
        "proxy_set_header X-SePay-Timestamp $http_x_sepay_timestamp;",
    ]
    assert "client_max_body_size 8k;" in lines
    # Its own limit takes the place of that of the whole site, and ten repeats at once fit in.
    (burst,) = re.findall(r"limit_req zone=gateway burst=(\d+) nodelay;", body)
    assert int(burst) >= 10
    zone = "\nlimit_req_zone $http_cf_connecting_ip zone=gateway:1m rate=5r/s;"
    assert zone in edge("nginx-http.conf")


def test_a_shopper_reaches_the_pages_and_nothing_near_them() -> None:
    def page(uri: str) -> str:
        for pattern, target in rules("web_path"):
            if re.search(pattern[1:], uri) if pattern[0] == "~" else pattern == uri:
                return target
        return "/missing"

    for uri in ("/bang-gia", "/mua", "/gio", "/don-hang", "/vi-xu"):
        assert page(uri) == uri
        assert page(uri + "/x") == page(uri + "/") == "/missing"
    assert page(f"/don-hang/{IDENT}") == "$uri"
    for uri in ("1", IDENT + "/x", IDENT[:-1], IDENT.replace("-", ""), "..", IDENT + "%20"):
        assert page(f"/don-hang/{uri}") == "/missing", uri


def test_staff_look_for_one_order_or_one_kind_of_transfer() -> None:
    def passes(line: str) -> bool:
        return any(re.search(pattern[1:], line) for pattern, _ in rules("admin_query"))

    for line in ("orders?code=TVA2345ABCD", "orders?code=TVR99999999", "transfers?state=unknown"):
        assert passes("/v1/admin/" + line), line
    for line in (
        "orders?code=TVB2345ABCD",
        "orders?code=TVA2345ABC",
        "orders?code=TVA2345ABCD&x=1",
        "orders?email=x",
        "orders?state=unknown",
        "transfers?code=TVA2345ABCD",
        "transfers?state=",
        "sales?code=TVA2345ABCD",
    ):
        assert not passes("/v1/admin/" + line), line


def test_the_shop_worker_holds_nothing_it_does_not_need() -> None:
    layer = yaml.safe_load((ROOT / "compose.shop.yaml").read_text(encoding="utf-8"))
    assert set(layer["services"]) == {"api", "shop-worker"}
    api, service = layer["services"]["api"], layer["services"]["shop-worker"]
    # The API hears the gateway and asks it nothing, so it has neither the token nor a way out.
    assert api["secrets"] == ["sepay_webhook", "shop_key"] and "networks" not in api
    assert api["environment"] == {
        "SHOP_ENABLED": "1",
        "SHOP_BANK_BIN": "${SHOP_BANK_BIN:-970400}",
        "SHOP_BANK_NAME": "${SHOP_BANK_NAME:-Ngân hàng thử}",
        "SHOP_ACCOUNT_NUMBER": "${SHOP_ACCOUNT_NUMBER:-0000000001}",
        "SHOP_ACCOUNT_HOLDER": "${SHOP_ACCOUNT_HOLDER:-TUVI THU NGHIEM}",
    }
    # It reaches the Internet, so no key that opens a profile.
    assert service["secrets"] == ["worker", "shop_key", "sepay_token"]
    assert (
        service["environment"]["SHOP_ACCOUNT_NUMBER"] == (api["environment"]["SHOP_ACCOUNT_NUMBER"])
    )
    assert service["command"] == ["python", "-m", "apps.worker.shop"]
    assert service["networks"] == ["backend", "gateway"] and layer["networks"] == {"gateway": None}
    readings = yaml.safe_load((ROOT / "compose.readings.yaml").read_text(encoding="utf-8"))
    like = readings["services"]["worker-readings"]
    for name in ("profiles", "image", "pull_policy", "restart", "user", "depends_on", "cap_drop",
                 "security_opt", "read_only", "tmpfs"):  # fmt: skip
        assert service[name] == like[name], name
    assert "ports" not in service and "volumes" not in service
    assert "compose.shop.yaml" not in (ROOT / "compose.production.yaml").read_text("utf-8")


def provision(folder: Path, *args: str, given: str = "", code: int = 0) -> str:
    done = subprocess.run(
        [sys.executable, str(ROOT / "ops/scripts/init-secrets.py"), *args],
        env=os.environ | {"TUVI_SECRETS_DIR": str(folder)},
        input=given,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert done.returncode == code, done.stderr
    return done.stdout + done.stderr


def test_add_s09_derives_one_key_and_draws_the_other(tmp_path: Path) -> None:
    folder = tmp_path / "secrets"
    provision(folder)
    provision(folder, "--add-s09", code=2)
    assert not {"shop_key", "sepay_webhook"} & {path.name for path in folder.iterdir()}
    provision(folder, "--add-s05")
    profile_key = bytes.fromhex((folder / "profile_key").read_text())
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    said = provision(folder, "--add-s09")
    key, drawn = ((folder / name).read_text() for name in ("shop_key", "sepay_webhook"))
    assert key == hmac.new(profile_key, b"tuvi shop v1", "sha256").hexdigest() + "\n"
    assert re.fullmatch("[a-f0-9]{64}\n", drawn) and drawn not in (key, profile_key.hex() + "\n")
    assert key.strip() not in said and drawn.strip() not in said
    for name in ("shop_key", "sepay_webhook"):
        assert (folder / name).stat().st_mode & 0o777 == 0o444
    # Another word of honour would shut out the gateway until somebody tells it the new one.
    provision(folder, "--add-s09")
    after = {path.name: path.read_bytes() for path in folder.iterdir()}
    assert after == before | {"shop_key": key.encode(), "sepay_webhook": drawn.encode()}
    (folder / "shop_key").chmod(0o600)
    (folder / "shop_key").write_text("0" * 64 + "\n")
    provision(folder, "--add-s09", code=2)


def test_add_sepay_takes_the_token_from_a_pipe(tmp_path: Path) -> None:
    folder = tmp_path / "secrets"
    provision(folder)
    for wrong in ("", TOKEN[:-1], TOKEN + "x", TOKEN[:-1] + "-", TOKEN[:-1] + "é"):
        said = provision(folder, "--add-sepay", given=wrong, code=2)
        assert TOKEN[:-1] not in said and not (folder / "sepay_token").exists()
    for _ in range(2):
        assert TOKEN not in provision(folder, "--add-sepay", given=f" {TOKEN} \n")
        assert (folder / "sepay_token").read_text() == TOKEN + "\n"
    assert (folder / "sepay_token").stat().st_mode & 0o777 == 0o444
    # A new one never replaces the old one without a word.
    said = provision(folder, "--add-sepay", given=TOKEN[::-1], code=2)
    assert TOKEN not in said and TOKEN[::-1] not in said
    assert (folder / "sepay_token").read_text() == TOKEN + "\n"
