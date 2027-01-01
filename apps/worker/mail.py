"""Sends the letters: that a report is there, with a link and nothing else, and the codes of
accounts. One after another.

PostgreSQL is the queue. A mail is leased for longer than one talk with the mail server can take, so
a worker that dies gives it back, and a worker that comes too late can no longer write to it.

A worker that dies after the server took a mail and before that was noted leaves a mail that is sent
again. There is no way to do both at once. Noting it first would lose mails instead, and somebody
who paid would never hear of the file. Two copies cost a second look: they carry the same
Message-ID, by which many mailboxes show only one.
"""

import os
import re
import signal
import time
from dataclasses import dataclass, field
from email.headerregistry import Address
from pathlib import Path
from threading import Event
from types import FrameType
from typing import Any, Self
from uuid import UUID

import psycopg

from apps.worker.runtime import event, run_cli
from src.adapters.mail import (
    CODE_MINUTES,
    PATIENCE,
    Down,
    Line,
    Post,
    Rejected,
    code_letter,
    letter,
    recipient,
    sender,
)
from src.application.accounts import invited
from src.application.profiles import NOTICES

# Seconds before each further attempt. After the last one the mail is given up.
_WAITS = (60, 300, 1800, 7200)
# Of a code, which is of no use after a quarter of an hour.
_SHORT = (30, 60, 120, 240)
ATTEMPTS = len(_WAITS) + 1
_LEASE = 2 * PATIENCE
# Most trouble is about the server or about us and not about one mail: a wrong password, a sender
# nobody verified, a quota. After any of it all mail rests, each time twice as long, so a queue does
# not lose an attempt of every mail, or every mail, in one minute. The first that goes ends it.
_TROUBLE = {"queued", "rejected", "unavailable"}
_PAUSE, _LONGEST = 60, 300
# The health check of the container looks at the age of this file.
ALIVE = "/tmp/alive"

type Database = psycopg.Connection[tuple[Any, ...]]


@dataclass(frozen=True)
class Desk:
    host: str
    password: str = field(repr=False)
    # Opens the address of a mail that waits, and nothing else.
    key: str = field(repr=False)
    # Where the pages are, without a path.
    site: str
    sender: Address
    line: Post
    alive: Path
    # Seconds between two looks at an empty queue.
    every: float = 5.0

    @classmethod
    def load(cls) -> Self:
        host, site = os.getenv("DB_HOST", "postgres"), os.getenv("SITE_URL", "")
        if (
            os.getenv("APP_ENV", "local") not in {"local", "test", "production"}
            or not re.fullmatch("[a-f0-9]{40}", os.getenv("BUILD_SHA", ""))
            or not re.fullmatch("[a-zA-Z0-9./_-]+", host)
            or not re.fullmatch("https://[a-z0-9]([a-z0-9.-]*[a-z0-9])?(:[0-9]{1,5})?", site)
        ):
            raise ValueError("Invalid mail worker configuration")
        secrets = []
        for name in ("worker", "mail_key"):
            raw = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / name).read_bytes()
            if not re.fullmatch(rb"[a-f0-9]{64}\n?", raw):
                raise ValueError(f"Invalid secret: {name}")
            secrets.append(raw.decode("ascii").strip())
        password, key = secrets
        by = sender(os.getenv("MAIL_FROM", ""))
        invited()
        alive = Path(os.getenv("MAIL_ALIVE", ALIVE))
        return cls(host, password, key, site, by, Line.load(), alive)


# --- One mail


def step(desk: Desk, db: Database) -> str | None:
    """Deals with the mail that has waited longest. None when nothing is due."""
    row = db.execute(
        """
        UPDATE tuvi.mails SET state='sending', attempt=attempt+1, lease_token=gen_random_uuid(),
            lease_until=clock_timestamp()+%s*interval '1 second'
        WHERE id=(SELECT id FROM tuvi.mails
            WHERE (state='queued' AND next_at<=clock_timestamp())
                OR (state='sending' AND lease_until<clock_timestamp())
            ORDER BY report_id IS NOT NULL, next_at LIMIT 1 FOR UPDATE SKIP LOCKED)
        RETURNING id, lease_token, report_id, kind, attempt
        """,
        (_LEASE,),
    ).fetchone()
    if row is None:
        return None
    mail, token, report, kind, attempt = row
    lease = mail, token
    if attempt > ATTEMPTS:
        # Its worker died each time, maybe of it.
        return _finish(db, lease, "failed", "unavailable")
    try:
        return _send(desk, db, lease, report) if report else _code(desk, db, lease, kind)
    except Rejected as no:
        event("mail", f"server_{no.code}")
        return _finish(db, lease, "failed", "rejected")
    except Down as down:
        event("mail", f"server_{down.why}")
    except Exception:
        # A wrong key, a slow query or a fault of ours. Its text may quote the address. On a lost
        # connection the next write fails too, and the mail waits until its lease runs out.
        event("mail", "fault")
    if attempt == ATTEMPTS:
        return _finish(db, lease, "failed", "unavailable")
    return _later(db, lease, (_WAITS if report else _SHORT)[attempt - 1])


def _send(desk: Desk, db: Database, lease: tuple[UUID, UUID], report: UUID) -> str:
    row = db.execute(
        """
        SELECT r.state='ready' AND tuvi.report_allowed(r.id,%s) IS NULL
        FROM tuvi.mails m JOIN tuvi.reports r ON r.id=m.report_id
        WHERE m.id=%s AND m.lease_token=%s
        """,
        (NOTICES["ai_processing"], *lease),
    ).fetchone()
    if row is None:
        return "lost"
    if not row[0]:
        return _finish(db, lease, "canceled", "gone")
    row = db.execute(
        "SELECT tuvi.profile_decrypt(encrypted_to,%s) FROM tuvi.mails"
        " WHERE id=%s AND lease_token=%s",
        (desk.key, *lease),
    ).fetchone()
    if row is None:
        return "lost"
    to = recipient(row[0])
    if to is None:
        # No server was asked, so this is no trouble of one.
        ended = _finish(db, lease, "failed", "rejected")
        return "outside" if ended == "rejected" else ended
    desk.line.send(letter(desk.site, report, lease[0], desk.sender, to))
    return _finish(db, lease, "sent")


def _code(desk: Desk, db: Database, lease: tuple[UUID, UUID], purpose: str) -> str:
    row = db.execute(
        f"""
        SELECT CASE WHEN created_at>clock_timestamp()-interval '{CODE_MINUTES} minutes'
            THEN tuvi.profile_decrypt(encrypted_to,%s) END
        FROM tuvi.mails WHERE id=%s AND lease_token=%s
        """,
        (desk.key, *lease),
    ).fetchone()
    if row is None:
        return "lost"
    if row[0] is None:
        # Nobody can use the code any more.
        return _finish(db, lease, "canceled", "gone")
    address, _, code = row[0].partition(" ")
    to = recipient(address)
    if to is None:
        ended = _finish(db, lease, "failed", "rejected")
        return "outside" if ended == "rejected" else ended
    desk.line.send(code_letter(desk.site, purpose, code, lease[0], desk.sender, to))
    return _finish(db, lease, "sent")


# Every write names the lease, so a worker that was replaced changes nothing. None of them touches
# the report: a file is there whether or not anybody was told.


def _finish(db: Database, lease: tuple[UUID, UUID], state: str, why: str | None = None) -> str:
    """The address goes with it."""
    done = db.execute(
        """
        UPDATE tuvi.mails SET state=%s, why=%s, encrypted_to=NULL, lease_token=NULL,
            lease_until=NULL, finished_at=clock_timestamp()
        WHERE id=%s AND lease_token=%s
        """,
        (state, why, *lease),
    ).rowcount
    return why or state if done else "lost"


def _later(db: Database, lease: tuple[UUID, UUID], seconds: int) -> str:
    done = db.execute(
        """
        UPDATE tuvi.mails SET state='queued', lease_token=NULL, lease_until=NULL,
            next_at=clock_timestamp()+%s*interval '1 second'
        WHERE id=%s AND lease_token=%s
        """,
        (seconds, *lease),
    ).rowcount
    return "queued" if done else "lost"


# --- The process


def run(desk: Desk, stop: Event) -> None:
    failed = 0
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
                while not stop.is_set():
                    desk.alive.touch()
                    state = step(desk, db)
                    if state is None:
                        _rest(desk, stop, desk.every)
                        continue
                    event("mail", state)
                    if state in _TROUBLE:
                        # Bounded, or a week of trouble would count beyond every number.
                        _rest(desk, stop, min(_PAUSE * 2 ** min(failed, 10), _LONGEST))
                        failed += 1
                    elif state == "sent":
                        failed = 0
        except psycopg.Error, OSError:
            event("mail", "database_unavailable")
            _rest(desk, stop, desk.every)


def _rest(desk: Desk, stop: Event, seconds: float) -> None:
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0 and not stop.is_set():
        desk.alive.touch()
        stop.wait(min(left, 10))


def main() -> int:
    stop = Event()

    def shutdown(signum: int, frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    desk = Desk.load()
    event("mail", "started")
    run(desk, stop)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli("mail", main))
