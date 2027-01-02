"""Reports and tickets: what may be said in one, and the code that is the only way back to it."""

import hmac
import json
from collections.abc import Mapping
from typing import Any, NamedTuple, Self
from uuid import UUID

from src.application.profiles import ProfileError

# What each kind is about. The last three concern nothing the server could look up.
KINDS = {
    "useful": "reading_id",
    "wrong_fact": "reading_id",
    "unclear": "reading_id",
    "worrying": "reading_id",
    "chart_wrong": "chart_version_id",
    "site": None,
    "privacy": None,
    "other": None,
}
FIELDS = frozenset({"kind", "message", "about", "share_excerpt", "share_birth"})
STATES = ("open", "in_progress", "answered", "closed")
MESSAGE_LENGTH = 1000
# Per guest or account, and for the whole site. A guest can always start again as somebody new,
# so the second number is the one that holds, and the edge limits every address.
TICKETS_PER_HOUR = 5
TICKETS_PER_DAY = 300
# Of those, the last ones only take reports about private data: nobody else may use them up. What
# worried a reader is never refused for a full day. It takes an account, whose own limit holds.
PLACES_FOR_PRIVACY = 50
# In the quarter of an hour that every counter of attempts runs.
LOOKUPS_PER_SENDER = 30
LOOKUPS = 600
# 32 letters and digits. 0, 1, I and O are left out because people mix them up.
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


class TicketError(ProfileError):
    """Answered like the refusals about profiles."""


def _invalid() -> TicketError:
    return TicketError(422, "VALIDATION_ERROR")


def written(value: object) -> str:
    """Text a person typed. Lines are kept, control characters are refused."""
    if type(value) is not str or not value.replace("\n", "").isprintable():
        raise _invalid()
    if len(text := value.strip()) > MESSAGE_LENGTH:
        raise _invalid()
    return text


class Report(NamedTuple):
    kind: str
    message: str
    about: UUID | None
    share: bool

    @classmethod
    def of(cls, data: Mapping[str, Any]) -> Self:
        if data.keys() != FIELDS:
            raise _invalid()
        kind, about, message = data["kind"], data["about"], written(data["message"])
        shares = {"reading_id": data["share_excerpt"], "chart_version_id": data["share_birth"]}
        if type(kind) is not str or kind not in KINDS or not (message or kind == "useful"):
            raise _invalid()
        if any(type(share) is not bool for share in shares.values()):
            raise _invalid()
        name = KINDS[kind]
        share = shares.pop(name) if name else False
        # What cannot go with this kind may not be ticked either.
        if any(shares.values()):
            raise _invalid()
        if name is None:
            if about is not None:
                raise _invalid()
            return cls(kind, message, None, False)
        if type(about) is not dict or about.keys() != {name} or type(about[name]) is not str:
            raise _invalid()
        try:
            ident = UUID(about[name])
        except ValueError:
            raise _invalid() from None
        if str(ident) != about[name]:
            raise _invalid()
        return cls(kind, message, ident, share)

    def mark(self, key: str) -> bytes:
        """Tells whether a repeated request still says the same, without keeping what it said."""
        said = [self.kind, self.message, str(self.about), self.share]
        return keyed(key, "report", json.dumps(said))

    def code(self, key: str, request: UUID) -> str:
        """Thanks without words have one code for each article, so a second press finds the first.
        Only the owner of an article can thank for it, so the article stands for the sender too."""
        if self.kind == "useful" and not self.message:
            request = UUID(bytes=keyed(key, "thanks", str(self.about))[:16])
        return code_for(key, request)


def answered(state: object, answer: object) -> str | None:
    """What staff wrote back, checked together with the state it comes with. None says nothing new."""
    if state not in STATES:
        raise _invalid()
    if answer is None:
        return None
    if not (text := written(answer)):
        raise _invalid()
    return text


def keyed(key: str, purpose: str, value: str) -> bytes:
    return hmac.digest(bytes.fromhex(key), f"tuvi ticket {purpose} v1 {value}".encode(), "sha256")


def code_for(key: str, request: UUID) -> str:
    """Drawn from the request, so sending it again gives the same code though none is stored."""
    return "".join(ALPHABET[byte % 32] for byte in keyed(key, "code", str(request))[:16])


def code_hash(key: str, typed: object) -> bytes:
    """Whatever was typed gets a mark, so a wrong code and an impossible one look the same."""
    if type(typed) is not str:
        raise _invalid()
    kept = "".join(typed.replace("-", " ").split()).upper()
    return keyed(key, "lookup", kept.encode("utf-8", "replace").hex())


def code_start(code: str) -> str:
    """The part staff see, to tell one ticket from another."""
    return code[:4]


def shown(code: str) -> str:
    return "-".join(code[i : i + 4] for i in range(0, len(code), 4))


def excerpt(article: Mapping[str, Any]) -> str:
    """The article in the words and the order of the page, without what it rests on."""
    if article["version"] == 2:
        parts = ["\n".join([one["title"], *one["paragraphs"]]) for one in article["sections"]]
        after = [*([article["limits"]] if article["limits"] else []), *article["follow_ups"]]
        return "\n\n".join([article["summary"], *parts, *after])

    def claim(item: Mapping[str, str]) -> str:
        said = " ".join(filter(None, (item["interpretation"], item["insight"])))
        return "\n".join(filter(None, (item["title"], said, item["advice"])))

    summary = article["summary"]
    return "\n\n".join(
        [
            *([summary["text"]] if summary else []),
            *(claim(item) for item in article["claims"]),
            *article["limitations"],
            article["next_question"],
        ]
    )
