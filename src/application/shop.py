"""What is for sale: what each product opens, who may have it and what it is called.

Prices are rows in the database and change from day to day. What a product contains is code, with a
version, and an order keeps both as they were.
"""

import hmac
import os
import re
from collections.abc import Collection, Mapping
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any, NamedTuple, Self
from uuid import UUID

from src.application.profiles import ProfileError
from src.application.reading import PLACES, SILENT, Count
from src.application.topics import TOPICS

XU_VND = 1000
MODES = ("off", "paused", "open")
# Measured on 120 made-up births with the book in use on 2027-01-01: 6 at least, 11 in the middle,
# 14 at most.
TYPICAL = 11
QUOTE_SECONDS = 900
# Every quote is a row, and nobody compares this many within an hour.
QUOTES_PER_HOUR = 60
# What was paid for is never held up by the limit of the free days. This only stops a runaway.
PAID_PER_DAY = 200
SECTIONS = {**PLACES, **{ident: topic.name for ident, topic in TOPICS.items()}}
_CODE = re.compile("TV[AR][2-9A-HJ-NP-Z]{8}")


class ShopError(ProfileError):
    """Answered like the refusals about profiles."""


# What the functions of the database and the checks here refuse. The rest is 409: the request is
# fine, things stand in its way.
_STATUS = {"NOT_FOUND": 404, "QUOTE_EXPIRED": 410, "TOO_MANY_ORDERS": 429, "PAYMENT_REQUIRED": 402}
_STATUS |= {"QUESTIONS_USED_UP": 402, "VALIDATION_ERROR": 422}
_STATUS |= {"VOUCHER_UNKNOWN": 404, "VOUCHER_EXPIRED": 410, "VOUCHER_TRIES": 429}


def refusal(code: str) -> ShopError:
    return ShopError(_STATUS.get(code, 409), code)


class Product(NamedTuple):
    name: str
    summary: str
    pay: tuple[str, ...]
    version: int = 1
    per_section: bool = False
    # With per_section, for each of them.
    questions: int = 0
    tops_up: int = 0
    # A card: so many questions on each of these days, and then it is over.
    card_days: int | None = None


PRODUCTS = {
    "tron_la_so": Product(
        "Trọn lá số",
        "Mở mọi phần đọc được của một lá số, tính tiền theo số phần mở được. Mỗi phần kèm 2"
        " câu hỏi.",
        ("bank", "xu"),
        per_section=True,
        questions=2,
    ),
    "mot_phan": Product("Một phần", "Mở một cung hoặc một chuyên đề của một lá số.", ("xu",)),
    "cau_hoi": Product("10 câu hỏi", "Hỏi thêm về bất kỳ lá số nào đã lưu.", ("xu",), questions=10),
    "the_30_ngay": Product(
        "Thẻ 30 ngày",
        "Mỗi ngày hỏi 3 câu về một lá số, trong 30 ngày. Câu không hỏi trong ngày thì không dồn lại.",
        ("bank", "xu"),
        questions=90,
        card_days=30,
    ),
    "nap_nho": Product("Nạp 50 xu", "Nhận 50 xu.", ("bank",), tops_up=50),
    "nap_vua": Product("Nạp 100 xu", "Nhận 105 xu, tặng 5 xu.", ("bank",), tops_up=105),
    "nap_lon": Product("Nạp 300 xu", "Nhận 330 xu, tặng 30 xu.", ("bank",), tops_up=330),
}
# These are for one chart. The others belong to the account.
OF_A_CHART = frozenset({"tron_la_so", "mot_phan", "the_30_ngay"})


def shop_key(profile_key: str) -> str:
    """Opens what banks wrote about a transfer, and no profile. The worker that talks to the
    gateway gets this one only."""
    return hmac.new(bytes.fromhex(profile_key), b"tuvi shop v1", sha256).hexdigest()


def named(sections: Collection[str]) -> list[dict[str, str]]:
    return [{"id": ident, "name": SECTIONS[ident]} for ident in sections if ident in SECTIONS]


class Wish(NamedTuple):
    """What somebody asks a quote for."""

    product: str
    profile: UUID | None
    section: str | None
    pay: str

    @classmethod
    def of(cls, data: Mapping[str, Any], profile: UUID | None) -> Self:
        product, section, pay = data["product"], data["section"], data["pay"]
        if type(product) is not str or product not in PRODUCTS or type(pay) is not str:
            raise refusal("VALIDATION_ERROR")
        if pay not in PRODUCTS[product].pay or (profile is None) == (product in OF_A_CHART):
            raise refusal("VALIDATION_ERROR")
        known = type(section) is str and section in SECTIONS
        if (product == "mot_phan") != known or (section is not None and not known):
            raise refusal("VALIDATION_ERROR")
        return cls(product, profile, section, pay)

    def scope(self, counts: Mapping[str, Count], opened: Collection[str]) -> list[str]:
        """The sections to open. Never one the books say too little about, nor one that is open."""
        if self.section in opened:
            raise refusal("ALREADY_OPEN")
        # Tật Ách comes along with a whole chart and has no price: see _OPEN in adapters/shop.py.
        enough = [ident for ident in SECTIONS if counts[ident].enough and ident not in SILENT]
        wanted = [self.section] if self.section else enough
        found = [ident for ident in wanted if ident in enough and ident not in opened]
        if not found:
            raise refusal("ALREADY_OPEN" if enough and not self.section else "NOT_ENOUGH_EVIDENCE")
        return found


def mode_of(value: object) -> str:
    if type(value) is not str or value not in MODES:
        raise refusal("VALIDATION_ERROR")
    return value


def product_of(value: object) -> str:
    if type(value) is not str or value not in PRODUCTS:
        raise refusal("VALIDATION_ERROR")
    return value


def pay_code(value: object) -> str:
    if type(value) is not str or not _CODE.fullmatch(value):
        raise refusal("VALIDATION_ERROR")
    return value


def voucher_code(value: object) -> str:
    """As people type it: small letters and gaps do not matter."""
    code = "".join(value.split()).upper() if type(value) is str and len(value) <= 40 else ""
    if not re.fullmatch("[A-Z0-9]{6,20}", code):
        raise refusal("VALIDATION_ERROR")
    return code


def price_from(value: object, now: datetime) -> datetime | None:
    """When a new price begins. Nothing means at once."""
    if value is None:
        return None
    try:
        moment = datetime.fromisoformat(value) if type(value) is str else None
    except ValueError:
        moment = None
    if moment is None or moment.tzinfo is None or not now <= moment <= now + timedelta(days=366):
        raise refusal("VALIDATION_ERROR")
    return moment.astimezone(UTC)


class Bank(NamedTuple):
    """The account that money is sent to."""

    bin: str
    name: str
    account: str
    holder: str

    @classmethod
    def load(cls) -> Self:
        bank = cls(
            os.getenv("SHOP_BANK_BIN", ""),
            os.getenv("SHOP_BANK_NAME", ""),
            os.getenv("SHOP_ACCOUNT_NUMBER", ""),
            os.getenv("SHOP_ACCOUNT_HOLDER", ""),
        )
        if (
            not re.fullmatch("[0-9]{6}", bank.bin)
            or not re.fullmatch("[0-9A-Z]{6,19}", bank.account)
            or not all(
                text.isprintable() and 1 <= len(text) <= 80 for text in (bank.name, bank.holder)
            )
        ):
            raise ValueError("Invalid SHOP_ settings of the bank account")
        return bank
