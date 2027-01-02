"""S00.07: render the optional Web service without a Docker daemon or a real .env."""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]


def render(tmp_path: Path, workers: bool, *, web: bool) -> dict[str, Any]:
    command = ["docker", "compose", "--env-file", "/dev/null", "-p", "webqa", "-f", "compose.yaml"]
    if web:
        command.extend(["-f", "compose.web.yaml"])
    if workers:
        command.extend(["--profile", "workers"])
    result = subprocess.run(
        [*command, "config", "--format", "json"],
        cwd=ROOT,
        env={
            "PATH": os.environ["PATH"],
            "HOME": str(tmp_path),
            "DOCKER_HOST": "unix:///dev/null",
            "TUVI_SECRETS_DIR": str(tmp_path),
            "APP_ENV": "test",
            "BUILD_SHA": "a" * 40,
            "WORKER_ENABLED": str(int(workers)),
        },
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    config: dict[str, Any] = json.loads(result.stdout)
    return config


@pytest.mark.parametrize("workers", [False, True])
def test_web_overlay(tmp_path: Path, workers: bool) -> None:
    base = render(tmp_path, workers, web=False)
    merged = render(tmp_path, workers, web=True)
    web = merged["services"].pop("web")
    frontend = merged["networks"].pop("frontend")
    assert merged == base
    assert frontend["driver"] == "bridge" and frontend["name"] == "webqa_frontend"
    assert not frontend.get("external") and not frontend.get("internal")
    assert set(web["networks"]) == {"frontend", "backend"}
    assert base["networks"]["backend"]["internal"]
    assert all(not service.get("ports") for service in base["services"].values())
    (port,) = web["ports"]
    assert port["host_ip"] == "127.0.0.1" and port["target"] == 3000
    assert not port.get("published") and port["protocol"] == "tcp"

    build = web["build"]
    assert build["context"] == str(ROOT)
    assert build["dockerfile"] == "apps/web/Dockerfile" and build["target"] == "runtime"
    assert build["args"] == {
        "NEXT_PUBLIC_CHART_PERIODS_ENABLED": "1",
        "NEXT_PUBLIC_CHART_EXPORT_ENABLED": "1",
    }
    assert not build.get("secrets")
    for key in ("secrets", "environment", "volumes", "depends_on", "container_name", "privileged"):
        assert not web.get(key)
    assert web["user"] == "node"
    health = web["healthcheck"]
    assert not health.get("disable")
    assert health["test"][:3] == ["CMD", "node", "-e"]
    assert "http://127.0.0.1:3000/internal/status" in health["test"][3]


def test_web_build_context() -> None:
    rules = (ROOT / ".dockerignore").read_text().splitlines()
    assert rules[0] == "**"
    assert "!apps/web/next.config.mjs" in rules
    assert "!apps/web/lib/**/*.tsx" in rules
    assert {line for line in rules if line.startswith("!apps/web/app")} == {
        "!apps/web/app/**/*.tsx",
        "!apps/web/app/**/*.ts",
        "!apps/web/app/**/*.css",
        "!apps/web/app/*.svg",
    }
    assert not any("public" in line or "next-env.d.ts" in line for line in rules)


def test_web_standalone_image() -> None:
    dockerfile = (ROOT / "apps/web/Dockerfile").read_text()
    assert "public/" not in dockerfile and "next-env.d.ts" not in dockerfile
    build, runtime = dockerfile.split(" AS runtime\n")
    assert "apps/web/next.config.mjs" in build and "apps/web/app/" in build
    assert "RUN npm run build -w apps/web" in build
    copies = [line for line in runtime.splitlines() if line.startswith("COPY ")]
    assert [line.split()[-2:] for line in copies] == [
        ["/home/node/apps/web/.next/standalone/", "./"],
        ["/home/node/apps/web/.next/static/", "./apps/web/.next/static/"],
    ]
    assert "USER node" in runtime
    assert "HOSTNAME=0.0.0.0" in runtime and "PORT=3000" in runtime
    assert json.loads(runtime.split("CMD ", 1)[1]) == ["node", "apps/web/server.js"]
