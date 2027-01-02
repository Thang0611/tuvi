"""One report: what goes into it, what it is called and when it is the same one again.

The API freezes here everything code prints. Articles are not in it: a finished one never changes,
so the report only names them. The worker puts both together and never opens a profile.
"""

import hmac
import json
from collections.abc import Collection, Mapping
from datetime import date
from hashlib import sha256
from typing import Any, Literal, NamedTuple, TypedDict

from src.application.profiles import ProfileError
from src.application.reading import SILENT, Count
from src.application.shop import SECTIONS

# What a report looks like and how its parts follow each other. A report keeps the one it began
# with, so a template that has made a file is never changed, only followed by another. TEMPLATE is
# the one that is made when nobody names another; FIRST made the reports before it.
TEMPLATE, FIRST = "bao-cao-2", "bao-cao-1"
# The product that reports come along with.
PRODUCT = "tron_la_so"
LATE_SECONDS = 1800
REPORTS_PER_DAY = 20
RESENDS_PER_DAY = 3
# Bytes. Encryption keeps the length, and an exact one would tell one birth from another.
_BLOCK = 65_536

Kind = Literal["article", "thin", "silent", "closed"]
# The rest is 409: the request is fine, things stand in its way.
_STATUS = {"YEAR_OUT_OF_RANGE": 422, "TOO_MANY_REPORTS": 429, "TOO_MANY_MAILS": 429}
_STATUS |= {"NOT_FOUND": 404, "CONSENT_REQUIRED": 403, "PAYMENT_REQUIRED": 402}


class ReportError(ProfileError):
    """Answered like the refusals about profiles."""

    def __init__(self, code: str) -> None:
        super().__init__(_STATUS.get(code, 409), code)


class Section(TypedDict):
    id: str
    name: str
    kind: Kind


class Content(NamedTuple):
    """What was frozen. Everything in it was made by code, or typed by the owner (name)."""

    template: str
    # The day in Vietnam it was asked for. Not part of what makes two reports the same.
    made_on: str
    name: str
    # As in Profile.values: what was typed, and the solar date it means.
    birth: Mapping[str, Any]
    birth_date: str
    # A snapshot as the engine made it, with its chart_version_id.
    chart: Mapping[str, Any]
    # for_year(chart, year): facts of the viewing year, without any reading of them.
    period: Mapping[str, Any]
    # overview(...): statements of the books next to the facts they rest on.
    overview: Mapping[str, Any]
    # All of SECTIONS in their order.
    sections: list[Section]
    # bat_tu(...) of the saved birth, for a template that shows it.
    bat_tu: Mapping[str, Any] | None = None
    # chart_map(chart): the points of the twelve palaces, for a template that tells them.
    map: Mapping[str, Any] | None = None

    def _frozen(self) -> dict[str, Any]:
        """Without what a template does not use, so that its reports keep their bytes and marks."""
        unused = {name for name in ("bat_tu", "map") if getattr(self, name) is None}
        return {name: value for name, value in self._asdict().items() if name not in unused}

    def sealed(self) -> str:
        whole = json.dumps(self._frozen(), ensure_ascii=False)
        return whole + " " * (-len(whole.encode()) % _BLOCK)

    @classmethod
    def opened(cls, text: str) -> Content:
        return cls(**json.loads(text))

    def mark(self, key: str) -> str:
        """The same words, chart, year and sections. There are only so many births to try, so it
        takes the key."""
        same = self._frozen() | {"made_on": ""}
        whole = json.dumps(same, ensure_ascii=False, sort_keys=True)
        return hmac.new(bytes.fromhex(key), whole.encode(), sha256).hexdigest()

    def articles(self) -> list[str]:
        return [one["id"] for one in self.sections if one["kind"] == "article"]


def report_key(profile_key: str) -> str:
    """Opens what was frozen and the files. The worker of reports gets this one and the key of
    readings, never the one of profiles."""
    return _derived(profile_key, b"tuvi reports v1")


def mail_key(profile_key: str) -> str:
    """Opens the address of a mail that waits, and nothing else."""
    return _derived(profile_key, b"tuvi mail v1")


def _derived(profile_key: str, label: bytes) -> str:
    return hmac.new(bytes.fromhex(profile_key), label, sha256).hexdigest()


def contents(
    counts: Mapping[str, Count], opened: Collection[str], written: Collection[str]
) -> list[Section]:
    """Every section there is, and why one has no article. written: those that have one already."""

    def kind(ident: str) -> Kind:
        if ident in opened and ident in written:
            return "article"
        # Nobody pays for this one, so a report takes its essay along and never orders one.
        if ident in SILENT:
            return "silent"
        if not counts[ident].enough:
            return "thin"
        return "article" if ident in opened else "closed"

    return [{"id": ident, "name": name, "kind": kind(ident)} for ident, name in SECTIONS.items()]


def year_asked(value: object) -> int | None:
    return value if type(value) is int and 1900 <= value <= 2100 else None


def filename(code: str) -> str:
    """Says nothing about whose it is."""
    return f"bao-cao-{code}.pdf"


def content(
    values: Mapping[str, Any],
    period: Mapping[str, Any],
    overview: Mapping[str, Any],
    sections: list[Section],
    today: date,
    template: str = TEMPLATE,
    bat_tu: Mapping[str, Any] | None = None,
    map: Mapping[str, Any] | None = None,
) -> Content:
    """values: of a saved profile that has a chart."""
    return Content(
        template,
        today.isoformat(),
        values["name"],
        values["birth"],
        values["birth_date"],
        values["chart"],
        period,
        overview,
        sections,
        bat_tu,
        map,
    )
