"""S00.07–08 NF-04/NF-06. Opt-in loopback project, synthetic users, real API and worker."""

import json
import os
import select
import subprocess
import sys
import tempfile
import time
from base64 import b64encode
from pathlib import Path
from secrets import token_hex
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

import pytest

from tests.integration.accounts import exercise_accounts
from tests.integration.admin import exercise_admin
from tests.integration.chart import exercise_chart
from tests.integration.content import exercise_content
from tests.integration.fake_store import ACCESS, BUCKET
from tests.integration.platform_db import exercise_database
from tests.integration.platform_edge import Edge, rollback, verify_logs
from tests.integration.preview import exercise_preview
from tests.integration.readings import exercise_readings
from tests.integration.reports import ENV as MAIL_ENV
from tests.integration.reports import exercise_reports
from tests.integration.shop import ENV as SHOP_ENV
from tests.integration.shop import exercise_shop
from tests.integration.tickets import exercise_tickets
from tests.integration.worker_network import release_network

ROOT = Path(__file__).resolve().parents[2]
# Stages with accounts, then those of them with a staff area, then those with articles.
ACCOUNTS = {"S05", "S06", "S07", "S08", "S09", "S10"}
STAFF = {"S06", "S07", "S08", "S09", "S10"}
ARTICLES = {"S07", "S08", "S09", "S10"}
SELLING = {"S09", "S10"}
OFFSITE = [
    *("-f", "compose.offsite.yaml"),
    *("-f", "tests/integration/compose.offsite.yaml"),
]
SHOP = [
    *("-f", "compose.shop.yaml"),
    *("-f", "tests/integration/compose.shop.yaml"),
]
REPORTS = [
    *("-f", "compose.reports.yaml"),
    *("-f", "compose.mail.yaml"),
    *("-f", "tests/integration/compose.mail.yaml"),
]


def test_web_entrypoint() -> None:
    assert (ROOT / "apps/web/app/internal/status/page.tsx").is_file()
    assert (ROOT / "apps/web/app/v1/internal/status/route.ts").is_file()
    assert (ROOT / "compose.web.yaml").is_file()


@pytest.mark.skipif(os.getenv("TUVI_WEB_TEST") != "1", reason="Web Docker opt-in")
def test_web_lifecycle() -> None:
    lifecycle(https=False)


@pytest.mark.skipif(os.getenv("TUVI_EDGE_TEST") != "1", reason="HTTPS Docker opt-in")
def test_https_lifecycle() -> None:
    lifecycle(https=True)


@pytest.mark.skipif(os.getenv("TUVI_S01_TEST") != "1", reason="Content Docker opt-in")
def test_content_lifecycle() -> None:
    lifecycle(https=True, stage="S01")


@pytest.mark.skipif(os.getenv("TUVI_S02_TEST") != "1", reason="Preview Docker opt-in")
def test_preview_lifecycle() -> None:
    lifecycle(https=True, stage="S02")


@pytest.mark.skipif(os.getenv("TUVI_S03_TEST") != "1", reason="Chart Docker opt-in")
def test_chart_lifecycle() -> None:
    lifecycle(https=True, stage="S03")


@pytest.mark.skipif(os.getenv("TUVI_S04_TEST") != "1", reason="Periods Docker opt-in")
def test_period_lifecycle() -> None:
    lifecycle(https=True, stage="S04")


@pytest.mark.skipif(os.getenv("TUVI_S05_TEST") != "1", reason="Accounts Docker opt-in")
def test_account_lifecycle() -> None:
    lifecycle(https=True, stage="S05")


@pytest.mark.skipif(os.getenv("TUVI_S06_TEST") != "1", reason="Admin Docker opt-in")
def test_admin_lifecycle() -> None:
    lifecycle(https=True, stage="S06")


@pytest.mark.skipif(os.getenv("TUVI_S07_TEST") != "1", reason="Readings Docker opt-in")
def test_reading_lifecycle() -> None:
    lifecycle(https=True, stage="S07")


@pytest.mark.skipif(os.getenv("TUVI_S08_TEST") != "1", reason="Tickets Docker opt-in")
def test_ticket_lifecycle() -> None:
    lifecycle(https=True, stage="S08")


@pytest.mark.skipif(os.getenv("TUVI_S09_TEST") != "1", reason="Shop Docker opt-in")
def test_shop_lifecycle() -> None:
    lifecycle(https=True, stage="S09")


@pytest.mark.skipif(os.getenv("TUVI_S10_TEST") != "1", reason="Reports Docker opt-in")
def test_report_lifecycle() -> None:
    lifecycle(https=True, stage="S10")


def lifecycle(*, https: bool, stage: str = "S00") -> None:
    test_web_entrypoint()
    project = "tuviqa" + uuid4().hex
    env = {k: v for k, v in os.environ.items() if not k.startswith("COMPOSE_")}

    def run(*args: str, timeout: int = 60, given: str | None = None) -> str:
        return subprocess.run(
            args,
            cwd=ROOT,
            env=env,
            text=True,
            input=given,
            stdout=subprocess.PIPE,
            check=True,
            timeout=timeout,
        ).stdout.strip()

    endpoint = env.get("DOCKER_HOST") or run(
        "docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"
    )
    assert endpoint.startswith("unix:///")
    env.pop("DOCKER_CONTEXT", None)
    directory = Path(tempfile.mkdtemp(prefix=f".secrets-{project}-", dir=ROOT)) / "secrets"
    sha = run("git", "rev-parse", "HEAD")
    # A run on uncommitted changes must not look like evidence for the commit itself.
    dirty = "-dirty" if run("git", "status", "--porcelain") else ""
    evidence = ROOT / "docs/tuvi/evidence" / stage / f"web-{sha[:7]}{dirty}-{project[6:14]}"
    evidence.mkdir(parents=True)
    print(sha, project, evidence, flush=True)
    env.update(
        DOCKER_HOST=endpoint,
        TUVI_SECRETS_DIR=str(directory),
        BUILD_SHA=sha,
        APP_ENV="test",
        WORKER_ENABLED="1",
        CHART_PERIODS_ENABLED="1",
        NEXT_PUBLIC_CHART_PERIODS_ENABLED="1",
        NEXT_PUBLIC_CHART_EXPORT_ENABLED="1",
        CHART_ENABLED="1" if stage in {"S03", "S04"} | ACCOUNTS else "0",
    )
    run(sys.executable, "ops/scripts/init-secrets.py")
    if stage in ACCOUNTS:
        run(sys.executable, "ops/scripts/init-secrets.py", "--add-s05")
    if stage in STAFF:
        run(sys.executable, "ops/scripts/init-secrets.py", "--add-s06")
    if stage in ARTICLES:
        run(sys.executable, "ops/scripts/init-secrets.py", "--add-s07")
    if stage == "S08":
        run(sys.executable, "ops/scripts/init-secrets.py", "--add-s08")
    if stage in SELLING:
        # The gateway is a container of this project. Nothing leaves the machine, and no money moves.
        env.update(SHOP_ENV)
        run(sys.executable, "ops/scripts/init-secrets.py", "--add-s09")
        made_up = token_hex(32)
        run(sys.executable, "ops/scripts/init-secrets.py", "--add-sepay", given=made_up)
    if stage == "S10":
        # So is the mail server, which asks for no password.
        env.update(MAIL_ENV)
        run(sys.executable, "ops/scripts/init-secrets.py", "--add-s10")
        made_up = token_hex(16)
        run(sys.executable, "ops/scripts/init-secrets.py", "--add-mail", given=made_up)
    if stage == "S06":
        # The bucket is a container of this project. Nothing leaves the machine.
        env.update(
            OFFSITE_ENDPOINT="http://store:9000",
            OFFSITE_BUCKET=BUCKET,
            OFFSITE_INTERVAL_SECONDS="5",
        )
        (directory / "offsite_key").write_text(f"{ACCESS}\nqa-offsite-secret-value\n")
        (directory / "offsite_key").chmod(0o444)

    if https:
        run(sys.executable, "ops/scripts/init-tls.py")
        env["NODE_EXTRA_CA_CERTS"] = str(directory / "tls/ca.crt")
    public, target = ("edge", 8443) if https else ("web", 3000)

    def compose(*args: str, timeout: int = 60, given: str | None = None) -> str:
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
            *(["-f", "compose.edge.yaml"] if https else []),
            *(["-f", "compose.accounts.yaml"] if stage in ACCOUNTS else []),
            *(["-f", "compose.admin.yaml"] if stage in STAFF else []),
            *(["-f", "compose.backup.yaml"] if stage in STAFF else []),
            *(["-f", "compose.readings.yaml"] if stage in ARTICLES else []),
            *(["-f", "compose.tickets.yaml"] if stage == "S08" else []),
            *(OFFSITE if stage == "S06" else []),
            *(SHOP if stage in SELLING else []),
            *(REPORTS if stage == "S10" else []),
            "--profile",
            "workers",
            *args,
            timeout=timeout,
            given=given,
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
            assert not service.get("secrets") and not service.get("volumes")
        if name == public:
            (port,) = service["ports"]
            assert port["host_ip"] == "127.0.0.1" and port["target"] == target
        else:
            assert not service.get("ports")
    offsite = ["offsite", "offsite-fetch"] if stage == "S06" else []
    compose("build", "migrate", "api", "worker", "web", *offsite, timeout=900)
    try:
        compose(
            "up",
            "-d",
            "--wait",
            "api",
            "web",
            "worker",
            "worker-monitor",
            *(["edge"] if https else []),
            *(["backup"] if stage in STAFF else []),
            *(["store", "offsite"] if stage == "S06" else []),
            *(["worker-readings"] if stage in ARTICLES else []),
            *(["bank", "shop-worker"] if stage in SELLING else []),
            *(["mailbox", "worker-reports", "worker-mail"] if stage == "S10" else []),
            timeout=180,
        )
        address = compose("port", public, str(target))
        assert address.startswith("127.0.0.1:")
        origin = ("https://" if https else "http://") + address
        edge = Edge(address, directory, sha) if https else None
        password = (directory / "status_admin").read_text().strip()
        token = b64encode(f"admin:{password}".encode()).decode()

        def check(path: str, expected: int) -> bytes:
            if edge:
                return edge.check(path, expected)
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

        chart_private: list[str] = []

        def check_logs() -> None:
            secrets = [token, *(f.read_text().strip() for f in directory.iterdir() if f.is_file())]
            services = ["web", "api"]
            if stage in STAFF:
                services.extend(["worker", "backup"])
            if stage == "S06":
                services.append("offsite")
                secrets.append("qa-offsite-secret-value")
            if stage in ARTICLES:
                services.append("worker-readings")
            if stage in SELLING:
                services.extend(["shop-worker", "bank"])
            if stage == "S10":
                services.extend(["worker-reports", "worker-mail", "mailbox"])
            if stage in {"S02", "S03", "S04"} | ACCOUNTS:
                secrets.extend(chart_private)
                services.append("postgres")
                secrets.extend(["2023-03-22", "2023-04-31", "2023-03-24"])
            if edge:
                edge.check("/health/live", 200)
                services.append("edge")
                secrets.extend(edge.tokens.values())
            logs = "\n".join(
                subprocess.check_output(
                    ["docker", "logs", compose("ps", "-q", service)],
                    env=env,
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=30,
                )
                for service in services
            )
            verify_logs(logs, secrets, edge.last_id if edge else "", sha)

        healthy()
        if edge and stage == "S00":
            edge.permissions()
            edge.files()
            edge.measure_ready()
            exercise_database(compose, check)
            rollback(run, compose, edge, project, directory.parent, check_logs)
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
                if stage == "S10":
                    assert edge
                    exercise_reports(run, compose, edge, phase, healthy, chart_private, directory)
                elif stage == "S09":
                    assert edge
                    exercise_shop(run, compose, edge, phase, healthy, chart_private, directory)
                elif stage == "S08":
                    assert edge
                    exercise_tickets(run, compose, edge, phase, healthy, chart_private, directory)
                elif stage == "S07":
                    assert edge
                    exercise_readings(run, compose, edge, phase, healthy, chart_private, directory)
                elif stage == "S06":
                    assert edge
                    exercise_admin(run, compose, edge, phase, healthy, chart_private, directory)
                elif stage == "S05":
                    assert edge
                    exercise_accounts(compose, edge, phase, chart_private)
                elif stage in {"S03", "S04"}:
                    assert edge
                    exercise_chart(
                        compose, edge, phase, healthy, chart_private, periods=stage == "S04"
                    )
                elif stage == "S02":
                    assert edge
                    exercise_preview(compose, edge, phase, healthy)
                elif stage == "S01":
                    assert edge
                    exercise_content(compose, edge, phase, healthy)
                else:
                    phase("baseline")
                    compose("stop", "redis")
                    check("/health/ready", 200)
                    phase("redis")
                    compose("up", "-d", "--wait", "--no-deps", "redis")
                    healthy()
                    compose("stop", "postgres")
                    check("/health/live", 200)
                    assert (
                        json.loads(check("/health/ready", 503))["code"] == "DEPENDENCY_UNAVAILABLE"
                    )
                    if edge:
                        edge.permissions()
                    phase("db")
                    compose("up", "-d", "--wait", "--no-deps", "postgres")
                    compose("stop", "api")
                    if edge:
                        check("/health/ready", 503)
                        edge.check("/v1/internal/status", "upstream_error")
                    phase("api")
                    compose("up", "-d", "--wait", "--no-deps", "api")
                    healthy()
                    phase("recover")
            finally:
                assert browser.stdin
                browser.stdin.close()
            assert browser.wait(timeout=10) == 0
        check_logs()
    finally:
        compose("stop", timeout=120)
        release_network(run, project)
        release_network(run, project, frontend=True)
        if stage == "S06":
            release_network(run, project, kind="egress")
        if stage in SELLING:
            release_network(run, project, kind="gateway")
        if stage == "S10":
            release_network(run, project, kind="mail")
    for volume in config["volumes"].values():
        assert (
            run("docker", "volume", "inspect", "-f", "{{.Name}}", volume["name"]) == volume["name"]
        )
