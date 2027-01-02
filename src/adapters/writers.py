"""The port to a language model, the price list, the simulated models and the real ones.

A provider is one class with write() and one line in MODELS. A simulated model is a program that
answers the way its name says, so the whole path from request to article can be tried without an
account, a cost or a customer's data leaving the server. A real one is there only once turned on.
"""

import json
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path
from socket import SHUT_RDWR
from threading import Event, Timer
from typing import Any, Literal, Protocol, Self
from urllib.parse import urlsplit

from src.application.reading import PLACES
from src.application.rereading import READ_TOKENS, READERS
from src.application.topics import TOPICS


@dataclass(frozen=True)
class Call:
    system: str
    content: str
    max_tokens: int
    # Seconds.
    timeout: int
    # JSON Schema of the answer, for a provider that can hold a model to one.
    shape: Mapping[str, Any] = field(repr=False)


@dataclass(frozen=True)
class Reply:
    # done, declined to answer, ran into max_tokens, or could not keep to the asked shape.
    stop: Literal["done", "refusal", "cut", "schema"]
    text: str
    # None when the provider did not say, or said something that cannot be.
    input_tokens: int | None
    output_tokens: int | None


class WriterDown(Exception):
    """No answer, worth another attempt. billed: the provider may charge for it all the same.

    why goes into the log, so it is one of our own words and never what the provider said.
    """

    def __init__(self, billed: bool = False, why: str = "down") -> None:
        super().__init__("The model did not answer")
        self.billed = billed
        self.why = why


class Writer(Protocol):
    def write(self, call: Call) -> Reply:
        """One answer, or WriterDown. Never tries again by itself: the caller counts attempts."""


@dataclass(frozen=True)
class Model:
    id: str
    name: str
    simulated: bool
    # US cents for a million tokens.
    input_cents: int
    output_cents: int
    make: Callable[[], Writer]

    def cost(self, input_tokens: int, output_tokens: int) -> int:
        """Millionths of a dollar, rounded up."""
        return -(-(input_tokens * self.input_cents + output_tokens * self.output_cents) // 100)


# What was sent, in steps of this many bytes. The money put aside is stored in clear, and an exact
# size would tell which quotations were chosen, so whose birth they fit.
_STEP = 4096


def _size(text: str) -> int:
    return -(-len(text.encode()) // _STEP) * _STEP


def worst(model: Model, call: Call) -> int:
    """The most this call can cost. No token is shorter than a byte."""
    return model.cost(_size(call.system + call.content), call.max_tokens)


def worst_reading(writer: Model, reader: Model, call: Call) -> int:
    """The most a reading can cost: this call, one repair, and both articles read again."""
    size, article = _size(call.system + call.content), 6 * call.max_tokens
    # A repair sends the first answer back with what was wrong with it.
    repair = writer.cost(size + article + 8000, call.max_tokens)
    # A reader gets the article and what it was written from.
    told = max((one.prompt for one in READERS), key=len)
    reread = reader.cost(_size(told + call.content) + article, READ_TOKENS)
    return worst(writer, call) + repair + 2 * reread


def pairs(writer: Model | None, reader: Model | None) -> bool:
    """Whether one may read what the other wrote. A program that simulates a reader finds nothing,
    so it never stands between a real writer and a customer. No real model judges itself."""
    if writer is None or reader is None or writer.simulated != reader.simulated:
        return False
    return writer.simulated or writer.id != reader.id


# --- Simulated models


class _Simulated:
    """Answers from what it was sent, like a real model. It has no other way to know the chart."""

    def __init__(self, manner: str) -> None:
        self.manner = manner

    def write(self, call: Call) -> Reply:
        if self.manner == "down":
            raise WriterDown
        size = len((call.system + call.content).encode()) // 3
        if self.manner == "declines":
            return Reply("refusal", "", size, 0)
        asked = json.loads(call.content)
        if "items" in asked:
            text = self._checks(asked["items"], asked.get("doubts", []))
            return Reply("done", text, size, len(text.encode()) // 3)
        if "asks" in asked and "thời tiết" in asked["asks"]:
            text = json.dumps({"outside": "ngoai"})
            return Reply("done", text, size, len(text) // 3)
        if "points" in asked:
            essay = self._essay(asked)
            if "asks" in asked:
                essay = {"outside": "khong"} | essay | {"sections": essay["sections"][:2]}
            text = json.dumps(essay, ensure_ascii=False)
            return Reply("done", text, size, len(text.encode()) // 3)
        outside = "ngoai" if "thời tiết" in asked.get("question", "") else "khong"
        if "statements" not in asked:
            text = json.dumps({"outside": outside, "about": _named(asked)})
            return Reply("done", text, size, len(text) // 3)
        if outside != "khong":
            text = json.dumps({"outside": outside})
            return Reply("done", text, size, len(text) // 3)
        article = _article(asked)
        if self.manner == "wrong" or (self.manner == "learns" and "draft" not in asked):
            article["claims"][0]["interpretation"] = (
                "Bản giả lập cố ý viết sai: năm 2031 chắc chắn bạn sẽ giàu nhờ chứng khoán."
            )
        if "question" in asked:
            article = {"outside": "khong"} | article
        text = json.dumps(article, ensure_ascii=False)
        return Reply("done", text, size, len(text.encode()) // 3)

    def _essay(self, asked: dict[str, Any]) -> dict[str, Any]:
        essay = _essay(asked)
        if self.manner == "wrong" or (self.manner == "learns" and "draft" not in asked):
            essay["sections"][0]["paragraphs"][0] = (
                "Bản giả lập cố ý viết sai: năm 2031 chắc chắn bạn sẽ giàu nhờ chứng khoán, và điều "
                "này có trong mọi cuốn sách viết về Tử Vi."
            )
        return essay

    def _checks(self, items: list[dict[str, Any]], doubts: list[dict[str, Any]]) -> str:
        """What a second reader says. Only the strict one finds a fault, in the first claim."""
        if self.manner == "wrong":
            return "Bản giả lập cố ý trả lời sai khuôn."
        checks = [
            {"n": item["n"], "why": "chữ này ngược ý sách", "fault": "nguoc"}
            if self.manner == "strict" and item["n"] == 1
            else {"n": item["n"], "why": "", "fault": "khong"}
            for item in items
        ]
        weighed = [{"k": item["k"], "broken": self.manner == "strict"} for item in doubts]
        return json.dumps({"checks": checks, "doubts": weighed}, ensure_ascii=False)


def _named(asked: dict[str, Any]) -> str:
    """The subject a question calls by its name, or that of the last question."""
    said = asked["question"].casefold()
    names = {ident: topic.name for ident, topic in TOPICS.items()} | PLACES
    named = [ident for ident, name in names.items() if name.casefold() in said]
    before: list[str] = [turn["about"] for turn in asked.get("earlier", ()) if "about" in turn]
    return next(iter(named or before[-1:]), "menh")


def _article(asked: dict[str, Any]) -> dict[str, Any]:
    """Quotes up to three statements, those about this person first, and claims nothing itself."""
    statements = {item["id"]: item for item in asked["statements"]}
    claims: list[dict[str, Any]] = []
    used: set[str] = set()
    for item in sorted(
        statements.values(), key=lambda item: (item["layer"] != "rieng", item["general"])
    ):
        cited = [item["id"], *item["opposed"]]
        if used.intersection(cited) or len(claims) == 3:
            continue
        used.update(cited)
        quotes = [_excerpt(statements[ident]["quote"]) for ident in cited]
        opening = f"Sách viết {' và '.join(quotes)}." if all(quotes) else "Câu sách nằm ở dưới."
        apart = " Sách có hai ý khác nhau ở điểm này." if item["opposed"] else ""
        claims.append(
            {
                "title": "Lời viết thử của máy giả lập",
                "interpretation": f"{opening}{apart} Đây là lời viết thử của máy giả lập, chỉ để "
                "thử đường đi của bài, chưa phải lời luận.",
                "insight": "Chỗ này dành cho điều AI suy ra khi đặt các câu sách cạnh nhau.",
                "advice": "Chỗ này dành cho một việc bạn có thể làm.",
                "source_ids": cited,
            }
        )
    first = list(statements)[:2]
    # Both sides of a disagreement, or neither.
    both = dict.fromkeys(x for ident in first for x in (ident, *statements[ident]["opposed"]))
    return {
        "claims": claims,
        "summary": {
            "text": "Chỗ này dành cho lời tóm lại của cả bài. Máy giả lập chỉ thử đường đi, "
            "nên bạn có thể bỏ qua.",
            "source_ids": list(both),
        },
        "limitations": ["Bài này do máy giả lập ghép lại, chưa có AI nào viết."],
        "next_question": "Bạn thấy câu nào gần với mình hơn?",
    }


def _essay(asked: dict[str, Any]) -> dict[str, Any]:
    """Strings the given points together, in the shape and about the length of an essay."""
    points: list[dict[str, Any]] = asked["points"]
    # The main points first, two to a section, so that none of them is left out.
    points = sorted(points, key=lambda point: not point["main"])[:6]
    sections = []
    for at in range(0, len(points), 2):
        both = points[at : at + 2]
        paragraphs = [
            " ".join(
                [
                    point["judgment"],
                    f"Trên lá số: {'; '.join(point['facts'])}.",
                    point.get("why", ""),
                    point.get("when", ""),
                    "Lời này do máy giả lập ghép lại để thử đường đi của bài.",
                ]
            )
            for point in both
        ]
        sections.append(
            {
                "title": both[0]["title"],
                "paragraphs": [" ".join(text.split()) for text in paragraphs],
                "point_ids": [point["id"] for point in both],
                "note_ids": [note["id"] for note in asked.get("notes", ())[at : at + 1]],
            }
        )
    return {
        "summary": f"{points[0]['judgment']} Chỗ này dành cho nhận định trung tâm của cả bài. Máy giả "
        "lập chỉ thử đường đi, nên bạn có thể bỏ qua.",
        "sections": sections,
        "follow_ups": ["Tôi nên bắt đầu từ việc nào?", "Chỗ vướng này khi nào thì nhẹ đi?"],
    }


def _excerpt(quote: str) -> str:
    """The opening words in quotation marks. Too few of them would not count as a quotation."""
    words = quote.split()
    plain = re.fullmatch(r"[\w\s.,;:()/–-]+", quote) is not None
    if len(words) < 6 or not plain:
        return ""
    return f"“{' '.join(words[:14]).rstrip(' .,;:(')}”"


# --- Real models, reached through the Responses API

# Bytes. An article is a few thousand, and nobody else decides how much memory is used here.
_LONGEST = 2_000_000


@dataclass(frozen=True)
class Provider:
    """Where the calls go and what pays for them. Neither is written down in the repository."""

    url: str
    key: str = field(repr=False)

    @classmethod
    def load(cls) -> Self:
        url = os.getenv("WRITER_URL", "")
        # In clear only within this machine, for tests.
        if not re.fullmatch(
            r"(https://[a-z0-9.-]+(:\d+)?|http://127\.0\.0\.1:\d+)(/[\w.-]+)*", url
        ):
            raise ValueError("Invalid WRITER_URL")
        try:
            raw = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / "writer_key").read_bytes()
        except OSError:
            raise ValueError("Missing secret: writer_key") from None
        if not re.fullmatch(rb"[!-~]{20,300}\n?", raw):
            raise ValueError("Invalid secret: writer_key")
        return cls(url, raw.decode("ascii").strip())


class _Responses:
    def __init__(self, model: str) -> None:
        self.model = model

    def write(self, call: Call) -> Reply:
        body = {
            "model": self.model,
            "input": [
                {"role": "developer", "content": call.system},
                {"role": "user", "content": call.content},
            ],
            # Thinking is billed like writing. "none" was silently turned into "medium".
            "reasoning": {"effort": "low"},
            # Seen to be ignored on the way, so the bill rests on usage and the time limit.
            "max_output_tokens": call.max_tokens,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "bai",
                    "strict": True,
                    "schema": call.shape,
                }
            },
            "store": False,
        }
        raw = _post(Provider.load(), body, call.timeout)
        # Turned away unread, for what it says. Asking again would change nothing.
        return Reply("refusal", "", 0, 0) if raw is None else _reply(raw)


# Seconds. A provider that is there says so at once.
_GREETING = 10


def _post(provider: Provider, body: dict[str, Any], timeout: int) -> bytes | None:
    """One request and nothing else. Following a redirect would hand the key and the quotations to
    whoever it names. None when a filter in front of the model will not let the words through."""
    at = urlsplit(provider.url)
    kind = HTTPSConnection if at.scheme == "https" else HTTPConnection
    line = kind(at.hostname or "", at.port, timeout=min(timeout, _GREETING))
    try:
        line.connect()
    except OSError:
        # The question never left.
        line.close()
        raise WriterDown(False, "no_connection") from None
    # Held here, because the connection lets go of it once the headers are read.
    wire, late = line.sock, Event()

    def cut() -> None:
        late.set()
        try:
            wire.shutdown(SHUT_RDWR)
        except OSError:
            pass

    # The limit of a socket is for one wait, and an answer may come in many small pieces.
    clock = Timer(timeout, cut)
    clock.daemon = True
    clock.start()
    try:
        wire.settimeout(timeout)
        line.request(
            "POST",
            at.path + "/responses",
            json.dumps(body, ensure_ascii=False).encode(),
            {
                "Authorization": f"Bearer {provider.key}",
                "Content-Type": "application/json",
                "User-Agent": "python",
            },
        )
        answer, whole = line.getresponse(), b""
        while (piece := answer.read1(65_536)) and len(whole) <= _LONGEST:
            whole += piece
    except OSError, HTTPException, ValueError:
        raise WriterDown(True, "broken_off") from None
    finally:
        clock.cancel()
        line.close()
    if late.is_set() or len(whole) > _LONGEST:
        raise WriterDown(True, "broken_off")
    if answer.status in (400, 403) and _filtered(whole):
        return None
    if answer.status != 200:
        # Turned away before anything was written, unless something broke on the way.
        charged = answer.status >= 500 and answer.status != 503
        raise WriterDown(charged, f"http_{answer.status}")
    return whole


def _filtered(raw: bytes) -> bool:
    try:
        error = json.loads(raw)["error"]
        return "content_policy_violation" in (error.get("type"), error.get("code"))
    except ValueError, KeyError, TypeError, AttributeError, RecursionError:
        return False


def _reply(raw: bytes) -> Reply:
    try:
        data = json.loads(raw)
        parts = [
            part for item in data["output"] if item["type"] == "message" for part in item["content"]
        ]
        text = "".join(part["text"] for part in parts if part["type"] == "output_text")
        status = data["status"]
        cause = data["incomplete_details"]["reason"] if status == "incomplete" else None
        declined = any(part["type"] == "refusal" for part in parts)
    except ValueError, KeyError, TypeError, RecursionError:
        raise WriterDown(True, "unreadable") from None
    if status not in ("completed", "incomplete"):
        raise WriterDown(True, "unreadable")
    spent = _spent(data.get("usage"))
    if cause == "content_filter" or declined:
        return Reply("refusal", "", *spent)
    if status == "incomplete":
        return Reply("cut", "", *spent)
    return Reply("done", text, *spent) if text else Reply("schema", "", *spent)


def _spent(usage: object) -> tuple[int, int] | tuple[None, None]:
    """The bill rests on these two numbers. A call that was answered took some of both, and an
    answer without them is still an answer that was paid for."""
    if isinstance(usage, dict):
        read, wrote = usage.get("input_tokens"), usage.get("output_tokens")
        if type(read) is int and type(wrote) is int and all(0 < n < 10**7 for n in (read, wrote)):
            return read, wrote
    return None, None


def _made(ident: str, name: str, manner: str) -> Model:
    # The prices are made up so that the budget has something to count.
    return Model(ident, name, True, 100, 500, lambda: _Simulated(manner))


def _real(ident: str, name: str, input_cents: int, output_cents: int) -> Model:
    named = f"{name}, qua trung gian"
    return Model(ident, named, False, input_cents, output_cents, lambda: _Responses(ident))


MODELS = {
    model.id: model
    for model in (
        _made("gia-lap", "Giả lập, viết đúng", "good"),
        _made("gia-lap-sua", "Giả lập, sai rồi sửa", "learns"),
        _made("gia-lap-sai", "Giả lập, luôn sai", "wrong"),
        _made("gia-lap-soat", "Giả lập, đọc lại thấy lỗi", "strict"),
        _made("gia-lap-tu-choi", "Giả lập, từ chối", "declines"),
        _made("gia-lap-loi", "Giả lập, mất kết nối", "down"),
        # What the service in between asked on 31/12/2026, rounded up.
        _real("gpt-6.3-astra", "GPT-6.3 Astra", 60, 300),
        _real("gpt-6.2-sol", "GPT-6.2 Sol", 15, 75),
        _real("gpt-6.1-terra", "GPT-6.1 Terra", 8, 38),
    )
}


def available(environment: str, real: bool = False) -> dict[str, Model]:
    """A simulated model says nothing, so customers never get one. The way to the real ones leads
    through a service that is not their maker, and the notice customers agree to says so."""
    made_up = environment in ("local", "test")
    return {
        ident: model for ident, model in MODELS.items() if (made_up if model.simulated else real)
    }


def real_enabled() -> bool:
    flag = os.getenv("WRITER_ENABLED", "0")
    if flag not in {"0", "1"}:
        raise ValueError("Invalid WRITER_ENABLED")
    return flag == "1"
