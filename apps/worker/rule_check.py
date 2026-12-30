"""Run queued sample checks of rule releases with the worker's restricted database role."""

import json
import os
import re
from pathlib import Path
from typing import Any

import psycopg

from apps.worker.runtime import Settings, event
from src.domain.rule_samples import APPROVED, SAMPLES, run
from src.domain.rulesets import BUILTIN, RuleSet, build, digest

BATCH = 60


class RuleCheck:
    """One batch per call, in one transaction. A worker that dies repeats at most one batch."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.host = os.getenv("DB_HOST", "postgres")
        raw = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / "worker").read_bytes()
        if not re.fullmatch(rb"[a-f0-9]{64}\n?", raw) or not re.fullmatch(
            r"[a-zA-Z0-9./_-]+", self.host
        ):
            raise ValueError("Invalid rule check connection settings")
        self._password = raw.decode("ascii").strip()

    def run(self) -> None:
        try:
            with psycopg.connect(
                host=self.host,
                dbname="tuvi",
                user="tuvi_worker",
                password=self._password,
                connect_timeout=2,
                options="-c statement_timeout=1500",
            ) as db:
                state = step(db, self.settings.build)
            if state in {"passed", "failed"}:
                event("worker", f"rule_check_{state}", self.settings)
        except psycopg.Error, OSError:
            event("worker", "rule_check_unavailable", self.settings)


def _baseline(db: psycopg.Connection[Any], version: str | None) -> RuleSet:
    if version is None:
        row = db.execute("""
            SELECT r.version, r.document FROM tuvi.rule_channel h
            JOIN tuvi.rule_releases r ON r.id=h.stable
        """).fetchone()
    else:
        row = db.execute(
            "SELECT version, document FROM tuvi.rule_releases WHERE version=%s", (version,)
        ).fetchone()
    return build(row[0], row[1]) if row else BUILTIN


def step(db: psycopg.Connection[Any], build_sha: str) -> str | None:
    row = db.execute("""
        SELECT c.release_id, c.done, c.build, c.baseline, c.digest, c.report, r.version, r.document
        FROM tuvi.rule_checks c JOIN tuvi.rule_releases r ON r.id=c.release_id
        WHERE c.state IN ('queued','running')
        ORDER BY c.queued_at LIMIT 1 FOR UPDATE OF c SKIP LOCKED
    """).fetchone()
    if row is None:
        return None
    ident, done, started_build, base, sha, report, version, document = row
    if started_build != build_sha:
        # Another code version ran the first part. Its results do not count for this one.
        done, base = 0, None
        report = {"failures": [], "changed": 0, "impact": {}}
    baseline = _baseline(db, base)
    try:
        if digest(document) != sha:
            raise ValueError("Document changed")
        part = run(build(version, document), baseline, done, BATCH)
    except ValueError:
        part = {"done": len(SAMPLES) - done, "changed": 0, "impact": {}}
        part["failures"] = [{"id": "document", "fields": ["RuleError"]}]
    done += part["done"]
    impact = report["impact"]
    for name, count in part["impact"].items():
        impact[name] = impact.get(name, 0) + count
    report = {
        # Enough to locate a fault. The full list can be reproduced from the sample ids.
        "failures": (report["failures"] + part["failures"])[:50],
        "changed": report["changed"] + part["changed"],
        "impact": impact,
        "approved": len(APPROVED),
    }
    finished = done >= len(SAMPLES)
    state = ("failed" if report["failures"] else "passed") if finished else "running"
    db.execute(
        """
        UPDATE tuvi.rule_checks SET state=%s, build=%s, baseline=%s, total=%s, done=%s,
            report=%s, finished_at=CASE WHEN %s THEN clock_timestamp() END
        WHERE release_id=%s
        """,
        (
            state,
            build_sha,
            baseline.version,
            len(SAMPLES),
            done,
            json.dumps(report, ensure_ascii=False),
            finished,
            ident,
        ),
    )
    return state
