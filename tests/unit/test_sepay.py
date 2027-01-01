"""FR-59, FR-64. What the payment gateway sends, and what its list says, behind a stub.

No test here reaches the gateway itself. The shapes are those of its own pages, read on 01/01/2027.
"""

import hmac
import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import pytest

from src.adapters.sepay import Down, Gateway, Incoming, Refused, pay_codes, received

ROOT = Path(__file__).resolve().parents[2]
TOLD = (ROOT / "contracts/examples/transfer-in.json").read_bytes()
SECRET, NOW, ACCOUNT = "5e" * 32, 1_798_772_700, "0000000001"
TOKEN = "Thu0" * 16
VIETNAM = timezone(timedelta(hours=7))

# --- The message


def signed(raw: bytes, timestamp: str = str(NOW), secret: str = SECRET) -> str:
    return (
        "sha256=" + hmac.new(secret.encode(), timestamp.encode() + b"." + raw, "sha256").hexdigest()
    )


def hear(raw: bytes, account: str = ACCOUNT) -> Incoming:
    return received(raw, signed(raw), str(NOW), SECRET, NOW, account)


def told(**changes: Any) -> bytes:
    return json.dumps(json.loads(TOLD) | changes, ensure_ascii=False).encode()


def refused(raw: bytes, **how: Any) -> str:
    given: dict[str, Any] = {"signature": signed(raw), "timestamp": str(NOW), "now": NOW} | how
    with pytest.raises(Refused) as caught:
        received(raw, secret=SECRET, account=ACCOUNT, **given)
    # Nothing of what was sent goes along with the refusal.
    assert caught.value.args == (caught.value.code,) and caught.value.__cause__ is None
    return caught.value.code


def test_a_message_becomes_what_the_database_books() -> None:
    assert hear(TOLD) == (
        92704,
        None,
        "in",
        27000,
        "FT27001000001",
        datetime(2027, 1, 1, 3, 4, 40, tzinfo=UTC),
        ["TVA2345ABCD"],
        "TVA2345ABCD chuyen tien",
    )


def test_the_signature_is_the_one_of_the_gateway() -> None:
    """Made with openssl after the recipe on its page, not with the code under test."""
    known = "sha256=4b279d288851abf4c420cf0a8ea0eacdcf94ed26cd63bfa75ae73e83d78d558e"
    # Let in, and then found to be no transfer.
    assert refused(b'{"id":1}', signature=known) == "VALIDATION_ERROR"
    assert refused(b'{"id":2}', signature=known) == "INVALID_SIGNATURE"


def test_a_message_somebody_else_wrote_is_refused() -> None:
    good = signed(TOLD)
    for signature in (
        None,
        "",
        "sha256=",
        good[7:],
        good.upper(),
        good + "0",
        "sha256=" + "0" * 64,
        "sha256=" + "é" * 64,
        signed(TOLD, secret="0" * 64),
        signed(TOLD, timestamp=str(NOW - 1)),
        signed(TOLD + b" "),
    ):
        assert refused(TOLD, signature=signature) == "INVALID_SIGNATURE", signature
    # Even one that is no JSON at all: the signature comes first.
    assert refused(b"{", signature=good) == "INVALID_SIGNATURE"


def test_an_old_message_is_refused_even_when_it_is_genuine() -> None:
    for late in (-300, 0, 299.5, 300):
        assert received(TOLD, signed(TOLD), str(NOW), SECRET, NOW + late, ACCOUNT).amount == 27000
    for late in (-301, 300.5, 86_400):
        assert refused(TOLD, now=NOW + late) == "INVALID_SIGNATURE"
    for timestamp in (None, "", "x", f" {NOW}", f"+{NOW}", f"{NOW}.0", "٣", "9" * 5000):
        sent = signed(TOLD, timestamp=timestamp or "")
        assert refused(TOLD, timestamp=timestamp, signature=sent) == "INVALID_SIGNATURE"


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"{",
        b"[]",
        b"null",
        b'"x"',
        b"\xff\xfe",
        b"[" * 100_000,
        TOLD.replace(b'"id": 92704', b'"id": 92704, "id": 92705'),
        TOLD.replace(b'"accumulated": 27000', b'"accumulated": NaN'),
        TOLD.replace(b'"accumulated": 27000', b'"more": {"a": 1, "a": 2}'),
    ],
    ids=lambda raw: str(raw[:12]),
)
def test_a_body_that_says_two_things_or_nothing_is_refused(raw: bytes) -> None:
    assert refused(raw) == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "changes",
    [
        {"id": 0},
        {"id": True},
        {"id": "92704"},
        {"id": 2**63},
        {"transactionDate": "2027-01-01"},
        {"transactionDate": "2027-01-01T10:04:40"},
        {"transactionDate": "2027-02-29 10:04:40"},
        {"transactionDate": "0000-00-00 00:00:00"},
        {"transactionDate": " 2027-01-01 10:04:40"},
        {"transactionDate": None},
        {"accountNumber": 1},
        {"accountNumber": None},
        {"subAccount": 1},
        {"code": ["TVA2345ABCD"]},
        {"content": None},
        {"transferType": "IN"},
        {"transferType": None},
        {"transferAmount": 0},
        {"transferAmount": -27000},
        {"transferAmount": 27000.5},
        {"transferAmount": "27000"},
        {"transferAmount": True},
        {"transferAmount": 2**63},
        {"referenceCode": 27001},
    ],
    ids=str,
)
def test_a_field_of_the_wrong_kind_is_refused(changes: dict[str, Any]) -> None:
    assert refused(told(**changes)) == "VALIDATION_ERROR"


def test_what_may_be_missing_and_what_may_not() -> None:
    whole = json.loads(TOLD)
    for name in ("id", "transactionDate", "accountNumber", "content", "transferType"):
        less = {key: value for key, value in whole.items() if key != name}
        assert refused(json.dumps(less).encode()) == "VALIDATION_ERROR", name
    bare = {key: whole[key] for key in ("id", "transactionDate", "accountNumber", "content")}
    given = hear(json.dumps(bare | {"transferType": "out", "transferAmount": 1}).encode())
    assert (given.way, given.amount, given.reference) == ("out", 1, "")
    # The gateway sends an empty text where its own example says null.
    for nothing in (None, ""):
        given = hear(told(code=nothing, referenceCode=nothing, subAccount=nothing, them={"x": []}))
        assert (given.reference, given.codes) == ("", ["TVA2345ABCD"])


def test_money_on_another_account_is_not_ours() -> None:
    assert refused(told(accountNumber="0000000002")) == "WRONG_ACCOUNT"
    assert refused(told(accountNumber="0000000002", subAccount="")) == "WRONG_ACCOUNT"
    # Some banks only tell of money that came over a second number of the same account.
    assert hear(told(accountNumber="0000000002", subAccount=ACCOUNT)).amount == 27000
    # An API that was not told its account takes no money, least of all anybody's.
    with pytest.raises(Refused, match="WRONG_ACCOUNT"):
        hear(told(subAccount=""), account="")


def test_letters_the_database_cannot_keep_do_not_lose_the_money() -> None:
    given = hear(told(content="a\0b").replace(b"a\\u0000b", b"a\\u0000b\\ud800 TVA2345ABCD"))
    assert given.words == "a\ufffdb\ufffd TVA2345ABCD" and given.codes == ["TVA2345ABCD"]
    assert hear(told(referenceCode="FT\x001")).reference == "FT\ufffd1"


# --- Codes


@pytest.mark.parametrize(
    ("code", "content", "found"),
    [
        ("TVA2345ABCD", "TVA2345ABCD chuyen tien", ["TVA2345ABCD"]),
        (None, "NGUYEN VAN THU tra tien tva2345abcd", ["TVA2345ABCD"]),
        # Banks put their own words round it, with and without a space.
        (None, "MBVCB.123456.TVA2345ABCD.CT tu 0001 toi 0002", ["TVA2345ABCD"]),
        (None, "NGUYENVANTHUTVA2345ABCDFT27001", ["TVA2345ABCD"]),
        (None, "TVA2345ABCDchuyentien", ["TVA2345ABCD"]),
        # Cut in two by a narrow column, or typed in groups.
        (None, "GD 0001-TVA2345 ABCD chuyen tien", ["TVA2345ABCD"]),
        (None, "TVA2345ABC\nD", ["TVA2345ABCD"]),
        (None, "T VA2345ABCD", ["TVA2345ABCD"]),
        (None, "tva 2345 abcd", ["TVA2345ABCD"]),
        (None, "TVA.2345.ABCD;", ["TVA2345ABCD"]),
        (None, "TVA2345-ABCD-", ["TVA2345ABCD"]),
        # The same letters twice: which of the two it was, the orders know.
        (None, "TVATVA2345ABCD", ["TVATVA2345A", "TVA2345ABCD"]),
        # Its own reading first, and each once.
        ("TVR99999999", "TVA2345ABCD TVR99999999 TVA2345ABCD", ["TVR99999999", "TVA2345ABCD"]),
        ("TVA2345ABCDCHUYEN", "", ["TVA2345ABCD"]),
        ("DH123456", "khong co ma", []),
        (None, "", []),
    ],
)
def test_a_code_is_found_the_way_banks_write_it(
    code: str | None, content: str, found: list[str]
) -> None:
    assert pay_codes(code, content) == found


@pytest.mark.parametrize(
    "content",
    [
        # One letter short, a letter nobody draws, another prefix.
        "TVA2345ABC",
        "TVA2345ABC0",
        "TVAI345ABCD",
        "TVB2345ABCD",
        "TV2345ABCD",
        # The next word never fills up a code that was cut short.
        "TVA2345 chuyen tien",
        "TVA2345AB cam on ban",
        "TVA mua 1 la so",
        "TVA 23 45 AB CD",
        "TVA2345   ABCD",
        "TVA2345/ABCD",
        "TVA2345ĐABCD",
        "TVA2345 ABCDĐ",
        # Letters that only become plain ones when they are made capital.
        "TVA2345ABC\u017f",
        "TVA2345ABC\u212a",
    ],
)
def test_no_code_is_made_up(content: str) -> None:
    assert pay_codes(None, content) == []


# --- The list


class Stub:
    """A gateway that says what it is told to, on this machine only."""

    def __init__(self) -> None:
        self.url = ""
        self.pages: list[bytes] = []
        self.status, self.headers = 200, {"Content-Type": "application/json"}
        self.wait = 0.0
        self.asked: list[tuple[str, dict[str, list[str]], dict[str, str], float]] = []

    def says(self, *pages: list[Any], more: bool = False) -> None:
        self.pages = [
            listing(items, number, more or number < len(pages))
            for number, items in enumerate(pages, 1)
        ]


def listing(items: list[Any], page: int = 1, more: bool = False) -> bytes:
    pages = {"total": 9, "per_page": 100, "current_page": page, "last_page": 9, "has_more": more}
    return json.dumps(
        {"status": "success", "data": items, "meta": {"pagination": pages}}, ensure_ascii=False
    ).encode()


def item(number: int = 1, **changes: Any) -> dict[str, Any]:
    return {
        "id": str(UUID(int=number)),
        "transaction_date": "2027-01-01 10:04:40",
        "account_number": ACCOUNT,
        "va": None,
        "transfer_type": "in",
        "amount_in": 27000,
        "amount_out": 0,
        "accumulated": 27000,
        "transaction_content": "TVA2345ABCD chuyen tien",
        "reference_number": "FT27001000001",
        "code": None,
        "bank_brand_name": "Thử",
        "webhook_success": 0,
    } | changes


@contextmanager
def served() -> Iterator[Stub]:
    stub = Stub()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            at = urlsplit(self.path)
            query = parse_qs(at.query, strict_parsing=True)
            stub.asked.append((at.path, query, dict(self.headers), time.monotonic()))
            number = int(query["page"][0])
            body = stub.pages[min(number, len(stub.pages)) - 1] if stub.pages else b""
            self.send_response(stub.status)
            for name, value in stub.headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                # Half now and half later, as a slow service would.
                self.wfile.write(body[: len(body) // 2])
                self.wfile.flush()
                time.sleep(stub.wait)
                self.wfile.write(body[len(body) // 2 :])
            except OSError:
                pass

        def log_message(self, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    stub.url = f"http://127.0.0.1:{server.server_port}/v2"
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    try:
        yield stub
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.fixture
def stub() -> Iterator[Stub]:
    with served() as stub:
        yield stub


SINCE, UNTIL = datetime(2026, 12, 29, 17, tzinfo=UTC), datetime(2027, 1, 1, 3, tzinfo=UTC)


def gateway(stub: Stub) -> Gateway:
    return Gateway(stub.url, ACCOUNT, TOKEN)


def down(stub: Stub) -> str:
    with pytest.raises(Down) as caught:
        gateway(stub).page(SINCE, UNTIL, 1)
    assert TOKEN not in repr(caught.value) and caught.value.__cause__ is None
    return caught.value.why


def test_the_list_is_asked_for_the_way_its_page_says(stub: Stub) -> None:
    stub.says([item()])
    given = gateway(stub).page(SINCE, UNTIL, 1)
    ((path, query, headers, _),) = stub.asked
    assert path == "/v2/transactions" and headers["Authorization"] == f"Bearer {TOKEN}"
    # Vietnam time, like everything the gateway writes.
    assert query == {
        "transaction_date_from": ["2026-12-30 00:00:00"],
        "transaction_date_to": ["2027-01-01 10:00:00"],
        "transaction_date_sort": ["asc"],
        "per_page": ["100"],
        "page": ["1"],
    }
    assert (given.bad, given.more) == (0, False)
    assert given.items == [
        (
            None,
            UUID(int=1),
            "in",
            27000,
            "FT27001000001",
            datetime(2027, 1, 1, 3, 4, 40, tzinfo=UTC),
            ["TVA2345ABCD"],
            "TVA2345ABCD chuyen tien",
        )
    ]


def test_the_message_and_the_list_say_the_same_of_one_transfer(stub: Stub) -> None:
    """All the database has to pair the two by."""
    stub.says([item()])
    (listed,) = gateway(stub).page(SINCE, UNTIL, 1).items
    assert listed[2:] == hear(TOLD)[2:]


def test_money_out_and_amounts_written_as_text(stub: Stub) -> None:
    out = item(2, transfer_type="out", amount_in=0, amount_out=30500)
    # The first version of this list wrote them so.
    old = item(3, amount_in="27000.00", amount_out="0.00")
    stub.says([out, old, item(4, reference_number=None, transaction_content=None, code="")])
    page = gateway(stub).page(SINCE, UNTIL, 1)
    assert [(one.way, one.amount) for one in page.items] == [
        ("out", 30500),
        ("in", 27000),
        ("in", 27000),
    ]
    assert (page.items[2].reference, page.items[2].words, page.items[2].codes) == ("", "", [])


def test_other_accounts_are_left_out_and_a_second_number_is_not(stub: Stub) -> None:
    # What is not ours is not looked at any further either.
    theirs = item(5, account_number="0000000002", amount_in="?")
    stub.says([theirs, item(6, account_number="0000000002", va=ACCOUNT), item(7, va="VA001")])
    page = gateway(stub).page(SINCE, UNTIL, 1)
    assert [one.api for one in page.items] == [UUID(int=6), UUID(int=7)] and page.bad == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"id": 92704},
        {"id": "92704"},
        {"transaction_date": "01/01/2027 10:04"},
        {"transaction_date": None},
        {"account_number": None},
        {"transfer_type": "both"},
        {"amount_in": 0},
        {"amount_in": None},
        {"amount_in": "27.000"},
        {"amount_in": "27000.50"},
        {"amount_in": 27000.5},
        {"amount_in": True},
        {"amount_in": 2**63},
        {"transaction_content": 5},
        {"reference_number": 27001},
        {"code": 5},
    ],
    ids=str,
)
def test_one_item_nobody_can_read_is_counted(stub: Stub, changes: dict[str, Any]) -> None:
    less = item(8)
    del less["transaction_date"]
    stub.says([item(1), item(2, **changes), less, "x", None, item(3)])
    page = gateway(stub).page(SINCE, UNTIL, 1)
    assert [one.api for one in page.items] == [UUID(int=1), UUID(int=3)] and page.bad == 4


def test_one_page_after_the_other_and_never_more_than_three_a_second(stub: Stub) -> None:
    stub.says([item(1)], [item(2)], [item(3)], [item(4)])
    line = gateway(stub)
    pages = [line.page(SINCE, UNTIL, number) for number in range(1, 5)]
    assert [page.items[0].api for page in pages] == [UUID(int=number) for number in range(1, 5)]
    assert [page.more for page in pages] == [True, True, True, False]
    assert stub.asked[3][3] - stub.asked[0][3] >= 1


@pytest.mark.parametrize("status", [302, 401, 403, 404, 422, 429, 500, 503])
def test_an_answer_that_is_no_list_says_only_its_number(stub: Stub, status: int) -> None:
    stub.status, stub.pages = status, [f'{{"message":"{TOKEN}"}}'.encode()]
    assert down(stub) == f"http_{status}"
    assert len(stub.asked) == 1


def test_the_token_never_follows_a_redirect(stub: Stub) -> None:
    with served() as elsewhere:
        stub.status, stub.headers = 302, {"Location": elsewhere.url + "/transactions?page=1"}
        assert down(stub) == "http_302"
        assert elsewhere.asked == [] and len(stub.asked) == 1


def test_an_answer_of_another_shape_is_no_empty_list(stub: Stub) -> None:
    """Taken for one, lost money would look as if it had never come."""
    whole = json.loads(listing([item()]))
    shapes: list[Any] = [
        [],
        {},
        whole | {"data": None},
        whole | {"data": {"id": 1}},
        whole | {"meta": {}},
        whole | {"meta": {"pagination": {"has_more": "false"}}},
        # There is more, and nothing on this page: it would never end.
        json.loads(listing([], more=True)),
    ]
    for body in (b"", b"<html>", b"[" * 100_000, *(json.dumps(shape).encode() for shape in shapes)):
        stub.pages = [body]
        assert down(stub) == "unreadable", body[:60]
    stub.says([])
    assert gateway(stub).page(SINCE, UNTIL, 1) == ([], 0, False)


def test_a_slow_or_endless_answer_is_given_up(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    stub.says([item()])
    monkeypatch.setattr("src.adapters.sepay._PATIENCE", 0.5)
    stub.wait, began = 1.5, time.monotonic()
    assert down(stub) == "broken_off"
    assert time.monotonic() - began < 1.4
    stub.wait = 0
    monkeypatch.setattr("src.adapters.sepay._LONGEST", 50)
    assert down(stub) == "broken_off"


def test_nobody_there_is_said_so() -> None:
    line = Gateway("http://127.0.0.1:9/v2", ACCOUNT, TOKEN)
    with pytest.raises(Down) as caught:
        line.page(SINCE, UNTIL, 1)
    assert caught.value.why == "no_connection"
    assert TOKEN not in repr(line)


def test_where_the_list_may_be(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("SHOP_ACCOUNT_NUMBER", ACCOUNT)
    (tmp_path / "sepay_token").write_text(TOKEN + "\n")
    for url in (
        "https://userapi-sandbox.sepay.vn/v2",
        "http://127.0.0.1:8080/v2",
        "http://fake-gateway:8080/v2",
    ):
        monkeypatch.setenv("SEPAY_API", url)
        assert Gateway.load() == Gateway(url, ACCOUNT, TOKEN)
    for url in (
        "",
        # Real money. Nobody has decided on that.
        "https://userapi.sepay.vn/v2",
        "https://my.sepay.vn/userapi",
        "http://userapi-sandbox.sepay.vn/v2",
        "https://userapi-sandbox.sepay.vn/v2/",
        "https://userapi-sandbox.sepay.vn.example/v2",
        "https://fake-gateway/v2",
        "http://example.test/v2",
        # An address elsewhere, written without a dot.
        "http://134744072/v2",
        "http://0x08080808/v2",
        "http://a@b/v2",
    ):
        monkeypatch.setenv("SEPAY_API", url)
        with pytest.raises(ValueError, match="SEPAY_API"):
            Gateway.load()


def test_a_token_or_an_account_that_cannot_be_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("SEPAY_API", "http://127.0.0.1:8080/v2")
    monkeypatch.setenv("SHOP_ACCOUNT_NUMBER", ACCOUNT)
    with pytest.raises(ValueError, match="sepay_token"):
        Gateway.load()
    for wrong in ("", "x" * 63, "x" * 65, "x" * 63 + "-", "x" * 32 + "\n" + "x" * 31):
        (tmp_path / "sepay_token").write_text(wrong)
        with pytest.raises(ValueError, match="sepay_token") as caught:
            Gateway.load()
        assert not wrong or wrong not in str(caught.value)
    (tmp_path / "sepay_token").write_text(TOKEN)
    for account in ("", "1", "0000-000001"):
        monkeypatch.setenv("SHOP_ACCOUNT_NUMBER", account)
        with pytest.raises(ValueError, match="SHOP_ACCOUNT_NUMBER"):
            Gateway.load()
