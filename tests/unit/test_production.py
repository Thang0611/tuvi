"""The production layer: a TLS edge without client certificates behind a tunnel connector."""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
BASE = ("compose.yaml", "compose.web.yaml", "compose.edge.yaml", "compose.production.yaml")


def render(*files: str, **env: str) -> subprocess.CompletedProcess[str]:
    command = ["docker", "compose", "--env-file", os.devnull, "-p", "publicqa"]
    for file in files:
        command.extend(["-f", file])
    return subprocess.run(
        [*command, "config", "--format", "json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=20,
        env={"PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", ""), **env},
    )


def services(*files: str, **env: str) -> dict[str, Any]:
    result = render(*files, **env)
    assert result.returncode == 0, result.stderr
    found: dict[str, Any] = json.loads(result.stdout)["services"]
    return found


STAFF = (*BASE[:3], "compose.accounts.yaml", "compose.admin.yaml", "compose.backup.yaml")


@pytest.mark.parametrize(
    "files",
    [
        BASE,
        (*BASE, "compose.tunnel.yaml", "compose.backup.yaml"),
        (*BASE, "compose.backup.yaml", "compose.tickets.yaml"),
        (*BASE, "compose.backup.yaml", "compose.library.yaml", "compose.offsite.yaml"),
        (*BASE[:3], "compose.dev-http.yaml"),
        STAFF,
        (*STAFF, "compose.library.yaml", "compose.offsite.yaml"),
        (*STAFF, "compose.readings.yaml", "compose.writer.yaml"),
        (*STAFF, "compose.readings.yaml", "compose.tickets.yaml"),
        (*STAFF, "compose.readings.yaml", "compose.tickets.yaml", "compose.shop.yaml"),
    ],
    ids=lambda files: files[-1] + str(len(files)),
)
def test_every_supported_combination_renders(tmp_path: Path, files: tuple[str, ...]) -> None:
    env = {
        "TUVI_SECRETS_DIR": str(tmp_path),
        "TUVI_TUNNEL_CONFIG": str(tmp_path),
        "TUVI_LIBRARY_DIR": str(tmp_path),
        "OFFSITE_ENDPOINT": "https://store.example",
        "OFFSITE_BUCKET": "tuvi-qa",
        "WRITER_URL": "https://writer.example/v1",
        "COMPOSE_PROFILES": "workers,recovery",
    }
    if "compose.readings.yaml" in files:
        # A worker that spends money does not start where nobody said which site this is.
        assert "APP_ENV" in render(*files, **env).stderr
        env["APP_ENV"] = "local"
    found = json.loads(render(*files, **env).stdout)
    # The database of the running site is found by this name and by nothing else.
    for name, volume in found["volumes"].items():
        assert volume["name"] == f"publicqa_{name}" and not volume.get("external")
    production = "compose.production.yaml" in files
    for name in ("api", "worker", "worker-monitor"):
        environment = found["services"][name]["environment"]["APP_ENV"]
        assert environment == ("production" if production else "local"), name
    backed_up = "compose.backup.yaml" in files
    assert {"backup", "restore"} <= set(found["services"]) or not backed_up
    assert ("backups" in found["volumes"]) is backed_up


def test_production_can_back_up_without_the_staff_area(tmp_path: Path) -> None:
    found = services(*BASE, "compose.backup.yaml", TUVI_SECRETS_DIR=str(tmp_path))
    backup = found["backup"]
    assert set(backup["networks"]) == {"backend"} and not backup.get("ports")
    assert {secret["source"] for secret in backup["secrets"]} == {"backup", "backup_key"}
    assert backup["restart"] == "unless-stopped" and backup["read_only"]
    # Its own opinion of its last success is all that tells an operator without a staff area.
    assert ".last-ok" in " ".join(backup["healthcheck"]["test"])
    assert "restore" not in found
    assert not {"ADMIN_ENABLED", "ACCOUNTS_ENABLED"} & set(found["api"]["environment"])


def test_production_can_take_tickets_without_accounts_or_staff(tmp_path: Path) -> None:
    found = services(*BASE, "compose.tickets.yaml", TUVI_SECRETS_DIR=str(tmp_path))
    api = found["api"]
    assert api["environment"]["APP_ENV"] == "production"
    assert api["environment"]["TICKETS_ENABLED"] == "1"
    assert not {"ADMIN_ENABLED", "ACCOUNTS_ENABLED"} & set(api["environment"])
    assert {secret["source"] for secret in api["secrets"]} >= {"api", "ticket_key"}
    assert {secret["source"] for secret in found["migrate"]["secrets"]} == {
        "migrator",
        "ticket_key",
    }


INVITED = (
    *BASE,
    "compose.accounts.yaml",
    "compose.google.yaml",
    "compose.backup.yaml",
    "compose.readings.yaml",
    "compose.writer.yaml",
    "compose.tickets.yaml",
    "compose.shop.yaml",
    "compose.reports.yaml",
    "compose.mail.yaml",
    "compose.invited.yaml",
)


def test_production_opens_to_invited_people_without_a_bank_or_staff(tmp_path: Path) -> None:
    env = {
        "TUVI_SECRETS_DIR": str(tmp_path),
        "APP_ENV": "production",
        "ACCOUNT_EMAILS": "one@example.com",
        "GOOGLE_CLIENT_ID": "qa",
        "SITE_URL": "https://tuvi.example",
        "WRITER_URL": "https://writer.example/v1",
        "MAIL_HOST": "mail.example",
        "MAIL_FROM": "bao@tuvi.example",
    }
    found = services(*INVITED, COMPOSE_PROFILES="workers", **env)
    api = found["api"]["environment"]
    assert api["SHOP_PRETEND"] == api["SHOP_ENABLED"] == api["MAIL_ENABLED"] == "1"
    assert "ADMIN_ENABLED" not in api
    assert api["ACCOUNT_EMAILS"] == found["worker-mail"]["environment"]["ACCOUNT_EMAILS"]
    assert "shop-worker" not in found
    workers = {name for name in found if name.startswith("worker")}
    assert workers == {
        "worker",
        "worker-monitor",
        "worker-readings",
        "worker-reports",
        "worker-mail",
    }
    for name in {"api", *workers}:
        assert found[name]["environment"]["APP_ENV"] == "production", name
        assert found[name]["restart"] == "unless-stopped", name
    assert not [name for name, one in found.items() if one.get("ports") and name != "edge"]


def test_only_the_edge_has_a_loopback_port(tmp_path: Path) -> None:
    found = services(*BASE, TUVI_SECRETS_DIR=str(tmp_path), APP_ENV="test")
    edge = found.pop("edge")
    (port,) = edge["ports"]
    assert port["host_ip"] == "127.0.0.1" and port["target"] == 8443
    assert all(not service.get("ports") for service in found.values())
    mounts = {mount["target"]: Path(mount["source"]).name for mount in edge["volumes"]}
    assert mounts == {
        "/etc/nginx/nginx.conf": "nginx.production.conf",
        "/etc/nginx/tuvi-http.conf": "nginx-http.conf",
        "/etc/nginx/tuvi-routes.conf": "nginx-routes.conf",
    }
    assert all(mount["read_only"] for mount in edge["volumes"])
    # Whatever the caller's shell exports.
    assert found["api"]["environment"]["APP_ENV"] == "production"
    assert "DEV_HTTP_ENABLED" not in found["api"]["environment"]
    for name in ("postgres", "redis", "api", "web"):
        assert found[name]["restart"] == "unless-stopped"
    assert edge["restart"] == "unless-stopped" and found["migrate"]["restart"] == "no"


def test_public_edge_asks_for_no_client_certificate_and_hides_status() -> None:
    conf = (ROOT / "ops/nginx.production.conf").read_text()
    assert "listen 8443 ssl;" in conf and "listen 8080" not in conf
    assert "ssl_verify_client" not in conf and "ssl_client_certificate" not in conf
    block = 'if ($uri ~ "^/(v1/)?internal/status$") { return 404 \'{"code":"NOT_FOUND"}\'; }'
    routes = "include /etc/nginx/tuvi-routes.conf;"
    assert conf.index(block) < conf.index(routes)
    assert "limit_req_zone $http_cf_connecting_ip zone=visitor:1m rate=20r/s;" in conf
    assert "limit_req zone=visitor burst=60 nodelay;" in conf
    # Errors may contain the raw request line, as in the other edge files.
    assert "error_log /dev/null;" in conf


def test_the_first_move_repeats_what_only_a_new_database_gets() -> None:
    guide = (ROOT / "ops/production.md").read_text(encoding="utf-8")
    move = guide.split("\n## Chuyển bản thử cũ sang production")[1].split("\n## ")[0]
    lines = (ROOT / "db/bootstrap.sql").read_text(encoding="utf-8").splitlines()
    # The site to be moved has those of tuvi_api.
    missing = [line for line in lines if "SET log_" in line and "tuvi_api" not in line]
    assert len(missing) == 4
    for line in missing:
        assert f'-c "{line.rstrip(";")}"' in move, line


def test_no_command_in_the_guide_carries_what_somebody_wrote() -> None:
    guide = (ROOT / "ops/production.md").read_text(encoding="utf-8")
    commands = [line for line in guide.splitlines() if "db.tickets " in line and "dc run" in line]
    assert {line.split("db.tickets ")[1].split()[0] for line in commands} == {
        "list",
        "show",
        "answer",
        "erase",
    }
    assert not [line for line in commands if '"' in line or "'" in line]


def test_tunnel_dials_out_and_reaches_only_the_edge(tmp_path: Path) -> None:
    ingress = tmp_path / "tunnel.yml"
    ingress.write_text("ingress: []\n")
    env = {"TUVI_SECRETS_DIR": str(tmp_path)}
    missing = render(*BASE, "compose.tunnel.yaml", **env)
    assert missing.returncode != 0 and "TUVI_TUNNEL_CONFIG" in missing.stderr
    found = services(*BASE, "compose.tunnel.yaml", TUVI_TUNNEL_CONFIG=str(ingress), **env)
    tunnel = found["tunnel"]
    assert "@sha256:" in tunnel["image"]
    assert not tunnel.get("ports") and set(tunnel["networks"]) == {"frontend"}
    assert tunnel["read_only"] and tunnel["cap_drop"] == ["ALL"]
    assert tunnel["user"] == "65532:65532" and not tunnel.get("privileged")
    assert {secret["source"] for secret in tunnel["secrets"]} == {"tunnel", "tls_ca"}
    (mount,) = tunnel["volumes"]
    assert (mount["source"], mount["read_only"]) == (str(ingress), True)
    assert tunnel["depends_on"]["edge"]["condition"] == "service_healthy"
    # Database, cache and API stay on the internal network, out of reach of the connector.
    for name in ("postgres", "redis", "api"):
        assert set(found[name]["networks"]) == {"backend"}
