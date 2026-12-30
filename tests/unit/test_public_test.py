"""Public test overlay: a TLS edge without client certificates behind a tunnel connector."""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = ("compose.yaml", "compose.web.yaml", "compose.edge.yaml", "compose.public-test.yaml")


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


def test_only_the_edge_has_a_loopback_port(tmp_path: Path) -> None:
    found = services(*BASE, TUVI_SECRETS_DIR=str(tmp_path), APP_ENV="staging")
    edge = found.pop("edge")
    (port,) = edge["ports"]
    assert port["host_ip"] == "127.0.0.1" and port["target"] == 8443
    assert all(not service.get("ports") for service in found.values())
    mounts = {mount["target"]: Path(mount["source"]).name for mount in edge["volumes"]}
    assert mounts == {
        "/etc/nginx/nginx.conf": "nginx.public-test.conf",
        "/etc/nginx/tuvi-http.conf": "nginx-http.conf",
        "/etc/nginx/tuvi-routes.conf": "nginx-routes.conf",
    }
    assert all(mount["read_only"] for mount in edge["volumes"])
    # The guest routes answer only in local or test, whatever the caller's shell exports.
    assert found["api"]["environment"]["APP_ENV"] == "test"
    assert "DEV_HTTP_ENABLED" not in found["api"]["environment"]
    for name in ("postgres", "redis", "api", "web"):
        assert found[name]["restart"] == "unless-stopped"
    assert edge["restart"] == "unless-stopped" and found["migrate"]["restart"] == "no"


def test_public_edge_asks_for_no_client_certificate_and_hides_status() -> None:
    conf = (ROOT / "ops/nginx.public-test.conf").read_text()
    assert "listen 8443 ssl;" in conf and "listen 8080" not in conf
    assert "ssl_verify_client" not in conf and "ssl_client_certificate" not in conf
    block = 'if ($uri ~ "^/(v1/)?internal/status$") { return 404 \'{"code":"NOT_FOUND"}\'; }'
    routes = "include /etc/nginx/tuvi-routes.conf;"
    assert conf.index(block) < conf.index(routes)
    assert "limit_req_zone $http_cf_connecting_ip zone=visitor:1m rate=20r/s;" in conf
    assert "limit_req zone=visitor burst=60 nodelay;" in conf
    # Errors may contain the raw request line, as in the other edge files.
    assert "error_log /dev/null;" in conf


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
