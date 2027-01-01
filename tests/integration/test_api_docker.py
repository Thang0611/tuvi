"""S00.05. TUVI_DOCKER_TEST=1 enables the isolated local Compose lifecycle."""

import json
import os
import subprocess
import sys
import tempfile
import time
from base64 import b64encode
from pathlib import Path

import pytest

from tests.integration.cleanup import isolated_project, remove_project

pytestmark = pytest.mark.skipif(os.getenv("TUVI_DOCKER_TEST") != "1", reason="Docker opt-in")
ROOT = Path(__file__).resolve().parents[2]


def test_api_entrypoint() -> None:
    source = ROOT / "apps/api/main.py"
    assert source.is_file()
    compile(source.read_bytes(), str(source), "exec")
    compile(CLIENT, "<api-client>", "exec")


# Run inside the API container. Never return credentials or raw HTTP payloads.
CLIENT = r"""
import base64
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.client import HTTPConnection
from pathlib import Path
from threading import Barrier
from uuid import UUID

phase, sha = sys.argv[1:]
live = "/health/live"
ready = "/health/ready"
status = "/v1/internal/status"
cases = [(live, "", 200), (ready, "", 503 if phase in ("schema", "db", "lock") else 200),
         (status, "admin", 200)]
if phase == "auth":
    cases += [(status, role, 403 if role == "viewer" else 401)
              for role in ("", "wrong", "viewer", "malformed")]
if phase == "burst":
    cases *= 5
gate = Barrier(len(cases), timeout=5)

def check(case):
    path, role, expected = case
    headers = {}
    if role == "malformed":
        headers["Authorization"] = "Basic !!!"
    elif role:
        user = "admin" if role == "wrong" else role
        password = Path("/run/secrets/status_" + user).read_text().strip()
        if role == "wrong":
            password = "qa-invalid-password"
        headers["Authorization"] = "Basic " + base64.b64encode(
            f"{user}:{password}".encode()).decode()
    conn = HTTPConnection("127.0.0.1", 8000, timeout=4)
    gate.wait()
    start = time.monotonic()
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        raw = response.read()
        elapsed = time.monotonic() - start
    finally:
        conn.close()
    label = (phase, path, role, response.status, elapsed)
    assert response.status == expected and elapsed < 2, label
    assert response.getheader("Cache-Control") == "no-store", label
    assert response.getheader("Content-Type").split(";")[0] == "application/json", label
    rid = response.getheader("X-Request-ID")
    assert str(UUID(rid)) == rid, label
    body = json.loads(raw)
    if expected == 401:
        assert response.getheader("WWW-Authenticate") == 'Basic realm="tuvi-internal"', label
        assert body == {"code":"UNAUTHENTICATED"}, label
    elif expected == 403:
        assert body == {"code":"FORBIDDEN"}, label
    elif expected == 503:
        assert response.getheader("Retry-After") == "5", label
        code = "SCHEMA_NOT_READY" if phase == "schema" else "DEPENDENCY_UNAVAILABLE"
        assert body == {"status":"not_ready","code":code}, label
    elif path != status:
        assert body == {"status":"alive" if path == live else "ready"}, label
    else:
        stamp = body.pop("checked_at")
        assert stamp.endswith("Z") and datetime.fromisoformat(stamp).tzinfo, label
        db = {"status":"healthy","schema":"compatible"}
        if phase in ("db","lock"):
            db = {"status":"unavailable","schema":"unknown"}
        if phase == "schema":
            db = {"status":"degraded","schema":"incompatible"}
        assert body == {
            "status":"degraded",
            "build":{"commit":sha,"environment":"test"},
            "services":{
                "api":{"status":"healthy"},
                "database":db,
                "redis":{"status":"unavailable" if phase == "redis" else "healthy"},
                "worker":{"status":"unknown","last_success_at":None},
            },
        }, label
    return [*label, rid]

with ThreadPoolExecutor(max_workers=len(cases)) as pool:
    print(json.dumps(list(pool.map(check, cases))))
"""


def test_api_lifecycle() -> None:
    with isolated_project() as project:
        api_lifecycle(project)


def api_lifecycle(project: str) -> None:
    assert os.environ.get("TUVI_DOCKER_TEST") == "1"
    test_api_entrypoint()
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    env = {k: v for k, v in os.environ.items() if not k.startswith("COMPOSE_")}

    def run(*args: str, timeout: int = 60) -> str:
        return subprocess.run(
            args, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, check=True, timeout=timeout
        ).stdout.strip()

    endpoint = env.get("DOCKER_HOST") or run(
        "docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"
    )
    assert endpoint.startswith("unix:///")
    env.pop("DOCKER_CONTEXT", None)
    directory = Path(tempfile.mkdtemp(prefix=f".secrets-{project}-", dir=ROOT)) / "secrets"
    env.update(DOCKER_HOST=endpoint, TUVI_SECRETS_DIR=str(directory), BUILD_SHA=sha, APP_ENV="test")
    print(sha, project, directory)
    run(sys.executable, "ops/scripts/init-secrets.py")

    def compose(*args: str, timeout: int = 60) -> str:
        return run(
            "docker",
            "compose",
            "--env-file",
            os.devnull,
            "-f",
            "compose.yaml",
            "-p",
            project,
            *args,
            timeout=timeout,
        )

    config = json.loads(compose("config", "--format", "json"))
    assert config["name"] == project
    assert set(config["services"]) == {"api", "migrate", "postgres", "redis"}
    assert config["networks"]["backend"]["internal"]
    for kind in ("networks", "volumes"):
        for key, item in config[kind].items():
            assert item["name"] == f"{project}_{key}"
            assert not item.get("external") and not item.get("driver_opts")
            assert not run("docker", kind[:-1], "ls", "-q", "--filter", f"name={project}_{key}")
    for service in config["services"].values():
        assert not any(service.get(k) for k in ("ports", "container_name", "network_mode"))
        for mount in service.get("volumes", []):
            if mount["type"] == "bind":
                assert mount["read_only"]
            else:
                assert mount["type"] == "volume" and mount["source"] in config["volumes"]
    assert not compose("ps", "-aq")

    def sql(statement: str) -> str:
        return compose(
            "exec",
            "-T",
            "postgres",
            "psql",
            "-XAtq",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "tuvi",
            "-c",
            statement,
            timeout=12,
        )

    ids: dict[str, tuple[str, int]] = {}

    def probe(phase: str) -> None:
        rows = json.loads(
            compose("exec", "-T", "api", "python", "-c", CLIENT, phase, sha, timeout=20)
        )
        for observed, path, role, code, seconds, rid in rows:
            assert observed == phase
            print(phase, path, role, code, round(seconds * 1000, 2), "ms", rid)
            assert rid not in ids
            ids[rid] = (path, code)

    def recover(service: str) -> None:
        start = time.monotonic()
        compose("up", "-d", "--no-deps", "--wait", "--wait-timeout", "90", service, timeout=120)
        probe("recovered")
        print(service, "recovery", time.monotonic() - start, "s")

    try:
        compose("build", "migrate", "api", timeout=900)
        started = time.monotonic()
        compose("up", "-d", "--wait", "--wait-timeout", "120", "api", timeout=240)
        compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            """
import socket, time
deadline = time.monotonic()+20
while True:
    try:
        with socket.create_connection(("127.0.0.1",8000), timeout=1):
            break
    except OSError:
        if time.monotonic() >= deadline:
            raise
        time.sleep(.1)
""",
        )
        probe("redis")
        print("startup without Redis", time.monotonic() - started, "s")
        recover("redis")
        api = compose("ps", "-q", "api")
        assert api
        for cid in compose("ps", "-q").splitlines():
            assert not json.loads(
                run("docker", "inspect", "-f", "{{json .HostConfig.PortBindings}}", cid)
            )
        probe("auth")
        for _ in range(3):
            probe("burst")

        def check_pool() -> None:
            active, total = map(
                int,
                sql(
                    "SELECT count(*) FILTER (WHERE state <> 'idle'),count(*) "
                    "FROM pg_stat_activity WHERE usename='tuvi_api'"
                ).split("|"),
            )
            print("pool busy", active, "total", total)
            assert active == 0 and 0 < total <= 5

        check_pool()
        table = "tuvi.alembic_version"
        revision = "0021_real_addresses"
        assert sql(f"SELECT version_num FROM {table}") == revision
        try:
            sql(f"UPDATE {table} SET version_num='qa_incompatible'")
            probe("schema")
        finally:
            sql(f"UPDATE {table} SET version_num='{revision}'")
        probe("recovered")

        # A dedicated session holds the lock until explicit release or the safety deadline.
        compose(
            "exec",
            "-T",
            "-d",
            "-e",
            "PGAPPNAME=qa_lock",
            "postgres",
            "psql",
            "-X",
            "-U",
            "postgres",
            "-d",
            "tuvi",
            "-c",
            f"BEGIN; LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE; SELECT pg_sleep(45); ROLLBACK",
        )
        lock = (
            "SELECT pid FROM pg_locks JOIN pg_stat_activity USING(pid) "
            "WHERE application_name='qa_lock' AND granted AND mode='AccessExclusiveLock' "
            "AND relation='tuvi.alembic_version'::regclass"
        )
        try:
            deadline = time.monotonic() + 10
            while not (pid := sql(lock)):
                assert time.monotonic() < deadline, "Lock not acquired"
                time.sleep(0.1)
            for _ in range(3):
                probe("lock")
            assert sql(lock) == pid
        finally:
            sql(
                "SELECT pg_terminate_backend(pid,5000) FROM pg_stat_activity "
                "WHERE application_name='qa_lock'"
            )
        probe("recovered")
        check_pool()
        for service, phase in (("redis", "redis"), ("postgres", "db")):
            compose("stop", service)
            try:
                probe(phase)
            finally:
                recover(service)
        assert compose("ps", "-q", "api") == api
        compose("stop", "-t", "15", "api")
        state = json.loads(run("docker", "inspect", "-f", "{{json .State}}", api))
        assert (
            state["Status"] == "exited" and state["ExitCode"] in (0, 143) and not state["OOMKilled"]
        )
        assert run("docker", "inspect", "-f", "{{.RestartCount}}", api) == "0"
        # Uvicorn re-raises SIGTERM after graceful shutdown. Verify both lifecycle events.
        logs = subprocess.check_output(
            ["docker", "logs", api], env=env, stderr=subprocess.STDOUT, text=True, timeout=30
        )
        for event in ("Application startup complete", "Application shutdown complete"):
            if logs.count(event) != 1:
                pytest.fail(f"Expected one lifecycle event: {event}", pytrace=False)
        check_logs(logs, ids, directory)
        recover("api")
        assert compose("ps", "-q", "api") == api
    finally:
        compose("stop", timeout=120)
    remove_project(run, project, config, directory.parent)


def check_logs(logs: str, ids: dict[str, tuple[str, int]], directory: Path) -> None:
    forbidden = [
        "traceback",
        "postgresql://",
        "postgresql+",
        "redis://",
        "authorization:",
        "qa-invalid-password",
        "basic !!!",
    ]
    for path in directory.iterdir():
        secret = path.read_text().strip()
        forbidden.append(secret)
        if path.name.startswith("status_"):
            user = path.name.removeprefix("status_")
            forbidden.append(b64encode(f"{user}:{secret}".encode()).decode())
    forbidden.append(b64encode(b"admin:qa-invalid-password").decode())
    if any(value.lower() in logs.lower() for value in forbidden):
        pytest.fail("API log contains sensitive data or a traceback", pytrace=False)
    pending = ids.copy()
    for line in logs.splitlines():
        if not line.startswith("{"):
            continue
        entry = json.loads(line)
        rid = entry.get("request_id")
        if rid in ids:
            expected = pending.pop(rid, None)
            if expected != (entry.get("route"), entry.get("status_code")):
                pytest.fail(f"Incorrect or duplicate request log {rid}", pytrace=False)
            if not 0 <= entry["duration_ms"] < 2000:
                pytest.fail(f"Unexpected duration for {rid}", pytrace=False)
    assert not pending
