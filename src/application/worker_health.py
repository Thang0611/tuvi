from datetime import UTC, datetime, timedelta

from src.adapters.worker_status import WorkerSnapshot


def worker_health(snapshot: WorkerSnapshot | None, uptime_us: int) -> dict[str, str | None]:
    if snapshot is None:
        return {"status": "unknown", "last_success_at": None}

    # An absent hash has no Redis start timestamp. Use elapsed API time only in that case.
    age_us = uptime_us
    if snapshot.started_us is not None:
        oldest = min(
            snapshot.heartbeat_us or snapshot.started_us,
            snapshot.success_us or snapshot.started_us,
        )
        age_us = snapshot.now_us - oldest

    if age_us >= 90_000_000:
        status = "unavailable"
    elif age_us >= 60_000_000:
        status = "degraded"
    elif snapshot.heartbeat_us is None or snapshot.success_us is None:
        status = "starting"
    else:
        status = "healthy"

    last_success = None
    if snapshot.success_us is not None:
        stamp = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=snapshot.success_us)
        last_success = stamp.isoformat().replace("+00:00", "Z")
    return {"status": status, "last_success_at": last_success}
