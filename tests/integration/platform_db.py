"""S00 foundation only. Run inside the isolated test project's PostgreSQL service."""

import json
import re
import time
from collections.abc import Callable
from uuid import uuid4

REVISION = "0021_real_addresses"


def exercise_database(compose: Callable[..., str], check: Callable[[str, int], bytes]) -> None:
    config = json.loads(compose("config", "--format", "json"))
    if (
        not re.fullmatch(r"tuviqa[0-9a-f]{32}", config["name"])
        or config["services"]["api"]["environment"]["APP_ENV"] != "test"
        or compose("exec", "-T", "api", "printenv", "APP_ENV") != "test"
    ):
        raise RuntimeError("Expected an isolated S00 test deployment")

    def sql(statement: str, database: str = "tuvi", role: str = "postgres") -> str:
        return compose(
            "exec",
            "-T",
            "postgres",
            "psql",
            "-XAtq",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            role,
            "-d",
            database,
            "-c",
            statement,
        )

    def verify(database: str) -> None:
        if (
            sql(
                "SELECT current_database(),count(*),min(version_num) FROM tuvi.alembic_version",
                database,
            )
            != f"{database}|1|{REVISION}"
        ):
            raise AssertionError("Unexpected S00 database, row count or revision")
        roles = sql(
            "SELECT count(*) FROM pg_roles WHERE rolname IN ('tuvi_api','tuvi_worker','tuvi_backup')"
            " AND has_schema_privilege(oid,'tuvi','USAGE')"
            " AND NOT has_schema_privilege(oid,'tuvi','CREATE')"
            " AND has_table_privilege(oid,'tuvi.alembic_version','SELECT')"
            " AND NOT has_table_privilege(oid,'tuvi.alembic_version','INSERT,UPDATE,DELETE,TRUNCATE')",
            database,
        )
        if roles != "3":
            raise AssertionError("Expected three read-only S00 service roles")

        for role in ("tuvi_api", "tuvi_worker", "tuvi_backup"):
            value = sql(
                "SELECT current_user,current_database(),version_num FROM tuvi.alembic_version",
                database,
                role,
            )
            if value != f"{role}|{database}|{REVISION}":
                raise AssertionError(f"Revision not readable by {role}")

    verify("tuvi")
    # Pipe the archive inside the container. Restore ownership and grants as well as data.
    target = "qa_restore_" + uuid4().hex
    started = time.monotonic()
    sql(f"CREATE DATABASE {target} TEMPLATE template0")
    sql(f"REVOKE ALL ON DATABASE {target} FROM PUBLIC")
    sql(f"GRANT CONNECT ON DATABASE {target} TO tuvi_migrator, tuvi_api, tuvi_worker, tuvi_backup")
    sql("REVOKE ALL ON SCHEMA public FROM PUBLIC", target)
    compose(
        "exec",
        "-T",
        "postgres",
        "psql",
        "-Xq",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "postgres",
        "-d",
        target,
        "-f",
        "/opt/tuvi/crypto.sql",
    )
    compose(
        "exec",
        "-T",
        "postgres",
        "bash",
        "-euo",
        "pipefail",
        "-c",
        "pg_dump -U tuvi_backup -d tuvi -n tuvi --exclude-table=tuvi.account_test_mail -Fc | "
        f"pg_restore -U postgres --single-transaction -d {target}",
    )
    verify(target)
    print(
        f"Backup + restore: 1 row, {REVISION}, 3 read-only logins, {time.monotonic() - started:.3f}s"
    )

    marker = "qa_incompatible"
    try:
        sql(
            f"UPDATE tuvi.alembic_version SET version_num='{marker}' WHERE version_num='{REVISION}'"
        )
        check("/health/live", 200)
        ready = json.loads(check("/health/ready", 503))
        status = json.loads(check("/v1/internal/status", 200))
        if ready != {"status": "not_ready", "code": "SCHEMA_NOT_READY"} or (
            status["status"] != "degraded"
            or status["services"]["database"] != {"status": "degraded", "schema": "incompatible"}
        ):
            raise AssertionError("Revision mismatch was not reported")
    finally:
        sql(
            f"UPDATE tuvi.alembic_version SET version_num='{REVISION}' WHERE version_num='{marker}'"
        )
        verify("tuvi")
    check("/health/ready", 200)
    print("Schema mismatch: live 200, ready 503, incompatible, restored ready 200", flush=True)

    # Hold the revision table until release, with a fallback if the test is interrupted.
    compose(
        "exec",
        "-T",
        "-d",
        "-e",
        "PGAPPNAME=qa_edge_lock",
        "postgres",
        "psql",
        "-X",
        "-U",
        "postgres",
        "-d",
        "tuvi",
        "-c",
        "BEGIN; LOCK TABLE tuvi.alembic_version IN ACCESS EXCLUSIVE MODE; "
        "SELECT pg_sleep(30); ROLLBACK",
    )
    lock = (
        "SELECT pid FROM pg_locks JOIN pg_stat_activity USING(pid) "
        "WHERE application_name='qa_edge_lock' AND granted AND mode='AccessExclusiveLock' "
        "AND relation='tuvi.alembic_version'::regclass"
    )
    try:
        deadline = time.monotonic() + 10
        while not (pid := sql(lock)):
            if time.monotonic() >= deadline:
                raise AssertionError("Revision lock not acquired")
            time.sleep(0.1)
        check("/health/live", 200)
        if json.loads(check("/health/ready", 503))["code"] != "DEPENDENCY_UNAVAILABLE":
            raise AssertionError("Unexpected locked database response")
        if sql(lock) != pid:
            raise AssertionError("Revision lock released early")
    finally:
        sql(
            "SELECT pg_terminate_backend(pid,5000) FROM pg_stat_activity "
            "WHERE application_name='qa_edge_lock'"
        )
    check("/health/ready", 200)
    print("Revision lock: ready 503 within 2s, recovered 200", flush=True)
