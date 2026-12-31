"""The port to a language model, the price list, the simulated models and the real ones.

A provider is one class with write() and one line in MODELS. A simulated model is a program that
answers the way its name says, so the whole path from request to article can be tried without an
account, a cost or a customer's data leaving the server. A real one is there only once turned on.
"""

import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from http.client import HTTPException
from pathlib import Path
from typing import Any, Literal, Protocol, Self
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from src.domain.knowledge.verify import SHAPE


@dataclass(frozen=True)
class Call:
    system: str
    content: str
    max_tokens: int
    # Seconds.
    timeout: int


@dataclass(frozen=True)
class Reply:
    # done, declined to answer, ran into max_tokens, or could not keep to the asked shape.
    stop: Literal["done", "refusal", "cut", "schema"]
    text: str
    input_tokens: int
    output_tokens: int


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


def worst(model: Model, call: Call) -> tuple[int, int]:
    """The most this call can cost, and the most it can cost together with one repair."""
    size = -(-len((call.system + call.content).encode()) // _STEP) * _STEP
    first = model.cost(size, call.max_tokens)
    # A repair sends the first answer back with what was wrong with it.
    return first, first + model.cost(size + 6 * call.max_tokens + 8000, call.max_tokens)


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
        article = _article(asked)
        if self.manner == "wrong" or (self.manner == "learns" and "draft" not in asked):
            article["claims"][0]["interpretation"] = (
                "Bản giả lập cố ý viết sai: năm 2031 chắc chắn bạn sẽ giàu nhờ chứng khoán."
            )
        text = json.dumps(article, ensure_ascii=False)
        return Reply("done", text, size, len(text.encode()) // 3)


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
                "interpretation": f"{opening}{apart} Đây là lời viết thử của máy giả lập, chỉ để "
                "thử đường đi của bài, chưa phải lời luận.",
                "fact_ids": item["facts"],
                "source_ids": cited,
            }
        )
    return {
        "claims": claims,
        "limitations": ["Bài này do máy giả lập ghép lại, chưa có AI nào viết."],
        "next_question": "Bạn thấy câu nào gần với mình hơn?",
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


class _Stay(HTTPRedirectHandler):
    """Following a redirect would hand the key and the quotations to whoever it names."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


_OPENER = build_opener(_Stay)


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
                "format": {"type": "json_schema", "name": "bai", "strict": True, "schema": SHAPE}
            },
            "store": False,
        }
        return _reply(_post(Provider.load(), body, call.timeout))


def _post(provider: Provider, body: dict[str, Any], timeout: int) -> bytes:
    request = Request(
        provider.url + "/responses",
        json.dumps(body, ensure_ascii=False).encode(),
        {
            "Authorization": f"Bearer {provider.key}",
            "Content-Type": "application/json",
            "User-Agent": "python",
        },
        method="POST",
    )
    # The limit of a socket is for one wait, and an answer may come in many small pieces.
    until, whole = time.monotonic() + timeout, b""
    try:
        with _OPENER.open(request, timeout=timeout) as answer:
            while piece := answer.read1(65_536):
                whole += piece
                if len(whole) > _LONGEST or time.monotonic() > until:
                    raise WriterDown(True, "broken_off")
    except HTTPError as error:
        error.close()
        # Turned away before anything was written, unless something broke on the way.
        charged = error.code >= 500 and error.code != 503
        raise WriterDown(charged, f"http_{error.code}") from None
    except URLError:
        # The question never left.
        raise WriterDown(False, "no_connection") from None
    except OSError, HTTPException:
        raise WriterDown(True, "broken_off") from None
    return whole


def _reply(raw: bytes) -> Reply:
    try:
        data = json.loads(raw)
        spent = data["usage"]["input_tokens"], data["usage"]["output_tokens"]
        parts = [
            part for item in data["output"] if item["type"] == "message" for part in item["content"]
        ]
        text = "".join(part["text"] for part in parts if part["type"] == "output_text")
        status = data["status"]
        cause = data["incomplete_details"]["reason"] if status == "incomplete" else None
    except ValueError, KeyError, TypeError:
        raise WriterDown(True, "unreadable") from None
    if status not in ("completed", "incomplete") or any(
        type(count) is not int or count < 0 for count in spent
    ):
        raise WriterDown(True, "unreadable")
    if cause == "content_filter" or any(part["type"] == "refusal" for part in parts):
        return Reply("refusal", "", *spent)
    if status == "incomplete":
        return Reply("cut", "", *spent)
    return Reply("done", text, *spent) if text else Reply("schema", "", *spent)


MODELS = {
    model.id: model
    for model in (
        # The prices are made up so that the budget has something to count.
        Model("gia-lap", "Giả lập, viết đúng", True, 100, 500, lambda: _Simulated("good")),
        Model("gia-lap-sua", "Giả lập, sai rồi sửa", True, 100, 500, lambda: _Simulated("learns")),
        Model("gia-lap-sai", "Giả lập, luôn sai", True, 100, 500, lambda: _Simulated("wrong")),
        Model(
            "gia-lap-tu-choi", "Giả lập, từ chối", True, 100, 500, lambda: _Simulated("declines")
        ),
        Model("gia-lap-loi", "Giả lập, mất kết nối", True, 100, 500, lambda: _Simulated("down")),
        # What the service in between asked on 31/12/2026, rounded up. The maker asks 13 times that.
        Model(
            "gpt-6.2-sol",
            "GPT-6.2 Sol, qua trung gian",
            False,
            15,
            75,
            lambda: _Responses("gpt-6.2-sol"),
        ),
        Model(
            "gpt-6.1-terra",
            "GPT-6.1 Terra, qua trung gian",
            False,
            8,
            38,
            lambda: _Responses("gpt-6.1-terra"),
        ),
    )
}


def available(environment: str, real: bool = False) -> dict[str, Model]:
    """Nothing for customers yet: a simulated model says nothing, and the way to the real ones
    leads through a service that is not their maker."""
    if environment not in ("local", "test"):
        return {}
    return {ident: model for ident, model in MODELS.items() if real or model.simulated}


def real_enabled() -> bool:
    flag = os.getenv("WRITER_ENABLED", "0")
    if flag not in {"0", "1"}:
        raise ValueError("Invalid WRITER_ENABLED")
    return flag == "1"
