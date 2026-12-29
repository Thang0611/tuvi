"""S00.07 NF-04/NF-06. Opt-in loopback project, synthetic users, real API and worker."""

import json
import os
import select
import subprocess
import sys
import tempfile
import time
from base64 import b64encode
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

import pytest

from tests.integration.worker_network import release_network

ROOT = Path(__file__).resolve().parents[2]


def test_web_entrypoint() -> None:
    assert (ROOT / "apps/web/app/internal/status/page.tsx").is_file()
    assert (ROOT / "apps/web/app/v1/internal/status/route.ts").is_file()
    assert (ROOT / "compose.web.yaml").is_file()


@pytest.mark.skipif(os.getenv("TUVI_WEB_TEST") != "1", reason="Web Docker opt-in")
def test_web_lifecycle() -> None:
    test_web_entrypoint()
    project = "tuviqa" + uuid4().hex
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
    sha = run("git", "rev-parse", "HEAD")
    evidence = ROOT / "docs/tuvi/evidence/S00" / f"web-{sha[:7]}-{project[6:14]}"
    evidence.mkdir(parents=True)
    print(sha, project, evidence, flush=True)
    env.update(
        DOCKER_HOST=endpoint,
        TUVI_SECRETS_DIR=str(directory),
        BUILD_SHA=sha,
        APP_ENV="test",
        WORKER_ENABLED="1",
    )
    run(sys.executable, "ops/scripts/init-secrets.py")

    def compose(*args: str, timeout: int = 60) -> str:
        return run(
            "docker",
            "compose",
            "--env-file",
            os.devnull,
            "-p",
            project,
            "-f",
            "compose.yaml",
            "-f",
            "compose.web.yaml",
            "--profile",
            "workers",
            *args,
            timeout=timeout,
        )

    config = json.loads(compose("config", "--format", "json"))
    assert config["name"] == project and not compose("ps", "-aq")
    assert config["networks"]["backend"]["internal"]
    for kind in ("networks", "volumes"):
        for key, item in config[kind].items():
            assert (
                item["name"] == f"{project}_{key}"
                and not item.get("external")
                and not item.get("driver_opts")
            )
            assert not run("docker", kind[:-1], "ls", "-q", "--filter", f"name={project}_{key}")
    for name, service in config["services"].items():
        assert not service.get("network_mode") and not service.get("container_name")
        if name == "web":
            (port,) = service["ports"]
            assert port["host_ip"] == "127.0.0.1" and port["target"] == 3000
            assert not service.get("secrets") and not service.get("volumes")
        else:
            assert not service.get("ports")
    compose("build", "migrate", "api", "worker", "web", timeout=900)
    try:
        compose("up", "-d", "--wait", "api", "web", "worker", "worker-monitor", timeout=180)
        address = compose("port", "web", "3000")
        assert address.startswith("127.0.0.1:")
        origin = "http://" + address
        password = (directory / "status_admin").read_text().strip()
        token = b64encode(f"admin:{password}".encode()).decode()

        def check(path: str, expected: int) -> bytes:
            headers = {"Authorization": "Basic " + token} if path.startswith("/v1") else {}
            try:
                with urlopen(Request(origin + path, headers=headers), timeout=5) as res:
                    assert res.status == expected
                    return bytes(res.read())
            except HTTPError as exc:
                assert exc.code == expected
                return bytes(exc.read())

        def healthy() -> None:
            start = time.monotonic()
            while json.loads(check("/v1/internal/status", 200))["status"] != "healthy":
                assert time.monotonic() - start < 90
                time.sleep(1)
            print("healthy after", round(time.monotonic() - start, 3), flush=True)

        healthy()
        with subprocess.Popen(
            [
                "node",
                "tests/integration/web-browser.cjs",
                origin,
                str(directory),
                str(evidence),
                sha,
            ],
            cwd=ROOT,
            env=env,
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as browser:

            def phase(name: str) -> None:
                assert browser.stdin and browser.stdout
                print(name, file=browser.stdin, flush=True)
                if not select.select([browser.stdout], [], [], 60)[0]:
                    browser.kill()
                    pytest.fail("Timed out waiting for browser")
                line = browser.stdout.readline()
                print(line, flush=True)
                assert line and json.loads(line)["phase"] == name

            try:
                phase("baseline")
                compose("stop", "redis")
                check("/health/ready", 200)
                phase("redis")
                compose("up", "-d", "--wait", "--no-deps", "redis")
                healthy()
                compose("stop", "postgres")
                check("/health/live", 200)
                assert json.loads(check("/health/ready", 503))["code"] == "DEPENDENCY_UNAVAILABLE"
                phase("db")
                compose("up", "-d", "--wait", "--no-deps", "postgres")
                compose("stop", "api")
                phase("api")
                compose("up", "-d", "--wait", "--no-deps", "api")
                healthy()
                phase("recover")
            finally:
                assert browser.stdin
                browser.stdin.close()
            assert browser.wait(timeout=10) == 0
        logs = compose("logs", "--no-color", "web", "api")
        if any(
            marker in logs
            for marker in [
                token,
                "Basic ",
                "incorrect",
                *(f.read_text().strip() for f in directory.iterdir()),
            ]
        ):
            pytest.fail("Sensitive value logged", pytrace=False)
    finally:
        compose("stop", timeout=120)
        release_network(run, project)
        release_network(run, project, frontend=True)
    for volume in config["volumes"].values():
        assert (
            run("docker", "volume", "inspect", "-f", "{{.Name}}", volume["name"]) == volume["name"]
        )
