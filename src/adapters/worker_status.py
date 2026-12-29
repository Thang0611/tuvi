"""Read the monitor hash and its Redis clock in one read-only transaction."""

import re
from dataclasses import dataclass
from uuid import UUID

from redis.asyncio import Redis

from src.application.probe import TTL

MAX_UTC_SECOND = 253_402_300_799  # 9999-12-31T23:59:59Z


@dataclass(frozen=True)
class WorkerSnapshot:
    now_us: int
    started_us: int | None = None
    heartbeat_us: int | None = None
    success_us: int | None = None


async def read_worker(client: Redis, environment: str) -> WorkerSnapshot | None:
    async with client.pipeline(transaction=True) as pipe:
        pipe.info("server")
        pipe.hgetall(f"tuvi:{environment}:monitor:v1")
        pipe.time()
        result = await pipe.execute()

    match result:
        case [{"run_id": str(epoch)}, dict() as fields, (sec, usec)]:
            if not re.fullmatch("[0-9a-f]{40}", epoch):
                return None
            if type(sec) is not int or type(usec) is not int:
                return None
            if not 0 < sec <= MAX_UTC_SECOND or not 0 <= usec < 1_000_000:
                return None
        case _:
            return None

    now = sec * 1_000_000 + usec
    if not fields:
        return WorkerSnapshot(now)
    if fields.get("epoch") != epoch:
        return None

    session = fields.get("session")
    if session is None:
        if "heartbeat_us" in fields or "success_us" in fields:
            return None
    elif not isinstance(session, str):
        return None
    else:
        try:
            if str(UUID(session)) != session.lower():
                return None
        except ValueError:
            return None

    times: dict[str, int] = {}
    for key in ("started_us", "heartbeat_us", "success_us", "published_us", "sent_us"):
        if key in fields:
            value = fields[key]
            if not isinstance(value, str) or not re.fullmatch("[1-9][0-9]{0,17}", value):
                return None
            times[key] = int(value)
    started = times.get("started_us")
    if started is None or not all(started <= stamp <= now for stamp in times.values()):
        return None
    success = times.get("success_us")
    sent = times.get("sent_us")
    # The consumer writes both fields atomically. A partial pair or an
    # impossible delivery duration must never be presented as healthy.
    if (sent is None) != (success is None):
        return None
    if sent is not None and success is not None and not 0 <= success - sent < TTL * 1_000_000:
        return None
    return WorkerSnapshot(now, started, times.get("heartbeat_us"), success)
