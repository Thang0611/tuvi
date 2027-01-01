"""S00.06. TUVI_WORKER_TEST=1 enables the isolated worker lifecycle.

S00 has no assigned FR or QA code. These outage observations contribute to
NF-04. Monthly availability and NF-06 UI coverage require separate evidence.
"""

import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
import yaml

from tests.integration.cleanup import isolated_project, remove_project
from tests.integration.test_api_docker import check_logs

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(os.getenv("TUVI_WORKER_TEST") != "1", reason="Worker opt-in")
WORKER = "worker"
MONITOR = "worker-monitor"


def test_worker_profile() -> None:
    compile(CLIENT, "<worker-observer>", "exec")
    services = yaml.safe_load((ROOT / "compose.yaml").read_text())["services"]
    for name in (WORKER, MONITOR):
        assert name in services
        assert services[name]["profiles"] == ["workers"]
        assert not services[name].get("ports")


# Only read the broker. Neither the test nor HTTP should produce probes.
# Run on API loopback so credentials never appear in the command or output.
CLIENT = r"""
import base64
import json
import sys
import time
from http.client import HTTPConnection
from pathlib import Path
from uuid import UUID

from redis import Redis

phase, sha, worker_ip = sys.argv[1:]
secrets = Path("/run/secrets")
rows = []

def request(path, role="", expected=200):
    headers = {}
    if role:
        password = (secrets / ("status_" + role)).read_text().strip()
        token = base64.b64encode(f"{role}:{password}".encode()).decode()
        headers["Authorization"] = "Basic " + token
    conn = HTTPConnection("127.0.0.1", 8000, timeout=4)
    start = time.monotonic()
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        raw = response.read()
        elapsed = time.monotonic() - start
    finally:
        conn.close()
    rid = response.getheader("X-Request-ID")
    label = (path, role, response.status, elapsed, rid)
    assert response.status == expected and elapsed < 2, label
    assert str(UUID(rid)) == rid and response.getheader("Cache-Control") == "no-store", label
    rows.append(label)
    return json.loads(raw)

status = "/v1/internal/status"
if phase == "auth":
    assert request(status, "", 401) == {"code":"UNAUTHENTICATED"}
    assert request(status, "viewer", 403) == {"code":"FORBIDDEN"}
assert request("/health/live") == {"status":"alive"}
assert request("/health/ready") == {"status":"ready"}
body = request(status, "admin")
services = body["services"]
assert body["build"] == {"commit":sha, "environment":"test"}
assert services["api"] == {"status":"healthy"}
assert services["database"] == {"status":"healthy","schema":"compatible"}
worker = services["worker"]
assert body["status"] == ("healthy" if worker["status"] == "healthy" else "degraded")
result = {"rows":rows, "worker":worker, "checked":body["checked_at"]}
if phase == "redis-down":
    assert services["redis"] == {"status":"unavailable"}
else:
    assert services["redis"] == {"status":"healthy"}
    with Redis(host="redis", password=(secrets/"redis").read_text().strip(),
               decode_responses=True, socket_timeout=3, socket_connect_timeout=3) as db:
        with db.pipeline() as pipe:
            info, signals, clock, clients, message = (
                pipe.info("server").hgetall("tuvi:test:monitor:v1").time()
                .client_list().lindex("tuvi.monitor", 0).execute()
            )
        connections = sum(c["addr"].split(":")[0] == worker_ip for c in clients)
        result.update(epoch=info["run_id"], signals=signals, connections=connections,
                      now=clock[0]*1000000+clock[1], queued=False)
        if message:
            envelope = json.loads(message)
            assert envelope["headers"]["task"] == "worker.probe.v1"
            assert envelope["content-type"] == "application/json"
            args, kwargs, _ = json.loads(base64.b64decode(envelope["body"]))
            payload, = args
            assert not kwargs and payload["type"] == "worker.probe.v1"
            assert payload["ttl_seconds"] == 10 and UUID(payload["id"])
            result["queued"] = True
print(json.dumps(result))
"""


@dataclass(frozen=True)
class Sample:
    status: str
    success: int
    age: float
    epoch: str
    signals: dict[str, str]
    connections: int
    queued: bool

    def verify_delivery(self) -> None:
        assert self.status == "healthy"
        assert self.connections > 0
        assert self.signals["epoch"] == self.epoch
        assert UUID(self.signals["session"])
        sent = int(self.signals["sent_us"])
        assert int(self.signals["started_us"]) <= sent
        assert 0 <= self.success - sent < 10_000_000
        assert self.success == int(self.signals["success_us"])
        assert 0 <= self.age < 60
        print(f"worker.probe.v1 delivered in {(self.success - sent) / 1000:.3f} ms", flush=True)


def micros(stamp: str) -> int:
    assert stamp.endswith("Z")
    return (datetime.fromisoformat(stamp) - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(
        microseconds=1
    )


@pytest.mark.parametrize("blocked", [False, True], ids=["outages", "wrong-queue"])
def test_worker_lifecycle(blocked: bool) -> None:
    with isolated_project() as project:
        worker_lifecycle(project, blocked)


def worker_lifecycle(project: str, blocked: bool) -> None:
    assert os.getenv("TUVI_WORKER_TEST") == "1"
    test_worker_profile()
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
    sha = run("git", "rev-parse", "HEAD")
    directory = Path(tempfile.mkdtemp(prefix=f".secrets-{project}-", dir=ROOT)) / "secrets"
    env.update(
        DOCKER_HOST=endpoint,
        TUVI_SECRETS_DIR=str(directory),
        BUILD_SHA=sha,
        APP_ENV="test",
        WORKER_ENABLED="0",
    )
    print(sha, project, directory, flush=True)
    run(sys.executable, "ops/scripts/init-secrets.py")

    # Reproduce a routing mistake without adding fault switches to production.
    # The real Worker is responsive and sends heartbeats but consumes another queue.
    override: tuple[str, ...] = ()
    if blocked:
        env["WORKER_ENABLED"] = "1"
        alternate = directory.parent / "wrong-queue.yaml"
        command = [
            "python",
            "-c",
            """
from pathlib import Path
from apps.worker import celery_app as app
app.QUEUE = 'qa.idle'
def start():
    with app.create_app() as instance:
        flag = Path('/tmp/qa-fail-once')
        if not flag.exists():
            flag.touch()
            instance.Worker.start = lambda worker: setattr(worker, 'exitcode', 1)
        return app.worker_start(instance)
raise SystemExit(app.run_cli('worker', start))
""",
        ]
        alternate.write_text(yaml.safe_dump({"services": {WORKER: {"command": command}}}))
        override = ("-f", str(alternate))

    def compose(*args: str, timeout: int = 60) -> str:
        return run(
            "docker",
            "compose",
            "--env-file",
            os.devnull,
            "-f",
            "compose.yaml",
            *override,
            "-p",
            project,
            "--profile",
            "workers",
            *args,
            timeout=timeout,
        )

    config = json.loads(compose("config", "--format", "json"))
    assert config["name"] == project and not compose("ps", "-aq")
    assert set(config["services"]) == {"api", "postgres", "redis", "migrate", WORKER, MONITOR}
    assert config["networks"]["backend"]["internal"]
    assert set(config["volumes"]) == {"pgdata", "redisdata"}
    for kind in ("networks", "volumes"):
        for key, item in config[kind].items():
            assert item["name"] == f"{project}_{key}"
            assert not item.get("external") and not item.get("driver_opts")
            assert not run("docker", kind[:-1], "ls", "-q", "--filter", f"name={project}_{key}")
    for service in config["services"].values():
        assert set(service["networks"]) == {"backend"}
        assert not any(service.get(k) for k in ("ports", "container_name", "network_mode"))
        for mount in service.get("volumes", []):
            if mount["type"] == "bind":
                assert mount["read_only"]
            else:
                assert mount["type"] == "volume" and mount["source"] in config["volumes"]

    ids: dict[str, tuple[str, int]] = {}
    worker_ip = "offline"

    def observe(phase: str) -> Sample:
        row = json.loads(
            compose("exec", "-T", "api", "python", "-c", CLIENT, phase, sha, worker_ip, timeout=20)
        )
        for path, role, code, seconds, rid in row["rows"]:
            assert rid not in ids
            ids[rid] = path, code
            print(phase, path, role, code, f"{seconds * 1000:.2f} ms", rid)
        worker = row["worker"]
        stamp = worker["last_success_at"]
        success = micros(stamp) if stamp is not None else 0
        # Redis TIME is sampled just after HTTP. Both times use the same local host.
        checked = micros(row["checked"])
        origin = success or int(row.get("signals", {}).get("started_us", 0))
        age = (checked - origin) / 1e6 if origin else 0
        if success:
            assert success <= checked <= row["now"]
        sample = Sample(
            worker["status"],
            success,
            age,
            row.get("epoch", ""),
            row.get("signals", {}),
            row.get("connections", 0),
            row.get("queued", False),
        )
        print(
            phase,
            sample.status,
            stamp,
            f"age={age:.3f}s" if origin else "age=n/a",
            "worker_connections",
            sample.connections,
            "queued",
            sample.queued,
            flush=True,
        )
        if phase == "redis-down" or env["WORKER_ENABLED"] == "0":
            assert worker == {"status": "unknown", "last_success_at": None}
        return sample

    def recovered(phase: str, start: float, previous: int) -> Sample:
        while True:
            current = observe(phase)
            if current.status == "healthy":
                assert current.success > previous
                # A delivery may land between the HTTP read and the Redis snapshot.
                if current.success == int(current.signals["success_us"]):
                    current.verify_delivery()
                    print(phase, f"recovery={time.monotonic() - start:.3f}s", flush=True)
                    return current
            assert time.monotonic() - start < 100, phase
            time.sleep(1)

    def up(*services: str) -> None:
        compose("up", "-d", "--wait", "--wait-timeout", "120", *services, timeout=200)

    def state(cid: str) -> dict[str, Any]:
        result: dict[str, Any] = json.loads(run("docker", "inspect", "-f", "{{json .State}}", cid))
        return result

    def address() -> str:
        ip = run(
            "docker",
            "inspect",
            "-f",
            "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
            compose("ps", "-q", WORKER),
        )
        assert ip
        return ip

    def logs(name: str, cid: str, *, wrong_queue: bool = False) -> None:
        output = subprocess.check_output(
            ["docker", "logs", cid], env=env, stderr=subprocess.STDOUT, text=True, timeout=30
        )
        if not output.strip():
            pytest.fail("Missing container logs", pytrace=False)
        check_logs(output, ids if name == "api" else {}, directory)
        if name == "api":
            ids.clear()
        else:
            events = set()
            for line in output.splitlines():
                if not line.startswith("{"):
                    pytest.fail("Non-JSON worker output", pytrace=False)
                entry = json.loads(line)
                if set(entry) - {"timestamp", "service", "event", "build", "environment"}:
                    pytest.fail("Unexpected worker log fields", pytrace=False)
                events.add((entry["service"], entry["event"]))
            if wrong_queue:
                assert {("worker", "failed"), ("worker", "ready"), ("worker", "stopped")} <= events
                assert ("worker", "success") not in events
            elif name == WORKER:
                assert {("worker", "ready"), ("worker", "success")} <= events
            else:
                assert ("monitor", "published") in events

    def stopped(cid: str, killed: bool = False) -> None:
        final = state(cid)
        assert final["Status"] == "exited" and not final["OOMKilled"]
        assert final["ExitCode"] in ((137,) if killed else (0, 143))
        print(cid[:12], "exit", final["ExitCode"], flush=True)

    completed = False
    try:
        compose("build", "migrate", "api", WORKER, timeout=900)
        started = time.monotonic()
        if blocked:
            up("api", "redis", WORKER, MONITOR)
            worker_ip = address()
            misrouted = compose("ps", "-q", WORKER)
            count = run("docker", "inspect", "-f", "{{.RestartCount}}", misrouted)
            assert count == "1"
            print("worker automatic restart count", count, flush=True)
            first_sample = current = observe("wrong-queue")
            assert current.status == "starting" and current.queued and not current.success
            for target, expected in ((61, "degraded"), (91, "unavailable")):
                time.sleep(max(0, target - current.age))
                current = observe("wrong-queue")
                assert current.status == expected and not current.success and current.queued
                assert current.signals["session"] == first_sample.signals["session"]
                for signal in ("published_us", "heartbeat_us"):
                    assert int(current.signals[signal]) > int(first_sample.signals[signal])
            compose("stop", WORKER)
            stopped(misrouted)
            logs(WORKER, misrouted, wrong_queue=True)
            override = ()
            started = time.monotonic()
            up("--no-deps", WORKER)
            worker_ip = address()
            restored_queue = recovered("correct-queue", started, 0)
            assert restored_queue.signals["session"] != first_sample.signals["session"]
            assert not restored_queue.queued
            containers = {name: compose("ps", "-q", name) for name in ("api", WORKER, MONITOR)}
            completed = True
            return

        up("api")
        observe("redis-down")
        up("redis", WORKER, MONITOR)
        worker_ip = address()
        disabled = observe("disabled")
        while "success_us" not in disabled.signals:
            assert time.monotonic() - started < 180
            time.sleep(1)
            disabled = observe("disabled")
        print(f"disabled with real delivery after {time.monotonic() - started:.3f}s")
        old_api = compose("ps", "-q", "api")
        compose("stop", "api")
        stopped(old_api)
        logs("api", old_api)

        env["WORKER_ENABLED"] = "1"
        up("--no-deps", "api")
        containers = {name: compose("ps", "-q", name) for name in ("api", WORKER, MONITOR)}
        for cid in containers.values():
            assert cid and not json.loads(
                run("docker", "inspect", "-f", "{{json .HostConfig.PortBindings}}", cid)
            )
        baseline = observe("auth")
        baseline.verify_delivery()

        # Sample two independent timers on the real Redis clock before fault injection.
        first = baseline.signals
        beat = int(first["heartbeat_us"])
        sent = int(first["published_us"])
        current = baseline
        start = time.monotonic()
        while int(current.signals["published_us"]) == sent or beat == int(first["heartbeat_us"]):
            assert time.monotonic() - start < 36
            time.sleep(2)
            current = observe("cadence")
            if beat == int(first["heartbeat_us"]):
                beat = int(current.signals["heartbeat_us"])
        heartbeat_interval = (beat - int(first["heartbeat_us"])) / 1e6
        publish_interval = (int(current.signals["published_us"]) - sent) / 1e6
        print(f"heartbeat={heartbeat_interval:.3f}s probe={publish_interval:.3f}s", flush=True)
        assert 14 <= heartbeat_interval < 18
        assert 30 <= publish_interval < 33

        # The last accepted delivery is the clock origin. The worker keeps heartbeating.
        compose("stop", MONITOR)
        stopped(containers[MONITOR])
        frozen = observe("monitor-off")
        frozen.verify_delivery()
        current = frozen
        for target, limit, expected in (
            (58, 60, "healthy"),
            (61, 65, "degraded"),
            (88, 90, "degraded"),
            (91, 95, "unavailable"),
        ):
            time.sleep(max(0, target - current.age))
            current = observe(f"monitor-off-{target}")
            assert target <= current.age < limit
            assert current.status == expected and current.success == frozen.success
            assert current.signals["success_us"] == frozen.signals["success_us"]
            assert current.signals["published_us"] == frozen.signals["published_us"]
            assert current.signals["session"] == frozen.signals["session"]
            assert int(current.signals["heartbeat_us"]) > int(frozen.signals["heartbeat_us"])
            assert current.connections > 0

        started = time.monotonic()
        compose("start", MONITOR)
        resumed = recovered("monitor-start", started, frozen.success)
        assert resumed.signals["session"] == frozen.signals["session"]

        # A new session cannot inherit success from the previous worker.
        compose("stop", MONITOR)
        started = time.monotonic()
        compose("restart", WORKER)
        worker_ip = address()
        while True:
            fresh = observe("worker-restart")
            assert fresh.status == "starting" and not fresh.success
            if (
                "session" in fresh.signals
                and fresh.signals["session"] != resumed.signals["session"]
            ):
                break
            assert time.monotonic() - started < 45
            time.sleep(1)
        assert fresh.status == "starting" and not fresh.success
        assert "heartbeat_us" in fresh.signals and "success_us" not in fresh.signals
        compose("start", MONITOR)
        restarted = recovered("worker-restart", started, resumed.success)
        assert restarted.signals["session"] == fresh.signals["session"]

        # No worker or API restart is allowed to mask a failed broker reconnect.
        running = {name: state(cid)["StartedAt"] for name, cid in containers.items()}
        compose("stop", "redis")
        observe("redis-down")
        started = time.monotonic()
        up("--no-deps", "redis")
        restored = recovered("redis-start", started, restarted.success)
        assert restored.epoch != restarted.epoch
        assert restored.signals["session"] == restarted.signals["session"]
        for name, cid in containers.items():
            assert state(cid)["StartedAt"] == running[name]

        # Wait for a real Celery message while no consumer can drain the queue.
        compose("kill", "--signal", "SIGKILL", WORKER)
        stopped(containers[WORKER], killed=True)
        killed = observe("killed")
        deadline = time.monotonic() + 45
        while not killed.queued:
            assert time.monotonic() < deadline
            time.sleep(2)
            killed = observe("killed")
        assert killed.connections == 0
        assert killed.success == restored.success
        interval = (int(killed.signals["published_us"]) - int(restored.signals["sent_us"])) / 1e6
        print(f"worker.probe.v1 publish interval={interval:.3f}s", flush=True)
        assert interval >= 30
        started = time.monotonic()
        up("--no-deps", WORKER)
        worker_ip = address()
        final = recovered("after-kill", started, killed.success)
        assert final.signals["session"] != restored.signals["session"]
        assert not final.queued
        assert containers["api"] == compose("ps", "-q", "api")
        assert state(containers["api"])["StartedAt"] == running["api"]
        completed = True
    finally:
        started = time.monotonic()
        compose("stop", timeout=120)
        print(project, f"shutdown={time.monotonic() - started:.3f}s", flush=True)

        if completed:
            assert not compose("ps", "-q", "--status", "running")
            for name, cid in containers.items():
                stopped(cid)
                logs(name, cid)
            for volume in config["volumes"].values():
                assert (
                    run("docker", "volume", "inspect", "-f", "{{.Name}}", volume["name"])
                    == volume["name"]
                )
            remove_project(run, project, config, directory.parent)
