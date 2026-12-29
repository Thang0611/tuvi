"""Strict JSON wire format of worker.probe.v1. No local wall clock in TTL decisions."""

import re
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

KIND = "worker.probe.v1"
TTL = 10
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
UTC_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z")


def make_probe(sent_us: int) -> dict[str, object]:
    sent = EPOCH + timedelta(microseconds=sent_us)
    return {
        "id": str(uuid4()),
        "type": KIND,
        "sent_at": sent.isoformat().replace("+00:00", "Z"),
        "ttl_seconds": TTL,
    }


def parse_probe(payload: object) -> tuple[str, int] | None:
    if not isinstance(payload, dict) or payload.keys() != {"id", "sent_at", "ttl_seconds", "type"}:
        return None
    identifier, stamp, ttl = payload["id"], payload["sent_at"], payload["ttl_seconds"]
    if payload["type"] != KIND or type(ttl) not in (int, float) or ttl != TTL:
        return None
    if (
        not isinstance(identifier, str)
        or not isinstance(stamp, str)
        or not UTC_DATE.fullmatch(stamp)
    ):
        return None
    try:
        canonical = str(UUID(identifier))
        delta = datetime.fromisoformat(stamp) - EPOCH
    except ValueError:
        return None
    if canonical != identifier.lower():
        return None
    return canonical, delta // timedelta(microseconds=1)
