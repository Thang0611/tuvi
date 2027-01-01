"""S00.05: render only. Never contact the engine or load the checkout's .env."""

import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_compose(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            "/dev/null",
            "-p",
            "staticqa",
            "-f",
            "compose.yaml",
            "config",
            "--format",
            "json",
        ],
        cwd=ROOT,
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), "TUVI_SECRETS_DIR": str(tmp_path)},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    config = json.loads(result.stdout)
    services = config["services"]
    assert set(services) == {"postgres", "redis", "migrate", "api"}
    assert config["networks"]["backend"]["internal"]
    for kind, names in (("networks", {"backend"}), ("volumes", {"pgdata", "redisdata"})):
        assert set(config[kind]) == names
        for name, spec in config[kind].items():
            assert spec["name"] == f"staticqa_{name}"
            assert not spec.get("external") and not spec.get("driver_opts")

    pg, redis, migrate = (services[key] for key in ("postgres", "redis", "migrate"))
    for service in services.values():
        assert set(service["networks"]) == {"backend"}
        assert not service.get("ports") and "container_name" not in service
    for service, image, probe, volume, target in (
        (pg, "postgres:17-bookworm", "pg_isready", "pgdata", "/var/lib/postgresql/data"),
        (redis, "redis:7.4-bookworm", "redis-cli", "redisdata", "/data"),
    ):
        assert re.fullmatch(re.escape(image) + r"@sha256:[0-9a-f]{64}", service["image"])
        health = service["healthcheck"]
        assert not health.get("disable") and probe in " ".join(health["test"])
        mounts = {item["target"]: item for item in service["volumes"]}
        assert mounts[target]["source"] == volume and mounts[target]["type"] == "volume"
        assert not mounts[target].get("read_only")
        for mount in mounts.values():
            if mount["type"] == "bind":
                assert mount["read_only"]
    assert pg["environment"]["POSTGRES_DB"] == "tuvi"
    assert pg["environment"]["POSTGRES_USER"] == "postgres"
    assert pg["environment"]["POSTGRES_PASSWORD_FILE"] == "/run/secrets/postgres"
    assert migrate["depends_on"]["postgres"]["condition"] == "service_healthy"
    assert migrate["build"]["target"] == "migration"
    api = services["api"]
    assert api["build"]["target"] == "runtime"
    assert "/health/live" in " ".join(api["healthcheck"]["test"])
    assert api["user"] == "10001:10001"
    assert set(api["depends_on"]) == {"migrate"}
    assert api["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
    assert api["environment"] == {
        "APP_ENV": "local",
        "BUILD_SHA": "",
        "DB_POOL_SIZE": "5",
        "DB_MAX_OVERFLOW": "5",
        "HEALTH_TIMEOUT_SECONDS": "1.7",
        "WORKER_ENABLED": "0",
        "CHART_ENABLED": "1",
        "CHART_PERIODS_ENABLED": "1",
    }
    assert {s["source"] for s in api["secrets"]} == {
        "api",
        "redis",
        "status_admin",
        "status_viewer",
    }
    for secret in api["secrets"]:
        name = secret["source"]
        assert Path(config["secrets"][name]["file"]) == tmp_path / name
    names = {"postgres", "migrator", "api", "worker", "backup"}
    for service, expected in ((pg, names), (redis, {"redis"}), (migrate, {"migrator"})):
        assert {s["source"] for s in service["secrets"]} == expected
        for name in expected:
            assert Path(config["secrets"][name]["file"]).parent == tmp_path
    sources = {v["target"]: v["source"] for v in pg["volumes"]}
    assert sources["/docker-entrypoint-initdb.d/10-init.sh"] == str(ROOT / "db/init.sh")
    assert sources["/opt/tuvi/bootstrap.sql"] == str(ROOT / "db/bootstrap.sql")
    command = " ".join(redis.get("command", []))
    for mount in redis["volumes"]:
        if mount["source"] == str(ROOT / "ops/redis.conf"):
            assert mount["target"] in command
            command += "\n" + (ROOT / "ops/redis.conf").read_text()
    settings = re.findall(r"(?im)^\s*appendonly\s+(yes|no)\s*$", command)
    flags = re.findall(r"--appendonly\s+(yes|no)\b", command)
    assert (flags or settings or ["no"])[-1].lower() == "yes"


def test_build_inputs() -> None:
    allowlist = (ROOT / ".dockerignore").read_text().splitlines()
    assert allowlist[0] == "**"
    assert not any(".secrets" in line or ".env" in line for line in allowlist)
    for path in (
        "db/migrate.py",
        "db/alembic.ini",
        "db/migrations/env.py",
        "pyproject.toml",
        "uv.lock",
        "package.json",
        "package-lock.json",
        "apps/web/package.json",
    ):
        assert "!" + path in allowlist
        assert (ROOT / path).is_file()
    assert "!db/migrations/versions/*.py" in allowlist
    for name in ("api", "worker", "web"):
        text = (ROOT / "apps" / name / "Dockerfile").read_text()
        refs = re.findall(r"^(?:FROM |COPY --from=)(\S+)", text, re.M)
        assert refs
        for ref in refs:
            if ref != "dependencies":
                assert re.fullmatch(r"[^@]+@sha256:[0-9a-f]{64}", ref)
        assert "USER node" in text if name == "web" else "USER 10001:10001" in text
        assert "npm ci " in text if name == "web" else "uv sync --frozen --no-dev" in text
    api = (ROOT / "apps/api/Dockerfile").read_text()
    assert "FROM dependencies AS migration" in api
    assert "COPY db/ ./db/" in api
    assert 'CMD ["python", "-m", "db.migrate"]' in api
    assert "!contracts/openapi.yaml" in allowlist
    for pattern in ("apps/api/*.py", "src/application/*.py", "src/adapters/*.py"):
        assert "!" + pattern in allowlist
    runtime = api.split("FROM dependencies AS runtime", 1)[1]
    assert "COPY apps/api/ ./apps/api/" in runtime
    assert "COPY contracts/openapi.yaml ./contracts/" in runtime
    assert "COPY src/ ./src/" in api
    command = json.loads(runtime.split("CMD ", 1)[1])
    assert command == [
        "uvicorn",
        "apps.api.main:create_app",
        "--factory",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--no-access-log",
        "--no-proxy-headers",
    ]


def test_upgrade_existing_secrets(tmp_path: Path) -> None:
    import secrets
    import sys

    env = dict(os.environ, TUVI_SECRETS_DIR=str(tmp_path))
    legacy = ("postgres", "migrator", "api", "worker", "backup", "redis")
    for role in legacy:
        (tmp_path / role).write_text(secrets.token_hex(32) + "\n")
    original = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    command = [sys.executable, str(ROOT / "ops/scripts/init-secrets.py"), "--add-status"]
    subprocess.run(command, env=env, check=True)
    after = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert original.items() <= after.items()
    assert set(after) == {*legacy, "status_admin", "status_viewer"}
    assert len(set(after.values())) == 8
    subprocess.run(command, env=env, check=True)
    assert after == {path.name: path.read_bytes() for path in tmp_path.iterdir()}


def test_workers_profile(tmp_path: Path) -> None:
    sha = "a" * 40
    for project in ("staticqa", "staticqb"):
        result = subprocess.run(
            [
                "docker",
                "compose",
                "--env-file",
                "/dev/null",
                "-p",
                project,
                "-f",
                "compose.yaml",
                "--profile",
                "workers",
                "config",
                "--format",
                "json",
            ],
            cwd=ROOT,
            env={
                "PATH": os.environ["PATH"],
                "HOME": str(tmp_path),
                "DOCKER_HOST": "unix:///dev/null",
                "TUVI_SECRETS_DIR": str(tmp_path),
                "APP_ENV": "test",
                "BUILD_SHA": sha,
                "WORKER_ENABLED": "1",
            },
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        config = json.loads(result.stdout)
        services = config["services"]
        assert set(services) == {"postgres", "redis", "migrate", "api", "worker", "worker-monitor"}
        assert services["api"]["environment"]["WORKER_ENABLED"] == "1"
        assert set(services["api"]["depends_on"]) == {"migrate"}

        worker = services["worker"]
        monitor = services["worker-monitor"]
        assert worker["build"]["context"] == str(ROOT)
        assert worker["build"]["dockerfile"] == "apps/worker/Dockerfile"
        assert worker["build"]["target"] == "runtime"
        assert "build" not in monitor
        assert monitor["image"] == worker["image"] == f"{project}-worker:local"
        for service, module, kind, cpus, memory in (
            (worker, "celery_app", "worker", 1, 512),
            (monitor, "monitor", "monitor", 0.75, 128),
        ):
            assert service["profiles"] == ["workers"]
            assert service["pull_policy"] == "never"
            assert service["restart"] == "on-failure:5"
            assert service["user"] == "10001:10001"
            assert service["command"] == ["python", "-m", f"apps.worker.{module}"]
            health = service["healthcheck"]
            assert not health.get("disable")
            assert health["test"] == ["CMD", "python", "-m", "apps.worker.healthcheck", kind]
            assert float(service["cpus"]) == cpus
            assert int(service["mem_limit"]) == memory * 1024**2
            assert set(service["depends_on"]) == {"redis"}
            assert service["depends_on"]["redis"]["condition"] == "service_healthy"
            assert set(service["networks"]) == {"backend"}
            assert not service.get("ports") and "container_name" not in service
            assert not service.get("volumes")
            assert service["environment"] == {"APP_ENV": "test", "BUILD_SHA": sha}
            assert [s["source"] for s in service["secrets"]] == ["redis"]


def test_worker_build_inputs() -> None:
    allowlist = (ROOT / ".dockerignore").read_text().splitlines()
    assert "!apps/worker/*.py" in allowlist and "!apps/worker/*.typ" in allowlist
    assert "!contracts/events/*.json" in allowlist
    dockerfile = (ROOT / "apps/worker/Dockerfile").read_text()
    assert "COPY src/ ./src/" in dockerfile
    assert "groupadd --gid 10001" in dockerfile
    runtime = dockerfile.split("FROM dependencies AS runtime", 1)[1]
    assert "COPY apps/worker/*.py apps/worker/*.typ ./apps/worker/" in runtime
    assert "COPY contracts/events/*.json ./contracts/events/" in runtime
    assert "WORKER_ENABLED=0" in (ROOT / ".env.example").read_text().splitlines()
    assert "CHART_ENABLED=1" in (ROOT / ".env.example").read_text().splitlines()
