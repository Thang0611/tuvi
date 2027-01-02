"""Writes queued readings: one call to a model at a time, checked by code and then read again by a
second model before anyone sees it.

PostgreSQL is the queue. A job is leased for as long as one call may take, so a worker that dies
gives it back, and a worker that comes too late can no longer write to it. The answer of a model is
saved before it is acted on: money already spent is not spent again.
"""

import json
import os
import re
import signal
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from random import uniform
from threading import Event
from types import FrameType
from typing import Any, Self
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from apps.worker.runtime import event, run_cli
from src.adapters.writers import (
    Call,
    Model,
    Provider,
    Reply,
    WriterDown,
    available,
    pairs,
    real_enabled,
    worst,
)
from src.application.chat import SORT_TOKENS, SORTER, SORTER_PROMPT, SORTS, filed, settled
from src.application.profiles import NOTICES
from src.application.reading import LOCK, PROMPTS, message, sealed
from src.application.rereading import (
    ENOUGH,
    LEAST_LEFT,
    READ_TOKENS,
    answer_to,
    cleared,
    faults,
    parts_of,
    questions,
    reader_of,
    stamped,
    waiting,
    without,
)
from src.domain.knowledge.verify import Problem, form, verify

ATTEMPTS = 3
# Seconds a job stays leased after the longest call it can make.
_SPARE = 30
_CENT = 10_000
# What was read is billed in steps of this many tokens. The bill is stored in clear, and an exact
# number would tell which quotations were sent, so whose birth they fit.
_STEP = 500
# PostgreSQL keeps neither. An answer holding one is a wrong answer, not one to pay for again.
_UNSTORED = re.compile("[\0\ud800-\udfff]")


@dataclass(frozen=True)
class Hand:
    """What one worker needs: a connection in the worker's role, the reading key, the models."""

    db: psycopg.Connection[Any]
    key: str = field(repr=False)
    models: Mapping[str, Model]
    # Seconds before the second attempt. Each further wait is four times as long.
    pause: float = 5.0
    # Called before every call to a model. A job may take five of them.
    beat: Callable[[], None] = lambda: None
    # Whether this worker was told to stop. It then finishes the call it is in and no other.
    stopping: Callable[[], bool] = lambda: False


@dataclass(frozen=True)
class Job:
    id: UUID
    trial: bool
    question: bool
    model: str
    # None for a job queued by a build that had no second reader.
    reader: str | None
    prompt: str
    max_tokens: int
    timeout: int
    attempt: int
    answers: int
    lease: UUID
    pack: Mapping[str, Any]
    draft: str | None
    # What the reader said about this draft, once it said so in the asked form, with its stamp.
    review: str | None


class _Stop(Exception):
    """The end of this job for this worker, with the state to report."""

    def __init__(self, state: str) -> None:
        super().__init__(state)
        self.state = state


# --- Taking a job


def step(hand: Hand) -> str | None:
    """Carries the oldest waiting job as far as it will go. None when nothing is due."""
    row = _claim(hand)
    if row is None:
        return None
    lease = row["id"], row["lease_token"]
    try:
        if row["attempt"] > ATTEMPTS:
            return _finish(hand, lease, "needs_review", "unavailable")
        return _work(hand, _open(hand, row))
    except _Stop as stop:
        return stop.state
    except Exception:
        # A damaged pack, a wrong key, a slow query or a fault in an adapter. The text of the
        # error may quote private words, so only the state is reported. On a lost connection
        # this write fails too, and the job waits until its lease runs out.
        return _later(hand, lease, row["attempt"])


def _claim(hand: Hand) -> dict[str, Any] | None:
    with hand.db.transaction(), hand.db.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(f"""
            UPDATE tuvi.readings SET state='running', attempt=attempt+1, retry_at=NULL,
                lease_token=gen_random_uuid(),
                lease_until=clock_timestamp()+(timeout_seconds+{_SPARE})*interval '1 second'
            WHERE id=(SELECT id FROM tuvi.readings
                WHERE state='queued' OR (state='retry_wait' AND retry_at<=clock_timestamp())
                    OR (state IN ('running','validating') AND lease_until<clock_timestamp())
                -- Somebody is waiting in front of a question. An article may be fetched later, and
                -- one for a report goes into a file nobody looks at before all of it is there.
                ORDER BY thread_id IS NULL, batch, created_at LIMIT 1 FOR UPDATE SKIP LOCKED)
            RETURNING id, profile_id IS NULL AS trial, thread_id IS NOT NULL AS question, model,
                reader, prompt, max_tokens, timeout_seconds AS timeout, attempt, answers,
                lease_token
        """).fetchone()


def _open(hand: Hand, row: Mapping[str, Any]) -> Job:
    found = hand.db.execute(
        """
        SELECT tuvi.profile_decrypt(encrypted_pack,%(key)s),
            tuvi.profile_decrypt(encrypted_draft,%(key)s),
            tuvi.profile_decrypt(encrypted_review,%(key)s)
        FROM tuvi.readings WHERE id=%(id)s
        """,
        {"key": hand.key, "id": row["id"]},
    ).fetchone()
    if found is None:
        raise _Stop("lost")
    names = ("id", "trial", "question", "model", "reader", "prompt", "max_tokens", "timeout")
    return Job(
        **{name: row[name] for name in (*names, "attempt", "answers")},
        lease=row["lease_token"],
        pack=json.loads(found[0]),
        draft=found[1],
        review=found[2],
    )


# --- Writing and checking


def _work(hand: Hand, job: Job) -> str:
    lease, last = (job.id, job.lease), ""
    problems: tuple[Problem, ...] = ()
    if "choices" in job.pack:
        job = _sort(hand, job)
    if outside := job.pack.get("outside"):
        return _finish(hand, lease, "canceled", outside)
    while True:
        if job.draft is not None:
            verdict = verify(job.draft, job.pack)
            if verdict.outside:
                # Said in one word. What the reader sees instead of an answer is written by us.
                return _finish(hand, lease, "canceled", verdict.outside)
            article, problems, last = verdict.article, verdict.problems, "failed_check"
            if article is not None:
                job, problems = _reread(hand, job, article, verdict.doubts)
                if problems:
                    # One claim may be all there is to say to a question, and it says so itself.
                    least = LEAST_LEFT if job.answers == 2 else ENOUGH
                    least = 1 if job.question else least
                    headless = job.question and job.answers == 2
                    article = without(job.draft or "", job.pack, problems, least, headless)
            if problems:
                _note(hand, lease, problems)
            if article is not None:
                return _publish(hand, job, article)
        if job.answers == 2:
            return _finish(hand, lease, "needs_review", last or "failed_check")
        reply = _write(hand, job, problems)
        if reply.stop == "refusal":
            return _refused(hand, job)
        last = "cut" if reply.stop == "cut" else "failed_check"
        # Half an answer is no use to a repair, so the next call starts over.
        job = replace(
            job,
            answers=job.answers + 1,
            draft=reply.text if reply.stop == "done" else None,
            review=None,
        )


def _refused(hand: Hand, job: Job) -> str:
    """No model will read it. With a question that is mostly what somebody in need says plainly, and
    showing where help is to anybody else does no harm."""
    lease = job.id, job.lease
    if job.question:
        return _finish(hand, lease, "canceled", "need_help")
    return _finish(hand, lease, "needs_review", "refused")


def _sort(hand: Hand, job: Job) -> Job:
    """Finds out what a question is about and keeps the statements of that subject alone."""
    model = hand.models.get(job.model)
    if not pairs(model, hand.models.get(job.reader or "")):
        raise _Stop(_finish(hand, (job.id, job.lease), "canceled", "off"))
    asked = Call(SORTER_PROMPT, message(job.pack), SORT_TOKENS, job.timeout, SORTS)

    def left(text: str) -> str | None:
        pack = settled(job.pack, text)
        return sealed(pack) if pack else None

    reply = _ask(
        hand,
        job,
        model,
        asked,
        (SORTER, "sort"),
        """
        UPDATE tuvi.readings SET
            encrypted_pack=coalesce(tuvi.profile_encrypt(%(text)s::text,%(key)s),encrypted_pack),
            palace=coalesce(%(text)s::text::jsonb#>>'{topic,id}',
                %(text)s::text::jsonb#>>'{palace,id}')
        WHERE id=%(id)s AND lease_token=%(lease)s AND finished_at IS NULL
        """,
        left,
    )
    if reply.stop == "refusal":
        raise _Stop(_refused(hand, job))
    if reply.stop != "done":
        event("readings", f"sort_{reply.stop}")
        raise _Stop(_later(hand, (job.id, job.lease), job.attempt, "failed_check"))
    return replace(job, pack=json.loads(reply.text))


def _write(hand: Hand, job: Job, problems: Iterable[Problem]) -> Reply:
    """An article, or the repair of one. Saved with its bill, whatever it is worth."""
    model = hand.models.get(job.model)
    if not pairs(model, hand.models.get(job.reader or "")) or job.prompt not in PROMPTS:
        raise _Stop(_finish(hand, (job.id, job.lease), "canceled", "off"))
    asked = Call(PROMPTS[job.prompt], message(job.pack, job.draft, problems), job.max_tokens,
                 job.timeout, form(job.pack))  # fmt: skip
    return _ask(
        hand,
        job,
        model,
        asked,
        (job.prompt, "repair" if job.draft else "write"),
        """
        UPDATE tuvi.readings SET state='validating', answers=answers+1, encrypted_review=NULL,
            encrypted_draft=tuvi.profile_encrypt(%(text)s,%(key)s)
        WHERE id=%(id)s AND lease_token=%(lease)s AND finished_at IS NULL
        """,
    )


def _reread(
    hand: Hand, job: Job, article: Mapping[str, Any], doubts: Sequence[Problem]
) -> tuple[Job, tuple[Problem, ...]]:
    """What a second model finds wrong with an article that passed the check, doubts and all."""
    lease = job.id, job.lease
    asked, told = questions(article, job.pack, doubts), reader_of(job.pack)

    def found(review: str | None) -> tuple[Problem, ...] | None:
        answer = answer_to(review, asked, told.name)
        return None if answer is None else faults(answer, parts_of(article), doubts, told.faults)

    # An answer to other questions, left by another build, judges nothing here. Ask again.
    wrong = found(job.review)
    if wrong is None:
        model = hand.models.get(job.reader or "")
        if not pairs(hand.models.get(job.model), model):
            raise _Stop(_finish(hand, lease, "canceled", "off"))
        if doubts:
            _note(hand, lease, waiting(doubts))

        def kept(answer: str) -> str | None:
            review = stamped(answer, asked, told.name)
            return review if found(review) is not None else None

        reply = _ask(
            hand,
            job,
            model,
            Call(told.prompt, asked, READ_TOKENS, job.timeout, told.shape),
            (told.name, "reread"),
            """
            UPDATE tuvi.readings SET state='validating',
                encrypted_review=tuvi.profile_encrypt(%(text)s,%(key)s)
            WHERE id=%(id)s AND lease_token=%(lease)s AND finished_at IS NULL
            """,
            kept,
        )
        if reply.stop != "done":
            # An article nobody has read is not shown. The article is kept and the reader is
            # asked again, as often as a silent provider would be.
            event("readings", f"reread_{reply.stop}")
            # A reader that answers and never judges is no silent line: asked for again and again,
            # such an article would cost only us.
            why = "refused" if reply.stop == "refusal" else "failed_check"
            raise _Stop(_later(hand, lease, job.attempt, why))
        job = replace(job, review=reply.text)
        wrong = found(job.review)
    answer = answer_to(job.review, asked, told.name)
    assert answer is not None and wrong is not None  # kept() let no other answer through.
    if passed := cleared(answer, doubts):
        _note(hand, lease, passed)
    return job, wrong


def _ask(
    hand: Hand,
    job: Job,
    model: Model | None,
    asked: Call,
    kind: tuple[str, str],
    keep: str,
    kept: Callable[[str], str | None] = lambda text: text,
) -> Reply:
    """One call: the highest price goes on record, and then the answer together with its bill.

    kind: the prompt and the phase. keep: the statement that saves the answer. kept: what of the
    answer is saved, or None when it has not the asked form. Such a one is paid for and lost.
    """
    assert model
    if hand.stopping():
        raise _Stop(_give_back(hand, (job.id, job.lease)))
    entry = _pay(hand, job, model, kind, worst(model, asked))
    hand.beat()
    started = time.monotonic()
    try:
        reply = model.make().write(asked)
    except WriterDown as down:
        _settle(hand, entry, "error", None if down.billed else 0, started)
        event("readings", f"provider_{down.why}")
        raise _Stop(_later(hand, (job.id, job.lease), job.attempt)) from None
    reply = replace(reply, text=_UNSTORED.sub("\ufffd", reply.text))
    if reply.stop == "done":
        text = kept(reply.text)
        reply = replace(reply, stop="schema") if text is None else replace(reply, text=text)
    cost = None
    if reply.input_tokens is not None and reply.output_tokens is not None:
        reply = replace(reply, input_tokens=-(-reply.input_tokens // _STEP) * _STEP)
        cost = model.cost(reply.input_tokens or 0, reply.output_tokens or 0)
    with hand.db.transaction():
        # The reading first and then its bill, as a deletion takes them.
        saved = hand.db.execute(
            keep,
            {
                "text": reply.text if reply.stop == "done" else None,
                "key": hand.key,
                "id": job.id,
                "lease": job.lease,
            },
        ).rowcount
        _settle(hand, entry, reply.stop, cost, started, reply)
    if not saved:
        raise _Stop("lost")
    return reply


def _refusal(hand: Hand, job: Job) -> str | None:
    """Why this reading may not go on. Asked before every call and before publishing."""
    row = hand.db.execute(
        """
        SELECT (SELECT CASE WHEN %s THEN chat_enabled ELSE reading_enabled END
                FROM tuvi.ai_settings),
            tuvi.reading_allowed(%s,%s), EXISTS (SELECT FROM tuvi.kb_withdrawn(%s))
        """,
        (
            job.question,
            job.id,
            NOTICES["ai_processing"],
            [item["unit"] for item in job.pack["statements"]],
        ),
    ).fetchone()
    assert row
    enabled, allowed, withdrawn = row
    if not allowed:
        return "consent"
    if not (enabled or job.trial):
        return "off"
    return "source_revoked" if withdrawn else None


def _pay(hand: Hand, job: Job, model: Model, kind: tuple[str, str], cost: int) -> int:
    """Puts the highest price of the next call on record, or ends the job. Returns the entry."""
    with hand.db.transaction():
        hand.db.execute(LOCK)
        reason = _refusal(hand, job)
        row = hand.db.execute(
            """
            SELECT tuvi.ai_committed()-r.reserved, s.monthly_budget_cents
            FROM tuvi.readings r CROSS JOIN tuvi.ai_settings s WHERE r.id=%s
            """,
            (job.id,),
        ).fetchone()
        if row and reason is None and row[0] + cost > row[1] * _CENT:
            reason = "budget"
        if reason is None:
            held = hand.db.execute(
                f"""
                UPDATE tuvi.readings SET state='running', reserved=greatest(reserved-%s,0),
                    lease_until=clock_timestamp()+(timeout_seconds+{_SPARE})*interval '1 second'
                WHERE id=%s AND lease_token=%s AND finished_at IS NULL
                """,
                (cost, job.id, job.lease),
            ).rowcount
            if not held:
                raise _Stop("lost")
            entry = hand.db.execute(
                """
                INSERT INTO tuvi.llm_calls(reading_id,model,prompt,phase,cost)
                VALUES (%s,%s,%s,%s,%s) RETURNING id
                """,
                (job.id, model.id, *kind, cost),
            ).fetchone()
            assert entry
            return int(entry[0])
    raise _Stop(_finish(hand, (job.id, job.lease), "canceled", reason))


def _settle(
    hand: Hand,
    entry: int,
    outcome: str,
    cost: int | None,
    started: float,
    reply: Reply | None = None,
) -> None:
    """cost None keeps the highest price: nobody knows what the provider will charge."""
    hand.db.execute(
        """
        UPDATE tuvi.llm_calls SET outcome=%s, cost=coalesce(%s,cost), ms=%s, input_tokens=%s,
            output_tokens=%s WHERE id=%s
        """,
        (
            outcome,
            cost,
            round((time.monotonic() - started) * 1000),
            reply.input_tokens if reply else None,
            reply.output_tokens if reply else None,
            entry,
        ),
    )


# --- Ending a job. Every write names the lease, so a worker that was replaced changes nothing.


def _note(hand: Hand, lease: tuple[UUID, UUID], problems: Iterable[Problem]) -> None:
    """Codes only. What they are about stays in the encrypted draft."""
    codes = sorted({problem.code for problem in problems})
    hand.db.execute(
        """
        UPDATE tuvi.readings SET problems=ARRAY(SELECT DISTINCT unnest(problems||%s::text[]))
        WHERE id=%s AND lease_token=%s AND finished_at IS NULL
        """,
        (codes, *lease),
    )


def _publish(hand: Hand, job: Job, article: Mapping[str, Any]) -> str:
    with hand.db.transaction():
        # Settings, consent and books may have changed while the model was writing.
        hand.db.execute(LOCK)
        reason = _refusal(hand, job)
        if reason is None:
            done = hand.db.execute(
                """
                UPDATE tuvi.readings SET state='ready', reserved=0, finished_at=clock_timestamp(),
                    encrypted_article=tuvi.profile_encrypt(%(article)s,%(key)s),
                    encrypted_draft=CASE WHEN profile_id IS NULL THEN encrypted_draft END,
                    encrypted_review=CASE WHEN profile_id IS NULL THEN encrypted_review END
                WHERE id=%(id)s AND lease_token=%(lease)s AND finished_at IS NULL
                """,
                {
                    "article": json.dumps(article, ensure_ascii=False),
                    "key": hand.key,
                    "id": job.id,
                    "lease": job.lease,
                },
            ).rowcount
            return "ready" if done else "lost"
    return _finish(hand, (job.id, job.lease), "canceled", reason)


def _finish(hand: Hand, lease: tuple[UUID, UUID], state: str, reason: str) -> str:
    """The turn comes back by itself: only delivered and unfinished readings are counted."""
    clear, kept = filed(reason)
    done = hand.db.execute(
        """
        UPDATE tuvi.readings SET state=%s, reason=%s, reserved=0, finished_at=clock_timestamp(),
            encrypted_draft=CASE WHEN profile_id IS NULL THEN encrypted_draft
                ELSE tuvi.profile_encrypt(%s::text,%s) END,
            encrypted_review=CASE WHEN profile_id IS NULL THEN encrypted_review END
        WHERE id=%s AND lease_token=%s AND finished_at IS NULL
        """,
        (state, clear, kept, hand.key, *lease),
    ).rowcount
    return state if done else "lost"


def _later(hand: Hand, lease: tuple[UUID, UUID], attempt: int, reason: str = "unavailable") -> str:
    """Another attempt after a while. reason: how the job ends when this was the last one."""
    if attempt >= ATTEMPTS:
        return _finish(hand, lease, "needs_review", reason)
    wait = hand.pause * 4 ** (attempt - 1) * uniform(0.75, 1.25)
    done = hand.db.execute(
        """
        UPDATE tuvi.readings SET state='retry_wait',
            retry_at=clock_timestamp()+%s*interval '1 second'
        WHERE id=%s AND lease_token=%s AND finished_at IS NULL
        """,
        (wait, *lease),
    ).rowcount
    return "retry_wait" if done else "lost"


def _give_back(hand: Hand, lease: tuple[UUID, UUID]) -> str:
    """For the next worker, at once and without counting as an attempt."""
    done = hand.db.execute(
        """
        UPDATE tuvi.readings SET state='retry_wait', retry_at=clock_timestamp(),
            attempt=attempt-1 WHERE id=%s AND lease_token=%s AND finished_at IS NULL
        """,
        lease,
    ).rowcount
    return "given_back" if done else "lost"


# --- The process


@dataclass(frozen=True)
class Desk:
    environment: str
    build: str
    host: str
    password: str = field(repr=False)
    key: str = field(repr=False)
    alive: Path
    # Whether models that cost money may be called.
    real: bool = False

    @classmethod
    def load(cls) -> Self:
        environment = os.getenv("APP_ENV", "local")
        build, host = os.getenv("BUILD_SHA", ""), os.getenv("DB_HOST", "postgres")
        if (
            environment not in {"local", "test", "production"}
            or not re.fullmatch("[a-f0-9]{40}", build)
            or not re.fullmatch("[a-zA-Z0-9./_-]+", host)
        ):
            raise ValueError("Invalid reading worker configuration")
        secrets = []
        for name in ("worker", "reading_key"):
            raw = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / name).read_bytes()
            if not re.fullmatch(rb"[a-f0-9]{64}\n?", raw):
                raise ValueError(f"Invalid secret: {name}")
            secrets.append(raw.decode("ascii").strip())
        password, key = secrets
        real = real_enabled()
        if real:
            # Better no worker than one that finds out with a reader waiting.
            Provider.load()
        alive = Path(os.getenv("READING_ALIVE", ALIVE))
        return cls(environment, build, host, password, key, alive, real)


# The health check of the container looks at the age of this file.
ALIVE = "/tmp/alive"


def run(desk: Desk, stop: Event) -> None:
    while not stop.is_set():
        try:
            with psycopg.connect(
                host=desk.host,
                dbname="tuvi",
                user="tuvi_worker",
                password=desk.password,
                autocommit=True,
                connect_timeout=5,
                options="-c statement_timeout=5000",
            ) as db:
                models = available(desk.environment, desk.real)
                hand = Hand(db, desk.key, models, beat=desk.alive.touch, stopping=stop.is_set)
                while not stop.is_set():
                    desk.alive.touch()
                    state = step(hand)
                    if state:
                        event("readings", state)
                    else:
                        stop.wait(1)
        except psycopg.Error, OSError:
            event("readings", "unavailable")
            stop.wait(2)


def main() -> int:
    stop = Event()

    def shutdown(signum: int, frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    desk = Desk.load()
    event("readings", "started")
    run(desk, stop)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli("readings", main))
