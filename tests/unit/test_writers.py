"""FR-75. The port to a model, its prices, the simulated models, and the real ones behind a stub.

No test here reaches a real provider: that would cost money each time.
"""

import json
import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from src.adapters.writers import (
    MODELS,
    Call,
    Model,
    Provider,
    Reply,
    WriterDown,
    available,
    pairs,
    worst,
    worst_reading,
)
from src.application.reading import PROMPTS, message
from src.application.rereading import READ_TOKENS, READER_PROMPT, VERDICTS, faults, questions
from src.domain.knowledge.verify import SHAPE, verify
from tests.unit.test_reading import packs

SYSTEM = PROMPTS["cung-2"]


def call(pack: dict[str, Any], draft: str | None = None, problems: Any = ()) -> Call:
    return Call(SYSTEM, message(pack, draft, problems), 3000, 60, SHAPE)


def reading_call(pack: dict[str, Any], draft: str) -> Call:
    article = verify(draft, pack).article
    assert article is not None
    return Call(READER_PROMPT, questions(article, pack), READ_TOKENS, 60, VERDICTS)


def test_a_price_is_rounded_up_to_a_millionth_of_a_dollar() -> None:
    # 4 and 20 dollars for a million tokens.
    model = Model("thu", "Thử", False, 400, 2000, lambda: MODELS["gia-lap"].make())
    assert model.cost(1_000_000, 0) == 4_000_000
    assert model.cost(0, 1_000_000) == 20_000_000
    assert model.cost(1000, 500) == 14_000
    cheap = Model("re", "Rẻ", False, 10, 50, model.make)
    assert (cheap.cost(1, 0), cheap.cost(11, 1), cheap.cost(0, 0)) == (1, 2, 0)


def test_the_worst_case_covers_any_real_call() -> None:
    model = MODELS["gia-lap"]
    # Not the same price, so that a mix-up of the two shows.
    reader = Model("doc", "Người đọc", True, 700, 900, model.make)
    for pack in packs(10):
        asked = call(pack)
        first = worst(model, asked)
        reply = model.make().write(asked)
        assert reply.input_tokens and reply.output_tokens
        # No token is shorter than a byte.
        assert reply.input_tokens <= len((asked.system + asked.content).encode())
        assert reply.output_tokens <= asked.max_tokens
        assert model.cost(reply.input_tokens, reply.output_tokens) <= first
        again = call(pack, reply.text, verify("{}", pack).problems)
        read = worst(reader, reading_call(pack, reply.text))
        assert first + worst(model, again) + 2 * read <= worst_reading(model, reader, asked)


def test_the_worst_case_does_not_give_away_the_exact_size() -> None:
    """It is stored next to the reading, and the size of a message tells which chart it is about."""
    model = MODELS["gia-lap"]
    sizes = {len(message(pack).encode()) for pack in packs(90)}
    assert len(sizes) > 10
    assert len({worst(model, call(pack)) for pack in packs(90)}) <= 2
    assert len({worst_reading(model, model, call(pack)) for pack in packs(90)}) <= 3


def test_the_simulated_model_passes_the_check_with_every_pack() -> None:
    model, seen = MODELS["gia-lap"], 0
    for pack in packs(300, seed=33):
        reply = model.make().write(call(pack))
        verdict = verify(reply.text, pack)
        assert reply.stop == "done" and verdict.article is not None, verdict.problems
        # It says what it is, in every claim.
        assert all("giả lập" in claim["interpretation"] for claim in verdict.article["claims"])
        seen += 1
    assert seen > 40


def test_simulated_failures_fail_the_way_their_name_says() -> None:
    pack = next(packs())
    wrong = MODELS["gia-lap-sai"].make()
    first = wrong.write(call(pack)).text
    problems = verify(first, pack).problems
    assert {"absolute", "time"} <= {problem.code for problem in problems}
    assert verify(wrong.write(call(pack, first, problems)).text, pack).article is None

    learns = MODELS["gia-lap-sua"].make()
    first = learns.write(call(pack)).text
    assert verify(first, pack).article is None
    second = learns.write(call(pack, first, verify(first, pack).problems)).text
    assert verify(second, pack).article is not None

    with pytest.raises(WriterDown):
        MODELS["gia-lap-loi"].make().write(call(pack))
    assert MODELS["gia-lap-tu-choi"].make().write(call(pack)).stop == "refusal"


def test_a_simulated_model_reads_what_it_is_given() -> None:
    pack = next(item for item in packs(200) if len(item["statements"]) > 4)
    draft = MODELS["gia-lap"].make().write(call(pack)).text
    asked = reading_call(pack, draft)
    claims = len(json.loads(draft)["claims"])
    form = Draft202012Validator(VERDICTS)

    def found(ident: str) -> Any:
        reply = MODELS[ident].make().write(asked)
        assert reply.stop == "done"
        if ident != "gia-lap-sai":
            form.validate(json.loads(reply.text))
        return faults(reply.text, claims)

    assert found("gia-lap") == ()
    assert [(item.code, item.at) for item in found("gia-lap-soat")] == [
        ("reread_opposite", "claims.0")
    ]
    assert found("gia-lap-sai") is None


def test_a_real_writer_is_read_by_another_real_model_only() -> None:
    made, real = MODELS["gia-lap"], MODELS["gpt-6.2-sol"]
    assert pairs(made, made) and pairs(real, MODELS["gpt-6.3-astra"])
    for wrong in ((real, made), (made, real), (None, made), (made, None), (None, None),
                  (real, real)):  # fmt: skip
        assert not pairs(*wrong)


def test_every_model_is_only_for_trying_out() -> None:
    simulated = {name for name, model in MODELS.items() if model.simulated}
    real = {"gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra"}
    assert simulated and set(MODELS) - simulated == real
    for environment in ("local", "test"):
        assert set(available(environment)) == simulated
        # One that costs money is there only where somebody turned it on.
        assert set(available(environment, real=True)) == set(MODELS)
    # Nothing simulated, and nobody unknown in between, may ever answer a real customer.
    for environment in ("staging", "production"):
        assert available(environment) == available(environment, real=True) == {}
    json.dumps({name: model.name for name, model in MODELS.items()})


# --- Real models, behind a server of our own

KEY = "sk-thu-" + "0123456789abcdef" * 3


class Stub:
    """Answers every request with what the test put here, and keeps what it was sent."""

    def __init__(self) -> None:
        self.status = 200
        self.headers: dict[str, str] = {}
        self.body: bytes = b""
        self.wait = 0.0
        self.asked: list[tuple[str, dict[str, str], Any]] = []
        self.url = ""

    def says(self, **changes: Any) -> None:
        self.body = json.dumps(answer(**changes)).encode()


def answer(text: str = "{}", **changes: Any) -> dict[str, Any]:
    return {
        "status": "completed",
        "incomplete_details": None,
        "output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "content": [{"type": "output_text", "text": text}]},
        ],
        "usage": {"input_tokens": 1359, "output_tokens": 341},
    } | changes


@contextmanager
def served() -> Iterator[Stub]:
    stub = Stub()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            given = self.rfile.read(int(self.headers["Content-Length"]))
            stub.asked.append((self.path, dict(self.headers), json.loads(given)))
            self.send_response(stub.status)
            for name, value in stub.headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(stub.body)))
            self.end_headers()
            try:
                # Half now and half later, as a slow service would.
                half = len(stub.body) // 2
                self.wfile.write(stub.body[:half])
                self.wfile.flush()
                time.sleep(stub.wait)
                self.wfile.write(stub.body[half:])
            except OSError:
                pass

        def do_GET(self) -> None:
            stub.asked.append((self.path, dict(self.headers), None))
            self.send_error(404)

        def log_message(self, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    stub.url = f"http://127.0.0.1:{server.server_port}/v1"
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    try:
        yield stub
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.fixture
def provider(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Stub]:
    (tmp_path / "writer_key").write_text(KEY + "\n")
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    with served() as stub:
        monkeypatch.setenv("WRITER_URL", stub.url)
        yield stub


def ask(model: str = "gpt-6.2-sol", timeout: int = 5) -> Reply:
    asked = Call("Lời nhắc.", '{"palace":"Mệnh"}', 3000, timeout, SHAPE)
    return MODELS[model].make().write(asked)


@pytest.mark.parametrize("model", ["gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra"])
def test_a_real_model_is_asked_once_and_thriftily(provider: Stub, model: str) -> None:
    provider.says(text='{"claims":"Đủ dấu"}')
    assert ask(model) == Reply("done", '{"claims":"Đủ dấu"}', 1359, 341)
    ((path, headers, body),) = provider.asked
    assert path == "/v1/responses" and headers["Authorization"] == f"Bearer {KEY}"
    assert body == {
        "model": model,
        "input": [
            {"role": "developer", "content": "Lời nhắc."},
            {"role": "user", "content": '{"palace":"Mệnh"}'},
        ],
        # Thinking is billed like writing.
        "reasoning": {"effort": "low"},
        "max_output_tokens": 3000,
        "text": {"format": {"type": "json_schema", "name": "bai", "strict": True, "schema": SHAPE}},
        "store": False,
    }


def test_the_shape_asked_for_is_the_shape_that_is_checked() -> None:
    form = Draft202012Validator(SHAPE)
    for pack in packs(40):
        text = MODELS["gia-lap"].make().write(call(pack)).text
        assert verify(text, pack).article is not None
        form.validate(json.loads(text))
    for wrong in ({}, {"claims": [], "limitations": [], "next_question": "?", "more": 1}):
        assert not form.is_valid(wrong)


def test_how_an_answer_of_a_real_model_ended(provider: Stub) -> None:
    refused = [{"type": "message", "content": [{"type": "refusal", "refusal": "Không."}]}]
    cases: list[tuple[dict[str, Any], str]] = [
        ({"output": refused}, "refusal"),
        ({"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}}, "cut"),
        ({"status": "incomplete", "incomplete_details": {"reason": "content_filter"}}, "refusal"),
        # Half an article without a word about why is still half an article.
        ({"status": "incomplete", "incomplete_details": {"reason": None}}, "cut"),
        ({"output": []}, "schema"),
    ]
    for changes, stop in cases:
        provider.says(**changes)
        reply = ask()
        # Paid for all the same, and none of it is an article.
        assert reply == Reply(stop, "", 1359, 341), changes  # type: ignore[arg-type]


def test_what_was_written_past_the_limit_is_paid_for_and_kept(provider: Stub) -> None:
    """The service in between was seen to ignore max_output_tokens on 31/12/2026."""
    provider.says(text="{}", usage={"input_tokens": 1359, "output_tokens": 9000})
    assert ask() == Reply("done", "{}", 1359, 9000)


@pytest.mark.parametrize(
    ("status", "billed"),
    [(400, False), (401, False), (402, False), (429, False), (503, False)]
    + [(500, True), (502, True), (504, True)],
)
def test_no_answer_and_who_may_charge_for_it(provider: Stub, status: int, billed: bool) -> None:
    provider.status, provider.body = status, f'{{"error":"{KEY}"}}'.encode()
    with pytest.raises(WriterDown) as down:
        ask()
    assert down.value.billed is billed and KEY not in repr(down.value)
    # An empty account and a wrong key look the same to a reader, and not to whoever repairs it.
    assert down.value.why == f"http_{status}"
    # The caller counts attempts, so there is no second one here.
    assert len(provider.asked) == 1


@pytest.mark.parametrize(
    ("status", "error"),
    [(403, {"type": "content_policy_violation"}), (400, {"code": "content_policy_violation"})],
)
def test_words_a_filter_does_not_let_through_are_refused_and_free(
    provider: Stub, status: int, error: dict[str, str]
) -> None:
    provider.status, provider.body = status, json.dumps({"error": error}).encode()
    assert ask() == Reply("refusal", "", 0, 0)
    assert len(provider.asked) == 1
    # Any other closed door is a fault of ours or of theirs, and says nothing of the words.
    bodies: list[Any] = [
        {"error": {"type": "invalid_api_key"}},
        {"error": None},
        [],
        {"error": "x"},
    ]
    for body in bodies:
        provider.body = json.dumps(body).encode()
        with pytest.raises(WriterDown) as down:
            ask()
        assert down.value.why == f"http_{status}"


def test_a_reader_is_held_to_its_own_shape(provider: Stub) -> None:
    provider.says()
    MODELS["gpt-6.2-sol"].make().write(Call("Lời nhắc.", "{}", 1500, 5, VERDICTS))
    assert provider.asked[0][2]["text"]["format"]["schema"] == VERDICTS


def test_an_article_without_a_believable_bill_is_kept(provider: Stub) -> None:
    """It was paid for. The ledger keeps the highest price when it is told nothing of use."""
    no_usage = answer()
    del no_usage["usage"]
    bills: list[Any] = [None, [], {}, {"input_tokens": 1359}]
    for read, wrote in ((-1, 5), (0, 0), (1359, 0), (True, 5), (1.5, 5), (1359, 2**40), ("9", 5)):
        bills.append({"input_tokens": read, "output_tokens": wrote})
    for body in (no_usage, *(answer(usage=bill) for bill in bills)):
        provider.body = json.dumps(body).encode()
        assert ask() == Reply("done", "{}", None, None), body


def test_an_answer_nobody_can_read_may_have_been_charged(provider: Stub) -> None:
    wrong: list[Any] = [
        [],
        answer(status="failed"),
        answer(output=[{"type": "message", "content": [{"type": "output_text"}]}]),
    ]
    deep = b"[" * 200_000
    for body in (b"", b"<html>", deep, *(json.dumps(item).encode() for item in wrong)):
        provider.body = body
        with pytest.raises(WriterDown) as down:
            ask()
        assert (down.value.billed, down.value.why) == (True, "unreadable"), body


def test_the_key_never_follows_a_redirect(provider: Stub) -> None:
    with served() as elsewhere:
        provider.status, provider.headers = 302, {"Location": elsewhere.url + "/responses"}
        with pytest.raises(WriterDown):
            ask()
        assert elsewhere.asked == [] and len(provider.asked) == 1
    provider.headers = {"Location": "http://["}
    with pytest.raises(WriterDown) as down:
        ask()
    assert down.value.why == "http_302"


def test_a_slow_or_endless_answer_is_given_up(
    provider: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider.says()
    provider.wait = 1.6
    began = time.monotonic()
    with pytest.raises(WriterDown) as down:
        ask(timeout=1)
    assert (down.value.billed, down.value.why) == (True, "broken_off")
    assert time.monotonic() - began < 1.5
    provider.wait = 0
    monkeypatch.setattr("src.adapters.writers._LONGEST", 50)
    with pytest.raises(WriterDown) as down:
        ask()
    assert down.value.billed


@pytest.mark.parametrize(
    "drip",
    [
        b"HTTP/1.1 100 Continue\r\n\r\n",
        b"X-Slow: 1\r\n",
        b"1\r\n{\r\n",
        b"{",
    ],
    ids=["continue", "headers", "chunks", "until it closes"],
)
def test_no_part_of_an_answer_can_hold_the_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, drip: bytes
) -> None:
    """The limit is for the whole call, whichever part of the answer never ends."""
    opening = {
        b"H": b"",
        b"X": b"HTTP/1.1 200 OK\r\n",
        b"1": b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n",
        b"{": b"HTTP/1.0 200 OK\r\n\r\n",
    }[drip[:1]]
    server = socket.create_server(("127.0.0.1", 0))
    done = threading.Event()

    def feed() -> None:
        line, _ = server.accept()
        with line:
            line.recv(65_536)
            try:
                line.sendall(opening)
                while not done.wait(0.05):
                    line.sendall(drip)
            except OSError:
                pass

    feeder = Thread(target=feed)
    feeder.start()
    (tmp_path / "writer_key").write_text(KEY)
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("WRITER_URL", f"http://127.0.0.1:{server.getsockname()[1]}/v1")
    began = time.monotonic()
    try:
        with pytest.raises(WriterDown) as down:
            ask(timeout=1)
        assert (down.value.billed, down.value.why) == (True, "broken_off")
        assert time.monotonic() - began < 1.5
    finally:
        done.set()
        feeder.join()
        server.close()


def test_a_provider_that_is_not_there_costs_nothing(
    provider: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("WRITER_URL", "http://127.0.0.1:9/v1")
    with pytest.raises(WriterDown) as down:
        ask()
    assert (down.value.billed, down.value.why) == (False, "no_connection")


def test_a_provider_is_reached_safely_or_not_at_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    good = "https://api.example.test/v1"

    def load(url: str, key: bytes | None) -> Callable[[], Provider]:
        monkeypatch.setenv("WRITER_URL", url)
        (tmp_path / "writer_key").unlink(missing_ok=True)
        if key is not None:
            (tmp_path / "writer_key").write_bytes(key)
        return Provider.load

    found = load(good, KEY.encode() + b"\n")()
    assert (found.url, found.key) == (good, KEY) and KEY not in repr(found)
    for url in ("", "http://api.example.test/v1", good + "/", good + "?a=b", "https://a@b.test/v1"):
        with pytest.raises(ValueError, match="WRITER_URL"):
            load(url, KEY.encode())()
    for key in (None, b"", b"short", KEY.encode() + b"\nmore", "khóa".encode() * 9):
        with pytest.raises(ValueError, match="writer_key") as error:
            load(good, key)()
        assert KEY not in str(error.value)
