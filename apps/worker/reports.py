"""Builds reports: waits for the articles of a chart, typesets them together with what was frozen,
and says that the file is there once it was read back.

It calls no model and moves no money. The articles are written by the worker of readings, and an
article that is there is never asked for again, so a report goes on where it stood. PostgreSQL is
the queue. Building is leased, so a worker that dies gives the report back, and one that comes too
late can no longer write to it.
"""

import json
import os
import re
import signal
import time
from base64 import b64decode, b64encode
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from threading import Event
from types import FrameType
from typing import Any, Self
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from apps.worker.runtime import event, run_cli
from src.adapters.typeset import File, Unfit, typeset
from src.application.profiles import NOTICES
from src.application.reading import LOCK
from src.application.report import Content
from src.application.report_book import printed
from src.application.report_pages import Misfit, Written, quoted
from src.application.report_templates import TEMPLATES

# How often an article may fail for what it says, in a day and over all reports of a chart, because
# each of them is paid for by us. And how often it is asked for in all.
FAULTS, TRIES = 2, 8
# Minutes before the next try, when it was no fault of the article. One for each try but the last.
WAITS = (1, 2, 4, 8, 15, 30, 60)
ATTEMPTS = 3
# Seconds. A build takes one or two.
LEASE = 120
# Seconds until the next look: while an article is being written, and at the latest.
SOON, LATEST = 3, 60
# Seconds between two rounds of housekeeping.
TIDY = 600
_BLAMED = ("failed_check", "refused", "cut")
# Encryption keeps the length, and the number of quotations would tell something of a birth.
_BLOCK = 4096
_DUE = """
    (state='writing' AND next_at<=clock_timestamp())
    OR (state='building' AND lease_until<clock_timestamp())
"""


@dataclass(frozen=True)
class Hand:
    """What one worker needs: a connection in the worker's role and the two keys."""

    db: psycopg.Connection[Any]
    # Opens what was frozen, and the files.
    key: str = field(repr=False)
    # Opens articles and what they were written from.
    reading_key: str = field(repr=False)
    # Seconds before a failed build is tried again. The second wait is twice as long.
    pause: float = 10.0


@dataclass(frozen=True)
class Job:
    id: UUID
    attempt: int
    lease: UUID | None


# --- Taking a report


def step(hand: Hand) -> str | None:
    """Carries the report that waited longest as far as it will go. None when nothing is due."""
    # Most looks find nothing, and need not hold up those who promise money.
    if hand.db.execute(f"SELECT FROM tuvi.reports WHERE {_DUE} LIMIT 1").fetchone() is None:
        return None
    with hand.db.transaction(), hand.db.cursor(row_factory=dict_row) as cursor:
        # In the order of tuvi.report_again: this lock first, then the report.
        cursor.execute(LOCK)
        row = cursor.execute(f"""
            SELECT id, state, attempt, lease_token FROM tuvi.reports WHERE {_DUE}
            ORDER BY coalesce(lease_until, next_at) LIMIT 1 FOR UPDATE SKIP LOCKED
        """).fetchone()
        if row is None:
            return None
        job = Job(row["id"], row["attempt"], row["lease_token"])
        if why := _refusal(hand, job):
            return _stop(hand, job, why)
        if row["state"] == "writing" and (said := _gather(hand, job)):
            return said
        if job.attempt >= ATTEMPTS:
            return _fail(hand, job, "build")
        job = _begin(hand, job)
    try:
        return _store(hand, job, *_make(hand, job))
    except (Unfit, Misfit) as fault:
        # A word of ours for the check that failed.
        event("reports", f"unfit_{fault}")
        return _later(hand, job)
    except Exception:
        # A wrong key, a slow query, a template that is not there. The text of the error may quote
        # private words. On a lost connection this write fails too, and the lease runs out.
        return _later(hand, job)


def _refusal(hand: Hand, job: Job) -> str | None:
    """Why this report may not be built or handed over. Asked before building and before ready."""
    row = hand.db.execute(
        "SELECT tuvi.report_allowed(%s,%s)", (job.id, NOTICES["ai_processing"])
    ).fetchone()
    assert row
    why: str | None = row[0]
    return why


def _gather(hand: Hand, job: Job) -> str | None:
    """Looks at every article. None when all are there, else what this look came to."""
    with hand.db.cursor(row_factory=dict_row) as cursor:
        parts = cursor.execute(
            """
            SELECT t.section, t.tries, r.state, r.reason, r.finished_at IS NULL AS active,
                extract(epoch FROM clock_timestamp()-r.finished_at)::float AS ago,
                (SELECT count(*) FROM tuvi.readings f
                    WHERE f.profile_id=r.profile_id AND f.thread_id IS NULL
                        AND f.palace=r.palace AND f.reason=ANY(%s)
                        AND f.finished_at>=least(b.began_at,
                            clock_timestamp()-interval '24 hours')) AS faults
            FROM tuvi.report_parts t JOIN tuvi.readings r ON r.id=t.reading_id
            JOIN tuvi.reports b ON b.id=t.report_id
            WHERE t.report_id=%s ORDER BY t.place
            """,
            ([*_BLAMED], job.id),
        ).fetchall()
    asked, lost = 0, False
    waits: list[float] = []
    for part in parts:
        if part["state"] == "ready":
            continue
        if part["active"]:
            waits.append(SOON)
        elif (
            part["reason"] == "source_revoked" or part["faults"] >= FAULTS or part["tries"] >= TRIES
        ):
            lost = True
        # Each waits for itself, so one that has to rest does not hold up the others.
        elif (rest := _rest(part)) > 0:
            waits.append(rest)
        elif _again(hand, job, part["section"]):
            asked += 1
            waits.append(SOON)
        else:
            # The AI is off. That costs no try, and the report stays as it is.
            waits.append(LATEST)
    if waits:
        # Also with one of them lost: what can be written is there for the next time.
        hand.db.execute(
            "UPDATE tuvi.reports SET next_at=clock_timestamp()+%s*interval '1 second' WHERE id=%s",
            (min(*waits, LATEST), job.id),
        )
        return f"again_{asked}" if asked else "waiting"
    return _fail(hand, job, "section") if lost else None


def _rest(part: Mapping[str, Any]) -> float:
    """Seconds left before this article may be asked for again."""
    if part["reason"] in _BLAMED:
        return 0
    return float(WAITS[part["tries"] - 1] * 60 - part["ago"])


def _again(hand: Hand, job: Job, section: str) -> bool:
    row = hand.db.execute(
        "SELECT tuvi.report_again(%s,%s,%s)", (job.id, section, NOTICES["ai_processing"])
    ).fetchone()
    assert row
    return bool(row[0])


# --- Building


def _begin(hand: Hand, job: Job) -> Job:
    row = hand.db.execute(
        """
        UPDATE tuvi.reports SET state='building', attempt=attempt+1,
            lease_token=gen_random_uuid(), lease_until=clock_timestamp()+%s*interval '1 second'
        WHERE id=%s RETURNING attempt, lease_token
        """,
        (LEASE, job.id),
    ).fetchone()
    assert row
    return Job(job.id, *row)


def _make(hand: Hand, job: Job) -> tuple[File, list[str]]:
    """The file, and every statement of a book that somebody reading it relies on."""
    row = hand.db.execute(
        """
        SELECT code, tuvi.profile_decrypt(encrypted_content,%s) FROM tuvi.reports
        WHERE id=%s AND lease_token=%s
        """,
        (hand.key, job.id, job.lease),
    ).fetchone()
    if row is None:
        raise Unfit("lost")
    code, whole = row[0], Content.opened(row[1])
    found = [
        Written(section, json.loads(pack), json.loads(article), *how)
        for section, pack, article, *how in hand.db.execute(
            """
            SELECT t.section, tuvi.profile_decrypt(r.encrypted_pack,%(key)s),
                tuvi.profile_decrypt(r.encrypted_article,%(key)s), r.model, r.reader, r.simulated
            FROM tuvi.report_parts t JOIN tuvi.readings r ON r.id=t.reading_id
            WHERE t.report_id=%(id)s AND r.state='ready' ORDER BY t.place
            """,
            {"key": hand.reading_key, "id": job.id},
        )
    ]
    result = printed(whole, code, found, _withdrawn(hand, quoted(whole, found)))
    source = Path(__file__).with_name(TEMPLATES[whole.template].file).read_bytes()
    return typeset(source, result.data, result.chapters), result.units


def _withdrawn(hand: Hand, units: Iterable[str]) -> set[str]:
    rows = hand.db.execute("SELECT tuvi.kb_withdrawn(%s::text[])", (sorted(units),))
    return {row[0] for row in rows}


def _store(hand: Hand, job: Job, file: File, units: list[str]) -> str:
    """Ready together with its file, or neither. The mail goes on its way in the same moment."""
    digest = sha256(file.data).digest()
    printed = json.dumps(units)
    with hand.db.transaction():
        # Consent, payments and books may have changed while the file was being made.
        hand.db.execute(LOCK)
        if why := _refusal(hand, job):
            return _stop(hand, job, why)
        if _withdrawn(hand, units):
            raise Unfit("withdrawn")
        done = _set(hand, job, "state='ready', attempt=0, finished_at=clock_timestamp()")
        if not done:
            return "lost"
        hand.db.execute("DELETE FROM tuvi.report_files WHERE report_id=%s", (job.id,))
        hand.db.execute(
            """
            INSERT INTO tuvi.report_files(report_id,encrypted_file,encrypted_units,sha256,bytes,
                pages)
            VALUES (%(id)s,tuvi.profile_encrypt(%(file)s,%(key)s),
                tuvi.profile_encrypt(%(units)s,%(key)s),%(digest)s,%(bytes)s,%(pages)s)
            """,
            {
                "id": job.id,
                "file": b64encode(file.data).decode(),
                "units": printed + " " * (-len(printed) % _BLOCK),
                "digest": digest,
                "bytes": len(file.data),
                "pages": file.pages,
                "key": hand.key,
            },
        )
        row = hand.db.execute(
            """
            SELECT tuvi.profile_decrypt(encrypted_file,%(key)s), sha256, bytes,
                tuvi.profile_decrypt(encrypted_units,%(key)s)
            FROM tuvi.report_files WHERE report_id=%(id)s
            """,
            {"key": hand.key, "id": job.id},
        ).fetchone()
        assert row
        kept = b64decode(row[0], validate=True)
        if (sha256(kept).digest(), len(kept)) != (digest, len(file.data)) or (
            bytes(row[1]),
            row[2],
            json.loads(row[3]),
        ) != (digest, len(kept), units):
            raise Unfit("damaged")
        hand.db.execute(
            "UPDATE tuvi.mails SET state='queued', next_at=clock_timestamp()"
            " WHERE report_id=%s AND state='held'",
            (job.id,),
        )
    return "ready"


# --- Ending a look. Every write names the lease, so a worker that was replaced changes nothing.


def _set(hand: Hand, job: Job, change: str, *values: Any) -> bool:
    """change: one of the lines below and above. None of them keeps a lease."""
    return bool(
        hand.db.execute(
            f"""
            UPDATE tuvi.reports SET lease_token=NULL, lease_until=NULL, {change}
            WHERE id=%s AND lease_token IS NOT DISTINCT FROM %s AND finished_at IS NULL
            """,
            (*values, job.id, job.lease),
        ).rowcount
    )


def _stop(hand: Hand, job: Job, why: str) -> str:
    if why == "deleted":
        # It goes with its profile, and there is nobody left to tell a reason to.
        later = "state='writing', next_at=clock_timestamp()+interval '1 day'"
        return "left" if _set(hand, job, later) else "lost"
    ended = "state='canceled', reason=%s, finished_at=clock_timestamp()"
    if not _set(hand, job, ended, why):
        return "lost"
    # A canceled report never comes back, so nobody will be written to about it.
    hand.db.execute(
        """
        UPDATE tuvi.mails SET state='canceled', why='gone', encrypted_to=NULL,
            finished_at=clock_timestamp() WHERE report_id=%s AND state='held'
        """,
        (job.id,),
    )
    return "canceled"


def _fail(hand: Hand, job: Job, why: str) -> str:
    """Its owner is asked to go on or to write to us. The mail waits for what comes of that."""
    ended = "state='failed', reason=%s, finished_at=clock_timestamp()"
    return f"failed_{why}" if _set(hand, job, ended, why) else "lost"


def _later(hand: Hand, job: Job) -> str:
    if job.attempt >= ATTEMPTS:
        return _fail(hand, job, "build")
    again = "state='writing', next_at=clock_timestamp()+%s*interval '1 second'"
    return "retry" if _set(hand, job, again, hand.pause * job.attempt) else "lost"


# --- Housekeeping


def tidy(db: psycopg.Connection[Any]) -> int:
    """Deletes the files that were kept long enough. What they were made from stays."""
    row = db.execute("""
        WITH due AS (
            SELECT r.id FROM tuvi.reports r JOIN tuvi.report_files f ON f.report_id=r.id
            WHERE f.expires_at<=clock_timestamp() LIMIT 100 FOR UPDATE OF r SKIP LOCKED
        ), gone AS (
            DELETE FROM tuvi.report_files f USING due WHERE f.report_id=due.id RETURNING f.report_id
        ), told AS (
            UPDATE tuvi.reports r SET state='expired' FROM gone
            WHERE r.id=gone.report_id AND r.state='ready'
        )
        SELECT count(*) FROM gone
    """).fetchone()
    assert row
    return int(row[0])


# --- The process


@dataclass(frozen=True)
class Desk:
    build: str
    host: str
    password: str = field(repr=False)
    key: str = field(repr=False)
    reading_key: str = field(repr=False)
    alive: Path

    @classmethod
    def load(cls) -> Self:
        environment = os.getenv("APP_ENV", "local")
        build, host = os.getenv("BUILD_SHA", ""), os.getenv("DB_HOST", "postgres")
        if (
            environment not in {"local", "test", "production"}
            or not re.fullmatch("[a-f0-9]{40}", build)
            or not re.fullmatch("[a-zA-Z0-9./_-]+", host)
        ):
            raise ValueError("Invalid report worker configuration")
        secrets = []
        for name in ("worker", "report_key", "reading_key"):
            raw = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / name).read_bytes()
            if not re.fullmatch(rb"[a-f0-9]{64}\n?", raw):
                raise ValueError(f"Invalid secret: {name}")
            secrets.append(raw.decode("ascii").strip())
        password, key, reading_key = secrets
        alive = Path(os.getenv("REPORT_ALIVE", ALIVE))
        return cls(build, host, password, key, reading_key, alive)


# The health check of the container looks at the age of this file.
ALIVE = "/tmp/alive"


def run(desk: Desk, stop: Event) -> None:
    tidied = float("-inf")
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
                hand = Hand(db, desk.key, desk.reading_key)
                while not stop.is_set():
                    desk.alive.touch()
                    if time.monotonic() - tidied >= TIDY:
                        if gone := tidy(db):
                            event("reports", f"expired_{gone}")
                        tidied = time.monotonic()
                    state = step(hand)
                    if state is None:
                        stop.wait(1)
                    elif state != "waiting":
                        event("reports", state)
        except psycopg.Error, OSError:
            event("reports", "unavailable")
            stop.wait(2)


def main() -> int:
    stop = Event()

    def shutdown(signum: int, frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    desk = Desk.load()
    event("reports", "started")
    run(desk, stop)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli("reports", main))
