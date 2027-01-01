"""FR-59, FR-64. The payment gateway SePay: the message it sends about one transfer, and its list.

Another gateway is another module that gives an Incoming. Both ways end in tuvi.book_transfer, which
knows a transfer told twice by its direction, amount, reference and time. What either says about
money is data from outside: it is checked here, and nothing of it is put into an error.
"""

import hmac
import json
import os
import re
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path
from socket import SHUT_RDWR
from threading import Event, Timer
from typing import Any, Literal, NamedTuple, Self
from urllib.parse import urlencode, urlsplit
from uuid import UUID

# The gateway writes every time without saying where: it is this one.
VIETNAM = timezone(timedelta(hours=7))
_MOMENT = "%Y-%m-%d %H:%M:%S"
# PostgreSQL keeps neither. Money is not turned away over a letter.
_UNSTORED = re.compile("[\0\ud800-\udfff]")

type Way = Literal["in", "out"]


class Incoming(NamedTuple):
    """One transfer, in the order tuvi.book_transfer takes it before the key."""

    # Its number in a message, or in the list. They have nothing to do with each other.
    webhook: int | None
    api: UUID | None
    way: Way
    amount: int
    reference: str
    moment: datetime
    codes: list[str]
    words: str


class Refused(Exception):
    """Why a message is not taken: INVALID_SIGNATURE, VALIDATION_ERROR or WRONG_ACCOUNT."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


# --- The message

# Seconds between its clock and ours, either way.
_LATE = 300


def received(
    raw: bytes, signature: str | None, timestamp: str | None, secret: str, now: float, account: str
) -> Incoming:
    """The transfer in a message, or Refused. Nothing of the body is read before its signature."""
    if not re.fullmatch("[0-9]{1,12}", timestamp or "") or abs(now - int(timestamp or 0)) > _LATE:
        raise Refused("INVALID_SIGNATURE")
    made = hmac.new(secret.encode(), f"{timestamp}.".encode() + raw, "sha256").hexdigest()
    if not hmac.compare_digest(f"sha256={made}".encode(), (signature or "").encode()):
        raise Refused("INVALID_SIGNATURE")
    try:
        data = _json(raw)
        ident, amount = data["id"], data["transferAmount"]
        words = _text(data["content"], needed=True)
        if type(ident) is not int or not 0 < ident < 2**63 or type(amount) is not int:
            raise ValueError
        given = Incoming(
            ident,
            None,
            _way(data["transferType"]),
            _amount(amount),
            _text(data.get("referenceCode")),
            _moment(data["transactionDate"]),
            pay_codes(_text(data.get("code")), words),
            words,
        )
        numbers = _text(data["accountNumber"], needed=True), _text(data.get("subAccount"))
    except ValueError, KeyError, TypeError, AttributeError, RecursionError:
        raise Refused("VALIDATION_ERROR") from None
    if not account or account not in numbers:
        raise Refused("WRONG_ACCOUNT")
    return given


# --- What both have in common


def _json(raw: bytes) -> Any:
    """A name said twice is refused, because another reader could take the other value."""
    return json.loads(raw.decode(), object_pairs_hook=_once, parse_constant=_never, parse_float=str)


def _once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError
    return found


def _never(constant: str) -> None:
    raise ValueError


def _way(value: object) -> Way:
    if value == "in":
        return "in"
    if value == "out":
        return "out"
    raise ValueError


def _amount(value: object) -> int:
    """Whole dong. The first version of the list wrote them as text, like 27000.00. Three digits
    after the dot would be thousands, and nobody guesses about money."""
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,18}(\.00?)?", value):
        value = int(value.partition(".")[0])
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError
    return value


def _text(value: object, needed: bool = False) -> str:
    if value is None and not needed:
        return ""
    if not isinstance(value, str):
        raise TypeError
    return _UNSTORED.sub("\ufffd", value)


def _moment(value: object) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        "[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}", value
    ):
        raise ValueError
    return datetime.strptime(value, _MOMENT).replace(tzinfo=VIETNAM)


# The letters tuvi.pay_code draws from. TVA stands for an order, TVR for a refund. Looking ahead, so
# that a code is found inside what looked like the start of another one.
_CODE = re.compile(
    r"(?=(TV[AR][2-9A-HJ-NP-Z]{8}|T(?:[\s.-]?[2-9A-HJ-NP-Z]){10}))", re.IGNORECASE | re.ASCII
)
_BREAK = re.compile(r"[\s.-]")


def pay_codes(code: str | None, content: str) -> list[str]:
    """The codes in the words of a transfer, those the gateway found itself first, each once.

    Banks glue their own words to a code, write it small, or cut it with a space or a dot. A code in
    one piece is taken wherever it stands. One in two or three pieces must end where a word ends, or
    the words after a code that was cut short would fill it up. An order has one code out of a
    million million, so what still looks like one by chance buys nothing.
    """
    found: dict[str, None] = {}
    for words in (code or "", content):
        for match in _CODE.finditer(words):
            pieces = _BREAK.split(match[1])
            whole = "".join(pieces).upper()
            if len(pieces) > 1 and (len(pieces) > 3 or words[match.end(1) :][:1].isalnum()):
                continue
            if whole[1] == "V" and whole[2] in "AR":
                found[whole] = None
    return list(found)


# --- The list

# Bytes. A page is a hundred transfers, and nobody else decides how much memory is used here.
_LONGEST = 2_000_000
# Seconds for one page, and for somebody to say they are there.
_PATIENCE = 20.0
_GREETING = 10
# The gateway takes three requests a second from one address.
_GAP = 0.35


class Down(Exception):
    """No list, worth another attempt. why goes into the log, so it is one of our own words."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


class Page(NamedTuple):
    items: list[Incoming]
    # How many could not be read.
    bad: int
    more: bool


@dataclass
class Gateway:
    """The list of everything the gateway saw on the account, by its API v2."""

    url: str
    account: str
    token: str = field(repr=False)
    _next: float = field(default=0.0, init=False, repr=False, compare=False)

    @classmethod
    def load(cls) -> Self:
        """Only the gateway's own place for trying things out, or a stand-in on a private network.
        The address of real accounts is refused until somebody decides to take real money."""
        url, account = os.getenv("SEPAY_API", ""), os.getenv("SHOP_ACCOUNT_NUMBER", "")
        if not re.fullmatch(
            r"https://userapi-sandbox\.sepay\.vn/v2"
            r"|http://(127\.0\.0\.1|[a-z][a-z0-9-]*)(:[0-9]{1,5})?(/[\w-]+)*",
            url,
        ):
            raise ValueError("Invalid SEPAY_API")
        if not re.fullmatch("[0-9A-Z]{6,19}", account):
            raise ValueError("Invalid SHOP_ACCOUNT_NUMBER")
        try:
            raw = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / "sepay_token").read_bytes()
        except OSError:
            raise ValueError("Missing secret: sepay_token") from None
        if not re.fullmatch(rb"[A-Za-z0-9]{64}\n?", raw):
            raise ValueError("Invalid secret: sepay_token")
        return cls(url, account, raw.decode("ascii").strip())

    def page(self, since: datetime, until: datetime, number: int) -> Page:
        """One page, oldest first, or Down. Never tries again by itself."""
        asked = {
            "transaction_date_from": since.astimezone(VIETNAM).strftime(_MOMENT),
            "transaction_date_to": until.astimezone(VIETNAM).strftime(_MOMENT),
            "transaction_date_sort": "asc",
            "per_page": 100,
            "page": number,
        }
        time.sleep(max(self._next - time.monotonic(), 0))
        self._next = time.monotonic() + _GAP
        try:
            data = _json(_get(f"{self.url}/transactions?{urlencode(asked)}", self.token))
            items, more = data["data"], data["meta"]["pagination"]["has_more"]
            if type(items) is not list or type(more) is not bool or (more and not items):
                raise ValueError
        except ValueError, KeyError, TypeError, RecursionError:
            raise Down("unreadable") from None
        return Page(*self._ours(items), more)

    def _ours(self, items: Iterable[Any]) -> tuple[list[Incoming], int]:
        found, bad = [], 0
        for item in items:
            try:
                numbers = _text(item["account_number"], needed=True), _text(item.get("va"))
                if self.account in numbers:
                    found.append(_listed(item))
            except ValueError, KeyError, TypeError, AttributeError:
                bad += 1
        return found, bad


def _listed(item: Mapping[str, Any]) -> Incoming:
    way, words = _way(item["transfer_type"]), _text(item["transaction_content"])
    if type(item["id"]) is not str:
        raise TypeError
    return Incoming(
        None,
        UUID(item["id"]),
        way,
        _amount(item[f"amount_{way}"]),
        _text(item["reference_number"]),
        _moment(item["transaction_date"]),
        pay_codes(_text(item.get("code")), words),
        words,
    )


def _get(url: str, token: str) -> bytes:
    """One request and nothing else. Following a redirect would hand the token to whoever it names."""
    at = urlsplit(url)
    kind = HTTPSConnection if at.scheme == "https" else HTTPConnection
    line = kind(at.hostname or "", at.port, timeout=min(_PATIENCE, _GREETING))
    try:
        line.connect()
    except OSError:
        line.close()
        raise Down("no_connection") from None
    # Held here, because the connection lets go of it once the headers are read.
    wire, late = line.sock, Event()

    def cut() -> None:
        late.set()
        try:
            wire.shutdown(SHUT_RDWR)
        except OSError:
            pass

    # The limit of a socket is for one wait, and an answer may come in many small pieces.
    clock = Timer(_PATIENCE, cut)
    clock.daemon = True
    clock.start()
    try:
        line.request(
            "GET",
            f"{at.path}?{at.query}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
                "User-Agent": "python",
            },
        )
        answer, whole = line.getresponse(), b""
        while (piece := answer.read1(65_536)) and len(whole) <= _LONGEST:
            whole += piece
    except OSError, HTTPException, ValueError:
        raise Down("broken_off") from None
    finally:
        clock.cancel()
        line.close()
    if late.is_set() or len(whole) > _LONGEST:
        raise Down("broken_off")
    if answer.status != 200:
        raise Down(f"http_{answer.status}")
    return whole
