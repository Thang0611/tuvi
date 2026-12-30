"""Hourly counters for operations. Route names, versions and counts only, never user data.

The API adds numbers in memory and writes them every few seconds, so a crash can lose the
last interval. Orders must not be counted here: S09 counts them from the payment ledger.
"""

import asyncio
import logging
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

# Upper bounds in milliseconds. The last bucket catches everything slower.
BUCKETS = (50, 100, 250, 500, 1000, 2000, 600_000)
EVENTS = ("preview", "chart", "chart_read", "period_read", "profile", "profile_read")
_EVENT_ROUTES = {
    ("POST", "/v1/charts/preview"): "preview",
    ("POST", "/v1/charts"): "chart",
    ("GET", "/v1/charts/{id}"): "chart_read",
    ("GET", "/v1/charts/{id}/periods"): "period_read",
    ("POST", "/v1/profiles/claim"): "profile",
    ("GET", "/v1/profiles/{id}"): "profile_read",
}
_Key = tuple[datetime, str, str, str, str, int]


class Usage:
    def __init__(self, build: str) -> None:
        self.build = build
        self.pending: Counter[_Key] = Counter()

    def request(
        self, method: str, route: str, status: int, duration_ms: float, rules: str | None
    ) -> None:
        if route.startswith("/health") or route == "unmatched":
            return
        hour = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        bucket = next((limit for limit in BUCKETS if duration_ms <= limit), BUCKETS[-1])
        name = f"{method} {route}"
        self.pending[hour, "request", name, self.build, f"{status // 100}xx", bucket] += 1
        event = _EVENT_ROUTES.get((method, route))
        if event and rules and 200 <= status < 300:
            self.pending[hour, "event", event, rules, "ok", 0] += 1

    async def flush(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        batch, self.pending = self.pending, Counter()
        if not batch:
            return
        names = ("hour", "kind", "name", "version", "outcome", "bucket")
        rows = [dict(zip(names, key, strict=True)) | {"n": n} for key, n in sorted(batch.items())]
        try:
            async with sessions.begin() as db:
                await db.execute(
                    text("""
                        INSERT INTO tuvi.usage_counters(hour,kind,name,version,outcome,bucket,n)
                        VALUES (:hour,:kind,:name,:version,:outcome,:bucket,:n)
                        ON CONFLICT (hour,kind,name,version,outcome,bucket)
                        DO UPDATE SET n=usage_counters.n+excluded.n
                    """),
                    rows,
                )
        except BaseException:
            self.pending.update(batch)
            raise

    async def run(self, sessions: async_sessionmaker[AsyncSession], timeout: float) -> None:
        while True:
            await asyncio.sleep(5)
            try:
                async with asyncio.timeout(timeout):
                    await self.flush(sessions)
            except TimeoutError, SQLAlchemyError, OSError:
                logging.getLogger("tuvi.usage").warning("Usage counters deferred")


def percentile(buckets: dict[int, int], share: float) -> int | None:
    """Upper bound of the bucket holding the given share, so never better than reality."""
    total, seen = sum(buckets.values()), 0
    for limit in BUCKETS:
        seen += buckets.get(limit, 0)
        if total and seen >= total * share:
            return limit
    return None


async def _operations(db: AsyncSession) -> dict[str, Any]:
    row = (
        await db.execute(
            text("""
                SELECT
                    (SELECT extract(epoch FROM clock_timestamp()-min(requested_at))::int
                        FROM tuvi.profile_deletions WHERE completed_at IS NULL) AS deletion_age,
                    (SELECT count(*) FROM tuvi.profile_deletions
                        WHERE completed_at IS NULL) AS deletions,
                    (SELECT extract(epoch FROM clock_timestamp()-min(queued_at))::int
                        FROM tuvi.rule_checks WHERE state IN ('queued','running')) AS check_age
            """)
        )
    ).one()
    runs: dict[str, dict[str, Any]] = {}
    for run in await db.execute(
        text("""
            SELECT DISTINCT ON (kind) kind, finished_at, ok, bytes, detail,
                extract(epoch FROM finished_at-started_at)::float AS seconds,
                (SELECT extract(epoch FROM clock_timestamp()-max(g.finished_at))::int
                    FROM tuvi.backup_runs g WHERE g.kind=r.kind AND g.ok) AS good_age
            FROM tuvi.backup_runs r ORDER BY kind, id DESC
        """)
    ):
        runs[run.kind] = {
            "finished_at": run.finished_at.isoformat().replace("+00:00", "Z"),
            "ok": run.ok,
            "bytes": run.bytes,
            "seconds": round(run.seconds, 1),
            "detail": run.detail,
            "last_success_age_seconds": run.good_age,
        }
    return {
        "deletions_pending": row.deletions,
        "deletion_oldest_seconds": row.deletion_age,
        "check_oldest_seconds": row.check_age,
        "backup": runs.get("backup"),
        "offsite": runs.get("offsite"),
        "drill": runs.get("drill"),
    }


def alerts(
    operations: dict[str, Any],
    services: dict[str, Any],
    errors: float | None,
    offsite: bool = False,
) -> list[str]:
    """Codes an operator must act on. ops/recovery.md has one entry for each."""
    found = [
        f"{name.upper()}_DOWN"
        for name in ("database", "redis", "worker")
        if services.get(name, {}).get("status") != "healthy"
    ]
    watched = [("backup", 3600), *([("offsite", 3600)] if offsite else []), ("drill", 8 * 86400)]
    for kind, limit in watched:
        run = operations[kind]
        if run is None or run["last_success_age_seconds"] is None:
            found.append(f"{kind.upper()}_MISSING")
        elif run["last_success_age_seconds"] > limit:
            found.append(f"{kind.upper()}_STALE")
        if run is not None and not run["ok"]:
            found.append(f"{kind.upper()}_FAILED")
    if (operations["deletion_oldest_seconds"] or 0) > 300:
        found.append("DELETION_QUEUE_SLOW")
    if (operations["check_oldest_seconds"] or 0) > 300:
        found.append("CHECK_QUEUE_SLOW")
    if errors is not None and errors > 0.01:
        found.append("ERROR_RATE_HIGH")
    return found


async def metrics(
    db: AsyncSession, days: int, services: dict[str, Any], offsite: bool = False
) -> dict[str, Any]:
    since = datetime.now(UTC) - timedelta(days=days)
    rows = (
        await db.execute(
            text("""
                SELECT (hour AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS day, kind, name, version,
                    outcome, bucket, sum(n)::bigint AS n
                FROM tuvi.usage_counters WHERE hour>=:since
                GROUP BY 1,2,3,4,5,6
            """),
            {"since": since},
        )
    ).all()
    events: dict[str, Counter[str]] = {}
    daily: dict[str, Counter[str]] = {}
    routes: dict[tuple[str, str], tuple[Counter[int], Counter[str]]] = {}
    for row in rows:
        if row.kind == "event":
            events.setdefault(row.version, Counter())[row.name] += row.n
            daily.setdefault(row.day.isoformat(), Counter())[row.name] += row.n
        else:
            buckets, outcomes = routes.setdefault((row.name, row.version), (Counter(), Counter()))
            buckets[row.bucket] += row.n
            outcomes[row.outcome] += row.n
            day = daily.setdefault(row.day.isoformat(), Counter())
            day["requests"] += row.n
            day["errors"] += row.n if row.outcome == "5xx" else 0
    total = sum(sum(outcomes.values()) for _, outcomes in routes.values())
    failed = sum(outcomes["5xx"] for _, outcomes in routes.values())
    rate = failed / total if total else None
    operations = await _operations(db)
    return {
        "days": days,
        "requests": {"total": total, "errors": failed, "error_rate": rate},
        "daily": [
            {"day": day}
            | {name: daily[day][name] for name in ("requests", "errors", "preview", "chart")}
            for day in sorted(daily)
        ],
        "events": [
            {"rules_version": version} | {name: counts[name] for name in EVENTS}
            for version, counts in sorted(events.items())
        ],
        "routes": [
            {
                "route": name,
                "build": version[:12],
                "requests": sum(outcomes.values()),
                "errors": outcomes["5xx"],
                "p95_ms": percentile(buckets, 0.95),
            }
            for (name, version), (buckets, outcomes) in sorted(routes.items())
        ],
        "operations": operations,
        "alerts": alerts(operations, services, rate, offsite),
        # Named so nobody reads a missing number as zero.
        "not_available": ["orders", "deliveries", "ai_cost", "feedback"],
    }
