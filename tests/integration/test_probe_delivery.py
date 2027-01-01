"""S00.06 NF-04. Exercise contention, expiry and prefork deadlines on a private broker."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from tests.integration.cleanup import isolated_project, remove_project

ROOT = Path(__file__).resolve().parents[2]

# Executed under the built worker's UID, without mounting the test suite or exposing Redis.
STORE = """
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
from redis import Redis
from src.adapters.probe_store import ProbeStore
from src.application.probe import make_probe, parse_probe

db = Redis(host="redis", decode_responses=True, socket_timeout=2, socket_connect_timeout=2,
           password=Path("/run/secrets/redis").read_text().strip())
assert db.info("server")["redis_version"].startswith("7.4.")
store = ProbeStore(db, "contention")
session = str(uuid4())
store.heartbeat(session)
assert store.recent("worker") and not store.recent("monitor")
with ThreadPoolExecutor(12) as pool:
    payload, = filter(None, pool.map(lambda _: store.claim(), range(12)))
    results = list(pool.map(lambda _: store.record(payload, session), range(12)))
assert results.count("success") == 1 and results.count("duplicate") == 11, results
assert not store.recent("monitor")
store.published(payload)
assert store.recent("monitor")
state = db.hgetall(store.key)
identifier, sent = parse_probe(payload)
assert 0 < db.ttl(store.key) <= 600
assert 0 < db.ttl(store.key + ":seen:" + identifier) <= 300
assert store.record(dict(payload, id=identifier.upper()), session) == "duplicate"
assert store.record(make_probe(sent - 1), session) == "stale"
assert store.record(make_probe(sent - 10000000), session) == "expired"
assert store.record(make_probe(sent + 10000000), session) == "stale"
assert store.record(dict(payload, ttl_seconds=9), session) == "invalid"
assert db.hgetall(store.key) == state
other = str(uuid4())
store.heartbeat(other)
assert not db.hexists(store.key, "success_us")
assert not store.recent("monitor")
fresh = store.claim()
assert store.record(payload, other) == "stale"
assert store.record(fresh, session) == "stale"
assert store.record(fresh, other) == "success"
store.retire(session)
assert db.hexists(store.key, "success_us")
store.retire(other)
assert not db.hexists(store.key, "success_us") and not store.recent("worker")
print("12 claims: 1 winner. 12 concurrent writes: 1 success, 11 duplicates. Fencing OK.",flush=True)
"""

# Delay exactly one real task inside the test worker. Do not register debug tasks
# or enable remote control. The production worker and image contain no test hooks.
INSTRUMENT = """
import os, time
from billiard.exceptions import SoftTimeLimitExceeded
from src.adapters.probe_store import ProbeStore
from apps.worker import celery_app
original = ProbeStore.record
def observed(self, payload, session):
    if payload["id"] == self.client.get("qa:slow"):
        self.client.set("qa:child", os.getpid())
        try:
            time.sleep(15)
        except SoftTimeLimitExceeded:
            self.client.set("qa:soft", "1")
            time.sleep(10)
        self.client.set("qa:overrun", "1")
    result = original(self, payload, session)
    self.client.rpush("qa:results", result)
    return result
ProbeStore.record = observed
raise SystemExit(celery_app.run_cli("worker",celery_app.main))
"""

DELIVERY = """
import os, subprocess, sys, time
from apps.worker.celery_app import create_app
from src.application.probe import KIND
worker = subprocess.Popen([sys.executable, "-c", INSTRUMENT])

def wait(check, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        assert worker.poll() is None
        if check():
            return
        time.sleep(.05)
    raise AssertionError(check.__name__)

def now():
    sec, us = db.time()
    return sec * 1000000 + us

try:
    with create_app() as app:
        def send(payload):
            app.send_task(KIND, args=[payload], queue="tuvi.monitor", expires=10, retry=False)
        key = ProbeStore(db, "test").key
        wait(lambda: db.hexists(key, "heartbeat_us"), 15)
        valid = make_probe(now())
        for _ in range(6):
            send(valid)
        send(make_probe(now() - 11000000))
        wait(lambda: db.llen("qa:results") == 7, 5)
        results = db.lrange("qa:results",0,-1)
        assert sorted(results) == ["duplicate"]*5 + ["expired","success"], results
        before = db.hget(key, "success_us")
        # Keep both consumer processes busy without touching business data.
        # Account for short-lived task sockets by waiting for the idle count.
        def idle_clients():
            from collections import Counter
            return Counter(c["addr"].rsplit(":", 1)[0] for c in db.client_list())
        for _ in range(10):
            baseline = idle_clients()
            time.sleep(.2)
            if idle_clients() == baseline:
                break
        else:
            raise AssertionError("Redis connections did not settle")
        total = 7
        for batch in range(3):
            for _ in range(32):
                send(dict(make_probe(now()), ttl_seconds=11, extra="qa-private-marker"))
            total += 32
            wait(lambda: db.llen("qa:results") == total, 5)
            assert db.lrange("qa:results", total-32, -1) == ["invalid"] * 32
            assert db.hget(key, "success_us") == before
            wait(lambda: idle_clients() <= baseline, 2)
            print(f"Batch {batch+1}: 32 rejected. Clients {baseline.total()} -> {idle_clients().total()}")
        slow = make_probe(now())
        db.set("qa:slow", slow["id"])
        send(slow)
        wait(lambda: db.exists("qa:child"), 3)
        child = int(db.get("qa:child"))
        start = time.monotonic()
        wait(lambda: db.exists("qa:soft"), 7)
        soft = time.monotonic()-start
        wait(lambda: not Path(f"/proc/{child}").exists(), 5)
        hard = time.monotonic()-start
        assert 4 < soft < 7 and 7 < hard < 10, (soft, hard)
        assert not db.exists("qa:overrun") and db.hget(key,"success_us") == before
        send(make_probe(now()))
        wait(lambda: db.hget(key,"success_us") != before, 5)
        wait(lambda: db.llen("qa:results") == total+1, 1)
        assert db.lindex("qa:results",-1) == "success"
        print(f"Celery: 1 success, 5 duplicate, 1 expired. Soft {soft:.2f}s, hard {hard:.2f}s. Recovered.")
finally:
    worker.terminate()
    assert worker.wait(timeout=15) == 0
    db.close()
"""


@pytest.mark.skipif(os.getenv("TUVI_WORKER_TEST") != "1", reason="Worker opt-in")
def test_probe_delivery() -> None:
    with isolated_project() as project:
        probe_delivery(project)


def probe_delivery(project: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("COMPOSE_")}

    def run(*args: str, script: str | None = None) -> str:
        return subprocess.run(
            args,
            cwd=ROOT,
            env=env,
            text=True,
            input=script,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT if script else None,
            check=True,
            timeout=120,
        ).stdout.strip()

    endpoint = env.get("DOCKER_HOST") or run(
        "docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"
    )
    assert endpoint.startswith("unix:///")
    env.pop("DOCKER_CONTEXT", None)
    directory = Path(tempfile.mkdtemp(prefix=f".secrets-{project}-", dir=ROOT)) / "secrets"
    sha = run("git", "rev-parse", "HEAD")
    env.update(DOCKER_HOST=endpoint, TUVI_SECRETS_DIR=str(directory), BUILD_SHA=sha, APP_ENV="test")
    print(sha, project, directory)
    run(sys.executable, "ops/scripts/init-secrets.py")
    cli = (
        "docker",
        "compose",
        "--env-file",
        os.devnull,
        "-p",
        project,
        "-f",
        "compose.yaml",
        "--profile",
        "workers",
    )
    config = json.loads(run(*cli, "config", "--format", "json"))
    assert config["name"] == project and not run(*cli, "ps", "-aq")
    assert config["networks"]["backend"]["internal"]
    for kind in ("volumes", "networks"):
        for name, resource in config[kind].items():
            assert not resource.get("external") and not resource.get("driver_opts")
            assert resource["name"] == f"{project}_{name}"
            assert not run("docker", kind[:-1], "ls", "-q", "--filter", f"name={project}_{name}")
    for service in config["services"].values():
        assert not any(service.get(k) for k in ("ports", "container_name", "network_mode"))
    run(*cli, "build", "worker")
    try:
        run(*cli, "up", "-d", "--wait", "redis")
        script = STORE + f"\nINSTRUMENT = {INSTRUMENT!r}\n" + DELIVERY
        output = run(*cli, "run", "--rm", "-T", "--no-deps", "worker", "python", "-", script=script)
        if "qa-private-marker" in output or (directory / "redis").read_text().strip() in output:
            pytest.fail("Sensitive task log", pytrace=False)
        print(output)
    finally:
        run(*cli, "stop")
    # Only Redis was started, so there is no volume of PostgreSQL to look for.
    config["volumes"] = {"redisdata": config["volumes"]["redisdata"]}
    volume = config["volumes"]["redisdata"]["name"]
    assert run("docker", "volume", "inspect", "-f", "{{.Name}}", volume) == volume
    print(f"Verified retained volume {volume}", flush=True)
    remove_project(run, project, config, directory.parent)
