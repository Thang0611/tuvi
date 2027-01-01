"""S05 validation and representation for locally stored synthetic profiles."""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from unicodedata import normalize
from uuid import UUID

# The notice a customer agrees to, by purpose. New words get a new name, and then only that purpose
# is asked for again. The words are in apps/web/lib/accounts.ts.
NOTICES = {
    "profile_storage": "fixture-s05-v1",
    "ai_processing": "fixture-s08-v1",
    "marketing": "fixture-s05-v1",
}
PAGE_SIZE = 20


class ProfileError(Exception):
    def __init__(self, status: int, code: str) -> None:
        self.status, self.code = status, code
        super().__init__(code)


def invalid() -> ProfileError:
    return ProfileError(422, "VALIDATION_ERROR")


def text_input(value: object, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise invalid()
    text = normalize("NFC", value.strip())
    if len(text) > 60 or (text and not text.isprintable()) or (not text and not allow_empty):
        raise invalid()
    return text


def group_name(value: object) -> str:
    """The customer's own word for who this is. Empty when it is in no group."""
    name = text_input(value, allow_empty=True)
    if len(name) > 30:
        raise invalid()
    return name


def profile_name(value: object) -> str:
    return text_input(value)


def consent_change(data: dict[str, Any]) -> tuple[str, bool]:
    if data.keys() != {"purpose", "granted"}:
        raise invalid()
    purpose, granted = data["purpose"], data["granted"]
    if not isinstance(purpose, str) or purpose not in NOTICES or type(granted) is not bool:
        raise invalid()
    return purpose, granted


@dataclass(frozen=True)
class Profile:
    id: UUID
    created_at: datetime
    values: dict[str, Any]
    pinned: bool = False

    def summary(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "name": self.values["name"],
            "birth_date": self.values["birth_date"],
            "created_at": self.created_at.isoformat(),
            "pinned": self.pinned,
            "group": self.values.get("group", ""),
        }

    def detail(self) -> dict[str, Any]:
        return {**self.summary(), "chart": self.values["chart"]}

    def export(self) -> dict[str, Any]:
        return {**self.detail(), "birth": self.values["birth"]}


@dataclass(frozen=True)
class History:
    query: str
    sort: str
    page: int
    group: str = ""

    @classmethod
    def make(cls, query: object, sort: object, page: object, group: object = "") -> History:
        if isinstance(page, str) and re.fullmatch(r"[1-9][0-9]{0,2}", page, re.ASCII):
            page = int(page)
        if type(page) is not int or not 1 <= page <= 999:
            raise invalid()
        if not isinstance(sort, str) or sort not in ("newest", "oldest", "name"):
            raise invalid()
        return cls(text_input(query, allow_empty=True).casefold(), sort, page, group_name(group))

    def ordered(self, rows: list[Profile]) -> list[Profile]:
        matched = [
            row
            for row in rows
            if (
                self.query in row.values["name"].casefold()
                or self.query in row.values["birth_date"]
            )
            and self.group in ("", row.values.get("group", ""))
        ]
        if self.sort == "name":
            return sorted(matched, key=lambda row: (row.values["name"].casefold(), row.id))
        return sorted(
            matched, key=lambda row: (row.created_at, row.id), reverse=self.sort == "newest"
        )

    def result(self, rows: list[Profile]) -> dict[str, Any]:
        start = (self.page - 1) * PAGE_SIZE
        end = start + PAGE_SIZE
        matched = self.ordered(rows)
        return {
            "items": [row.summary() for row in matched[start:end]],
            "page": self.page,
            "has_more": len(matched) > end,
            # Of all profiles, so that a filter never hides the way to another one.
            "groups": sorted({row.values["group"] for row in rows if row.values.get("group")}),
        }
