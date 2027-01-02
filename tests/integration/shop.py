"""S09. A guest buys, the bank tells, and money that goes astray is found again. No real money.

The gateway is played by this script, which signs messages as it does, and by fake_bank.py, which
lists transfers as it does.
"""

import hmac
import json
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.client import HTTPSConnection
from pathlib import Path
from typing import Any
from uuid import uuid4

from tests.integration.accounts import PASSWORD, Client, sign_up
from tests.integration.admin import ADMIN, PEOPLE, SCRIPT, STORE, bootstrap, enrol, save, wait
from tests.integration.content import fixture_sql
from tests.integration.platform_edge import Edge
from tests.integration.readings import BIRTH, BOOK, LIBRARY, PALACES, VERSION, settings

WEBHOOK = "/v1/payments/webhook"
QUOTES, ORDERS, WALLET = "/v1/quotes", "/v1/orders", "/v1/wallet"
SALES, TRANSFERS = ADMIN + "/sales", ADMIN + "/transfers"
ACCOUNT = "0000000001"
# What the compose files of this stage read.
ENV = {
    "SHOP_BANK_BIN": "970400",
    "SHOP_BANK_NAME": "Ngân hàng thử",
    "SHOP_ACCOUNT_NUMBER": ACCOUNT,
    "SHOP_ACCOUNT_HOLDER": "TUVI THU NGHIEM",
    "SEPAY_API": "http://bank:9100/v2",
    "SHOP_EVERY_SECONDS": "5",
}
# A name and words a bank could write. None of it may be in a log.
PAYER = "TRAN THI QA THU"
TOP_UP = {"product": "nap_nho", "profile_id": None, "section": None, "pay": "bank"}
# Transfers the message and the list both told of.
TOLD_TWICE = (
    "SELECT count(*) FROM tuvi.transfers WHERE webhook_id IS NOT NULL AND api_id IS NOT NULL"
)
# What has to be the same in a restored copy.
BOOKS = {
    "orders": "SELECT state, count(*), sum(total_xu) FROM tuvi.orders GROUP BY 1 ORDER BY 1",
    "transfers": "SELECT state, count(*), sum(amount) FROM tuvi.transfers GROUP BY 1 ORDER BY 1",
    "grants": "SELECT returned_at IS NULL, count(*), sum(xu) FROM tuvi.grants GROUP BY 1 ORDER BY 1",
    "refunds": "SELECT state, count(*) FROM tuvi.refunds GROUP BY 1 ORDER BY 1",
    "xu": "SELECT kind, count(*), sum(amount) FROM tuvi.xu_entries GROUP BY 1 ORDER BY 1",
}
SHUT = ("stop", "api", "worker", "worker-monitor", "worker-readings", "shop-worker", "backup")
VIETNAM = timezone(timedelta(hours=7))


class Bank:
    """Both ways the gateway tells of one transfer."""

    def __init__(self, compose: Callable[..., str], edge: Edge, secret: str) -> None:
        self.compose, self.edge, self.secret = compose, edge, secret
        self.sent = 0

    def transfer(self, words: str, amount: int, way: str = "in") -> dict[str, Any]:
        """The message about a transfer of this moment."""
        self.sent += 1
        return {
            "id": 7_000_000 + self.sent,
            "gateway": "Ngân hàng thử",
            "transactionDate": datetime.now(VIETNAM).strftime("%Y-%m-%d %H:%M:%S"),
            "accountNumber": ACCOUNT,
            "subAccount": None,
            "code": None,
            "content": f"{PAYER} {words}",
            "transferType": way,
            "description": f"{PAYER} {words}",
            "transferAmount": amount,
            "accumulated": 0,
            "referenceCode": f"QA{self.sent:08}",
        }

    def tell(self, message: dict[str, Any], expected: int = 200, secret: str = "") -> Any:
        raw, moment = json.dumps(message).encode(), str(int(time.time()))
        made = hmac.new((secret or self.secret).encode(), f"{moment}.".encode() + raw, "sha256")
        headers = {
            "Content-Type": "application/json",
            "X-SePay-Signature": "sha256=" + made.hexdigest(),
            "X-SePay-Timestamp": moment,
        }
        line = HTTPSConnection(self.edge.address, context=self.edge.client, timeout=10)
        try:
            line.request("POST", WEBHOOK, raw, headers)
            answer = line.getresponse()
            body = json.loads(answer.read())
        finally:
            line.close()
        assert answer.status == expected, (answer.status, body.get("code"))
        return body

    def list(self, *messages: dict[str, Any], fail: int = 0) -> None:
        """Puts transfers into the list, or has it answer with an error."""
        transfers = [
            {
                "id": str(uuid4()),
                "transaction_date": one["transactionDate"],
                "account_number": one["accountNumber"],
                "va": None,
                "transfer_type": one["transferType"],
                "amount_in": one["transferAmount"] if one["transferType"] == "in" else 0,
                "amount_out": one["transferAmount"] if one["transferType"] == "out" else 0,
                "accumulated": 0,
                "transaction_content": one["content"],
                "reference_number": one["referenceCode"],
                "code": None,
            }
            for one in messages
        ]
        given = json.dumps({"fail": fail, "transfers": transfers})
        command = ("python", "/opt/fake_bank.py", "tell")
        self.compose("exec", "-T", "bank", *command, given=given)


def exercise_shop(
    run: Callable[..., str],
    compose: Callable[..., str],
    edge: Edge,
    phase: Callable[[str], None],
    healthy: Callable[[], None],
    private: list[str],
    directory: Path,
) -> None:
    sql = fixture_sql(compose)
    clients = {name: Client(edge) for name in PEOPLE}
    # The editor of the other stages keeps the books here.
    boss, finance, guest = (clients[name] for name in ("boss", "editor", "guest"))
    private.extend([PASSWORD, *PEOPLE.values(), BIRTH["date"], PAYER, ACCOUNT])
    for name, email in PEOPLE.items():
        sign_up(clients[name], sql, email, private)
    bootstrap(compose)
    enrol(boss, private, directory / "boss_totp")
    body = {"email": PEOPLE["editor"], "roles": ["finance"], "reason": "Bộ thử S09"}
    boss.request("PUT", ADMIN + "/staff", 200, body)
    enrol(finance, private, directory / "editor_totp")
    bank = Bank(compose, edge, (directory / "sepay_webhook").read_text().strip())

    built = directory / "goi.json"
    run(sys.executable, "tools/knowledge.py", "build", BOOK, str(built))
    compose(*LIBRARY, "import", given=built.read_text())
    compose(*LIBRARY, "publish", VERSION, sql("SELECT id FROM tuvi.kb_packs"))
    settings(
        boss, enabled=True, chat_enabled=True, model="gia-lap", reader="gia-lap",
        monthly_budget_cents=1000, daily_turns=20,
    )  # fmt: skip
    for purpose in ("profile_storage", "ai_processing"):
        guest.request("PUT", "/v1/me/consents", 200, {"purpose": purpose, "granted": True})
    profile = save(guest, BIRTH, "Hồ sơ mua hàng", private)
    desk = f"/v1/profiles/{profile}/readings"

    # Nothing is sold until the owner opens the shop, and the free turns are there meanwhile.
    assert guest.request("GET", "/v1/products", 200)["mode"] == "off"
    free = guest.request("GET", desk, 200)
    assert free["shop"] is None and free["turns"]["left"] == 20
    wish = {"product": "tron_la_so", "profile_id": profile, "section": None, "pay": "bank"}
    assert guest.request("POST", QUOTES, 409, wish)["code"] == "SHOP_CLOSED"
    phase("shop-open")
    assert guest.request("GET", "/v1/products", 200)["mode"] == "open"
    question = {"profile_id": profile, "palace": "menh"}
    refusal = guest.request("POST", "/v1/readings", 402, question, key=str(uuid4()))
    assert refusal["code"] == "PAYMENT_REQUIRED"

    # From the price to the code for the bank. The answer to the order is lost on its way back, and
    # pressing again makes no second order.
    phase("shop-buy")
    (order,) = waiting(guest)
    said = order["payment"]
    private.append(said["content"])
    sections = [one["id"] for one in order["sections"]]
    assert set(PALACES) <= set(sections) and order["total_xu"] == 9 * len(sections)
    assert said["amount_vnd"] == order["total_vnd"] == 1000 * order["total_xu"]

    # Nobody else can say that it was paid.
    paid = bank.transfer(said["content"], said["amount_vnd"])
    assert bank.tell(paid, 401, secret="0" * 64)["code"] == "INVALID_SIGNATURE"
    other = paid | {"accountNumber": "0000000002"}
    assert bank.tell(other, 422)["code"] == "WRONG_ACCOUNT"
    assert shown(guest, order)["state"] == "waiting"
    assert sql("SELECT count(*) FROM tuvi.transfers") == "0"

    # The gateway says it ten times, and the list says it once more. Everything opens once.
    with ThreadPoolExecutor(max_workers=5) as pool:
        answers = list(pool.map(lambda _: bank.tell(paid), range(10)))
    assert answers == [{"success": True}] * 10
    bank.list(paid)
    wait(lambda: sql(TOLD_TWICE) == "1", 30)
    bought = shown(guest, order)
    assert (bought["state"], len(bought["received"]), bought["balance"]) == ("paid", 1, 0)
    assert len(bought["grants"]) == len(sections) + 1
    assert guest.request("GET", desk, 200)["shop"]["open"] == sorted([*sections, "tat_ach"])
    phase("shop-paid")
    written = f"SELECT count(*) FROM tuvi.readings WHERE profile_id='{profile}' AND state='ready'"
    assert sql(written) == "1"

    # A message that never came. The list tells, and the message that comes after all changes nothing.
    phase("shop-top-up")
    (topping,) = waiting(guest)
    private.append(topping["payment"]["content"])
    late = bank.transfer(topping["payment"]["content"], topping["payment"]["amount_vnd"])
    bank.list(late)
    wait(lambda: bool(shown(guest, topping)["state"] == "paid"), 30)
    bank.tell(late)
    assert (sql("SELECT count(*) FROM tuvi.transfers"), sql(TOLD_TWICE)) == ("2", "2")
    assert guest.request("GET", WALLET, 200)["balance"] == 105
    phase("shop-wallet")
    wallet = guest.request("GET", WALLET, 200)
    assert (wallet["balance"], wallet["questions_left"]) == (85, 10)

    # A section nobody wrote gives its xu back once, and its two questions go with it.
    phase("shop-return")
    assert guest.request("GET", WALLET, 200)["balance"] == 94
    opened = guest.request("GET", desk, 200)["shop"]["open"]
    # Without the section that went back, and with the palace that is never sold.
    assert len(opened) == len(sections) and {"menh", "tat_ach"} <= {*opened}

    # The same section once more, alone this time and from the purse.
    phase("shop-again")
    assert guest.request("GET", WALLET, 200)["balance"] == 79
    assert "quan_loc" in guest.request("GET", desk, 200)["shop"]["open"]

    astray(bank, guest, finance, sql, phase, private, directory)

    # The database goes away. The gateway hears that it has to come again, the page says so too.
    extra = buy(guest, "nap_nho")
    private.append(extra["payment"]["content"])
    kept = bank.transfer(extra["payment"]["content"], extra["payment"]["amount_vnd"])
    phase("shop-ready")
    compose("stop", "postgres")
    bank.tell(kept, 503)
    phase("shop-lost")
    compose("up", "-d", "--wait", "--no-deps", "postgres")
    healthy()
    phase("shop-back")
    bank.tell(kept)
    assert shown(guest, extra)["state"] == "paid"

    # The gateway does not answer for a while. The worker lives on and reads the list afterwards.
    bank.list(fail=503)
    before = finance.request("GET", SALES, 200)["bank"]["listed_at"]
    time.sleep(12)
    assert finance.request("GET", SALES, 200)["bank"]["listed_at"] <= later(before, 6)
    bank.list()
    wait(lambda: finance.request("GET", SALES, 200)["bank"]["listed_at"] > later(before, 12), 90)

    rights(sql)
    trail = {item["action"] for item in boss.request("GET", ADMIN + "/audit", 200)["items"]}
    wanted = {"sales.mode", "transfers.read", "transfer.settle", "refund.open"}
    assert wanted <= trail, wanted - trail

    again = shown(guest, order)
    # An archive, then money for an order that is in it. The message about that money is lost along
    # with the database, and the list brings it back into the restored copy.
    last = buy(guest, "nap_lon")
    private.append(last["payment"]["content"])
    compose("exec", "-T", "backup", *SCRIPT, "backup", timeout=120)
    archive = max(
        name for name in compose("exec", "-T", "backup", "ls", STORE).split() if ".dump" in name
    )
    books = {name: sql(query) for name, query in BOOKS.items()}
    compose(*SHUT, timeout=120)
    compose("rm", "-sf", "postgres", timeout=60)
    volumes = json.loads(compose("config", "--format", "json"))["volumes"]
    run("docker", "volume", "rm", volumes["pgdata"]["name"])
    compose("up", "-d", "--wait", "--no-deps", "postgres", timeout=120)
    restore = ("run", "--rm", "--no-deps", "-T", "restore", "restore", archive)
    print(compose("--profile", "recovery", *restore, timeout=300), flush=True)
    assert {name: sql(query) for name, query in BOOKS.items()} == books
    bank.list(bank.transfer(last["payment"]["content"], last["payment"]["amount_vnd"]))
    compose("up", "-d", "--wait", *SHUT[1:], timeout=180)
    healthy()
    guest.request("POST", "/v1/sessions", 200, {"email": PEOPLE["guest"], "password": PASSWORD})
    wait(lambda: bool(shown(guest, last)["state"] == "paid"), 60)
    # Nothing more is sold until somebody has compared the books with the bank.
    assert guest.request("GET", "/v1/products", 200)["mode"] == "paused"
    assert guest.request("POST", QUOTES, 409, TOP_UP)["code"] == "SHOP_CLOSED"
    assert shown(guest, order) == again | {"balance": again["balance"] + 330}


def astray(
    bank: Bank,
    guest: Client,
    finance: Client,
    sql: Callable[[str], str],
    phase: Callable[[str], None],
    private: list[str],
    directory: Path,
) -> None:
    """Money that does not fit its order, or names none."""
    balance = guest.request("GET", WALLET, 200)["balance"]

    # Two windows confirm one offer at the same moment.
    offer = guest.request("POST", QUOTES, 201, TOP_UP)["id"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        twins = list(
            pool.map(
                lambda _: guest.request("POST", ORDERS, 200, {"quote_id": offer}, accept=False),
                range(2),
            )
        )
    first = twins[0]
    assert {one["id"] for one in twins} == {first["id"]}
    code, due = first["payment"]["content"], first["payment"]["amount_vnd"]
    private.append(code)

    # Too little and too much become xu and the order waits on. The exact sum buys, also late, and
    # what comes after that becomes xu as well. Less than one xu is only noted down.
    for amount, xu in ((due - 1000, due // 1000 - 1), (due + 2000, due // 1000 + 2), (900, 0)):
        bank.tell(bank.transfer(f"ck {code}", amount))
        balance += xu
        assert guest.request("GET", WALLET, 200)["balance"] == balance
        assert shown(guest, first)["state"] == "waiting"
    past = "clock_timestamp()-interval '1 minute'"
    sql(f"UPDATE tuvi.orders SET expires_at={past} WHERE id='{first['id']}'")
    for _ in range(2):
        bank.tell(bank.transfer(code.lower(), due))
        balance += due // 1000
        assert guest.request("GET", WALLET, 200)["balance"] == balance
    whys = sorted(str(one["why"]) for one in shown(guest, first)["received"])
    assert whys == ["late", "over", "second", "short", "tiny"], whys

    # No code at all. Staff find the order by what the guest says, in the browser. Then the guest
    # wants the money back: the xu go first, and the money leaving the bank closes the refund.
    lost = buy(guest, "nap_nho")
    code = lost["payment"]["content"]
    private.append(code)
    (directory / "pay_code").write_text(code, encoding="ascii")
    bank.tell(bank.transfer("chuyen tien", lost["payment"]["amount_vnd"]))
    assert finance.request("GET", SALES, 200)["pending"]["unknown_transfers"] == 1
    phase("shop-desk")
    assert shown(guest, lost)["state"] == "paid"
    (found,) = finance.request("GET", f"{ADMIN}/orders?code={code}", 200)["items"]
    (sent,) = found["transfers"]
    refund = sent["refund"]
    assert (sent["state"], refund["state"], refund["xu"]) == ("refunding", "waiting", 50)
    assert guest.request("GET", WALLET, 200)["balance"] == balance
    private.append(refund["code"])
    back = bank.transfer(f"hoan tien {refund['code']}", refund["amount_vnd"], way="out")
    bank.list(back)
    wait(lambda: sql(f"SELECT state FROM tuvi.refunds WHERE id='{refund['id']}'") == "done", 30)
    (found,) = finance.request("GET", f"{ADMIN}/orders?code={code}", 200)["items"]
    assert found["transfers"][0]["state"] == "refunded"
    assert finance.request("GET", SALES, 200)["pending"] == {
        "unknown_transfers": 0, "unknown_out": 0, "open_refunds": 0, "waiting_orders": 0
    }  # fmt: skip


def buy(client: Client, product: str) -> dict[str, Any]:
    """An order without a chart, up to the code for the bank."""
    offer = client.request("POST", QUOTES, 201, TOP_UP | {"product": product})
    return client.request("POST", ORDERS, 200, {"quote_id": offer["id"]})


def waiting(client: Client) -> list[dict[str, Any]]:
    items = client.request("GET", ORDERS, 200)["items"]
    return [shown(client, one) for one in items if one["state"] == "waiting"]


def shown(client: Client, order: dict[str, Any]) -> dict[str, Any]:
    return client.request("GET", f"{ORDERS}/{order['id']}", 200)


def later(moment: str, seconds: int) -> str:
    """In the form of the API, so that two of them compare as text."""
    added = datetime.fromisoformat(moment) + timedelta(seconds=seconds)
    return added.isoformat().replace("+00:00", "Z")


def rights(sql: Callable[[str], str]) -> None:
    """Asked of the real database of this project, not of a copy made for a unit test."""
    for table in ("orders", "grants", "transfers", "refunds", "xu_entries"):
        for role in ("tuvi_api", "tuvi_worker", "tuvi_backup"):
            for right in ("UPDATE", "DELETE", "TRUNCATE"):
                may = sql(f"SELECT has_table_privilege('{role}','tuvi.{table}','{right}')")
                assert may == "f", (role, table, right)
        assert sql(f"SELECT has_table_privilege('tuvi_backup','tuvi.{table}','SELECT')") == "t"
        assert sql(f"SELECT has_table_privilege('tuvi_worker','tuvi.{table}','SELECT')") == "f"
