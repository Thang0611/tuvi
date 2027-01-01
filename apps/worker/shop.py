"""Reads the gateway's own list of transfers again and again, and books what no message told of.

A message can get lost: the gateway gives up after half an hour. The list holds every transfer, so
each pass tells the database all of them since some days before the last whole pass, and the database
knows which ones it has. Only a pass that came to the end and could book everything is a whole one,
so neither a long time without this worker nor a restore leaves a gap.

    python -m apps.worker.shop --since 2027-01-01

makes one pass from that day on and ends, for somebody who waits for the answer.
"""

import argparse
import os
import re
import signal
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock
from pathlib import Path
from threading import Event
from types import FrameType
from typing import Any, Self

import psycopg

from apps.worker.runtime import event, run_cli
from src.adapters.sepay import VIETNAM, Down, Gateway, Incoming

_BACK = timedelta(days=3)
# Of a hundred transfers each. A list that never ends is not read for ever.
_PAGES = 1000
# The health check of the container looks at the age of this file.
ALIVE = "/tmp/alive"


@dataclass(frozen=True)
class Desk:
    host: str
    password: str = field(repr=False)
    # What the bank wrote is encrypted with it. It opens nothing else.
    key: str = field(repr=False)
    gateway: Gateway
    # Seconds between two passes.
    every: int
    alive: Path
    # Seconds after the first failure. Each further wait is twice as long, up to every.
    pause: float = 5.0

    @classmethod
    def load(cls) -> Self:
        host, every = os.getenv("DB_HOST", "postgres"), os.getenv("SHOP_EVERY_SECONDS", "600")
        if (
            # No real money yet.
            os.getenv("APP_ENV", "local") not in {"local", "test"}
            or not re.fullmatch("[a-f0-9]{40}", os.getenv("BUILD_SHA", ""))
            or not re.fullmatch("[a-zA-Z0-9./_-]+", host)
            or not re.fullmatch("[0-9]{1,4}", every)
            or not 1 <= int(every) <= 3600
        ):
            raise ValueError("Invalid shop worker configuration")
        secrets = []
        for name in ("worker", "shop_key"):
            raw = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / name).read_bytes()
            if not re.fullmatch(rb"[a-f0-9]{64}\n?", raw):
                raise ValueError(f"Invalid secret: {name}")
            secrets.append(raw.decode("ascii").strip())
        password, key = secrets
        alive = Path(os.getenv("SHOP_ALIVE", ALIVE))
        return cls(host, password, key, Gateway.load(), int(every), alive)


# --- One pass


def look(
    desk: Desk, since: datetime | None = None, stopping: Callable[[], bool] = lambda: False
) -> bool:
    """Whether the list was read to its end and every transfer on it is in the books."""
    now = datetime.now(UTC)
    # The list may be ahead of our clock, and grows at its end while it is read.
    until = now + timedelta(days=1)
    seen = new = bad = 0
    how = "broken_off"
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
            if since is None:
                row = db.execute("SELECT tuvi.bank_known_until()").fetchone()
                since = min(now, row and row[0] or now) - _BACK
            for number in range(1, _PAGES + 1):
                desk.alive.touch()
                page = desk.gateway.page(since, until, number)
                seen, bad = seen + page.bad, bad + page.bad
                for item in page.items:
                    if stopping():
                        return False
                    desk.alive.touch()
                    fresh = _book(db, item, desk.key)
                    seen, new, bad = seen + 1, new + (fresh is True), bad + (fresh is None)
                if not page.more:
                    break
            else:
                raise Down("endless")
            if not bad:
                db.execute("SELECT tuvi.bank_listed(%s)", (desk.key,))
            how = "listed"
            return not bad
    finally:
        # Counts only. What a transfer says and whose it is never leaves the database.
        event("shop", f"{how}_{seen}_new_{new}_bad_{bad}")


def _book(db: psycopg.Connection[tuple[Any, ...]], item: Incoming, key: str) -> bool | None:
    """Whether it was new. None when the database refused this one. Each is booked by itself."""
    try:
        row = db.execute(
            "SELECT fresh FROM tuvi.book_transfer(%s,%s,%s,%s,%s,%s,%s,%s,%s)", (*item, key)
        ).fetchone()
    except psycopg.OperationalError:
        # Nothing is wrong with the transfer. The line is gone, or somebody holds the books.
        raise
    except psycopg.Error:
        return None
    return bool(row and row[0])


# --- The process


def _tried(desk: Desk, since: datetime | None, stopping: Callable[[], bool]) -> bool | None:
    """look(), with a failure named by its kind alone. None when there was one."""
    try:
        return look(desk, since, stopping)
    except Down as down:
        event("shop", f"gateway_{down.why}")
    except psycopg.Error, OSError:
        event("shop", "database_unavailable")
    return None


def run(desk: Desk, stop: Event) -> None:
    failed = 0
    while not stop.is_set():
        done = _tried(desk, None, stop.is_set)
        failed = failed + 1 if done is None else 0
        # Bounded, or a week of trouble would count beyond every number.
        wait = desk.pause * 2 ** min(failed - 1, 20) if failed else desk.every
        _rest(desk, stop, min(wait, desk.every))


def _rest(desk: Desk, stop: Event, seconds: float) -> None:
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0 and not stop.is_set():
        desk.alive.touch()
        stop.wait(min(left, 10))


def main(since: date | None) -> int:
    stop = Event()

    def shutdown(signum: int, frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    desk = Desk.load()
    event("shop", "started")
    if since is None:
        run(desk, stop)
        return 0
    begin = datetime.combine(since, clock(), VIETNAM)
    return 0 if _tried(desk, begin, stop.is_set) else 1


def _asked() -> date | None:
    """Read before run_cli, which keeps everything but events to itself."""
    parser = argparse.ArgumentParser(description="Đối soát với danh sách của cổng thanh toán.")
    parser.add_argument(
        "--since",
        type=date.fromisoformat,
        metavar="YYYY-MM-DD",
        help="đọc một lượt từ ngày này, giờ Việt Nam, rồi kết thúc",
    )
    since: date | None = parser.parse_args().since
    if since and since > datetime.now(VIETNAM).date():
        parser.error("--since phải là ngày đã qua hoặc hôm nay.")
    return since


if __name__ == "__main__":
    asked = _asked()
    raise SystemExit(run_cli("shop", lambda: main(asked)))
