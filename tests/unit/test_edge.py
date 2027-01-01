"""S00.08 local HTTPS overlay and per-project mTLS material, without the Docker daemon."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_only_edge_publishes_a_loopback_port(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            os.devnull,
            "-p",
            "edgeqa",
            "-f",
            "compose.yaml",
            "-f",
            "compose.web.yaml",
            "-f",
            "compose.edge.yaml",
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
        },
        text=True,
        capture_output=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr
    config = json.loads(result.stdout)
    services = config["services"]
    edge = services.pop("edge")
    assert all(not service.get("ports") for service in services.values())
    assert set(services["web"]["networks"]) == {"backend"}
    assert set(edge["networks"]) == {"frontend", "backend"}
    (port,) = edge["ports"]
    assert port["host_ip"] == "127.0.0.1" and port["target"] == 8443 and not port.get("published")
    assert "@sha256:" in edge["image"]
    assert edge["user"] == "10001:10001" and edge["read_only"] and not edge.get("privileged")
    assert edge["cap_drop"] == ["ALL"]
    assert len(edge["volumes"]) == 3
    assert all(m["read_only"] for m in edge["volumes"])
    assert {m["source"] for m in edge["volumes"]} == {
        str(ROOT / "ops" / name) for name in ("nginx.conf", "nginx-http.conf", "nginx-routes.conf")
    }
    files = {config["secrets"][secret["source"]]["file"] for secret in edge["secrets"]}
    assert files == {
        str(tmp_path / "tls" / name) for name in ("ca.crt", "server.crt", "server.key")
    }
    for service in services.values():
        for secret in service.get("secrets", []):
            assert config["secrets"][secret["source"]]["file"] not in files


def issue(folder: Path, environment: str = "test") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "ops/scripts/init-tls.py"],
        cwd=ROOT,
        env={"PATH": os.environ["PATH"], "TUVI_SECRETS_DIR": str(folder), "APP_ENV": environment},
        text=True,
        capture_output=True,
        timeout=20,
    )


def test_local_certificates_and_no_replacement(tmp_path: Path) -> None:
    result = issue(tmp_path)
    assert result.returncode == 0, result.stderr
    tls = tmp_path / "tls"
    assert {f.name for f in tls.iterdir()} == {
        "ca.crt",
        "server.crt",
        "server.key",
        "client.crt",
        "client.key",
    }
    assert tls.stat().st_mode & 0o077 == 0
    assert (tls / "client.key").stat().st_mode & 0o077 == 0
    assert "PRIVATE KEY" not in result.stdout + result.stderr
    original = {f.name: f.read_bytes() for f in tls.iterdir()}
    assert issue(tmp_path).returncode != 0
    assert original == {f.name: f.read_bytes() for f in tls.iterdir()}
    for role in ("server", "client"):
        verify = ["openssl", "verify", "-CAfile", "ca.crt", "-purpose", "ssl" + role]
        leaf = role + ".crt"
        subprocess.run([*verify, leaf], cwd=tls, check=True)
        other = "client.crt" if role == "server" else "server.crt"
        assert subprocess.run([*verify, other], cwd=tls, capture_output=True).returncode != 0
    for kind, host in [("-verify_ip", "127.0.0.1"), ("-verify_hostname", "localhost")]:
        subprocess.run(
            ["openssl", "verify", "-CAfile", "ca.crt", kind, host, "server.crt"],
            cwd=tls,
            check=True,
        )


@pytest.mark.parametrize("case", ["shared", "link", "production"])
def test_refuse_non_local_or_unsafe_tls_directory(tmp_path: Path, case: str) -> None:
    folder = tmp_path / "secrets"
    folder.mkdir(mode=0o700)
    if case == "link":
        folder = tmp_path / "link"
        folder.symlink_to(tmp_path / "secrets")
    elif case == "shared":
        folder.chmod(0o755)
    result = issue(folder, "production" if case == "production" else "local")
    assert result.returncode != 0 and "init-tls:" in result.stderr
    assert not (folder / "tls").exists()


def test_correlate_only_matching_edge_and_api_logs() -> None:
    from tests.integration.platform_edge import verify_logs

    entry = {"request_id": "example", "status_code": 200}
    edge = json.dumps(dict(entry, service="edge"))
    api = json.dumps(dict(entry, service="tuvi-api", route="/health/live", build="abc"))
    logs = edge + "\n" + api
    verify_logs(logs, ["secret"], "example", "abc")
    for invalid in (
        edge,
        api,
        logs + "\n" + api,
        logs.replace("/health/live", "/health/ready"),
        logs.replace("abc", "stale"),
        logs.replace("200", "503"),
        logs + "\nsecret",
        logs + "\nredis://",
    ):
        with pytest.raises(AssertionError):
            verify_logs(invalid, ["secret"], "example", "abc")


def test_preview_edge_boundary() -> None:
    config = edge_config()
    assert 'map "$request_method:$uri" $allowed_method' in config
    assert "POST:/v1/charts/preview 1;" in config
    assert "POST:/v1/charts/preview/delete 1;" in config
    # Guest chart, S05 account, S06 staff commands, S08 tickets, the tools, shared links and the S09 payment gateway
    # are the only routes that forward a body, and the return from Google.
    assert config.count("proxy_pass_request_body on;") == 8
    assert config.count("client_max_body_size 8k;") == 6
    assert "client_max_body_size 8k;" in config
    assert "proxy_set_header X-Tuvi-Preview $http_x_tuvi_preview;" in config
    assert "proxy_set_header Cookie $guest_cookie;" in config
    assert "$http_cookie" not in config
    assert "!src/domain/*.py" in (ROOT / ".dockerignore").read_text()
    assert "/opt/tuvi/crypto.sql" in (ROOT / "compose.yaml").read_text()


def test_chart_edge_boundary() -> None:
    config = edge_config()
    assert "POST:/v1/charts 1;" in config
    assert "proxy_set_header Idempotency-Key $http_idempotency_key;" in config
    assert "location ~ ^/v1/charts(/preview(/delete)?)?$" in config
    assert "location ~ ^/v1/charts/[^/]+$" in config
    assert "default /v1/charts/invalid;" in config
    assert "proxy_pass http://$api$chart_path;" in config
    assert config.count("proxy_set_header Cookie $guest_cookie;") == 3
    # Three guest chart locations, two S05 account locations, the S06 staff location, tickets, tools, shares and the
    # S09 payment gateway, and the return from Google.
    assert config.count("proxy_set_header X-Forwarded-Proto $scheme;") == 11
    # Four of those, and inside one of them the export of a profile and the reports.
    assert config.count('if ($scheme != https) { return 403 \'{"code":"FORBIDDEN"}\'; }') == 6
    assert "CHART_ENABLED: ${CHART_ENABLED:-1}" in (ROOT / "compose.yaml").read_text()


def test_only_the_export_of_a_profile_and_reports_may_take_long() -> None:
    routes = (ROOT / "ops/nginx-routes.conf").read_text()
    assert routes.count("proxy_read_timeout 30s;") == 1
    # Once for the reports below, once for the return from Google.
    assert routes.count("proxy_read_timeout 12s;") == 2
    (outer,) = re.findall(r"    location ~ \^/v1/\(auth\S+ \{\n(.*?)\n    \}\n", routes, re.DOTALL)
    inner = re.findall(r"        location ~ (\S+) \{\n(.*?)\n        \}\n", outer, re.DOTALL)
    ident = "00000000-0000-4000-8000-000000000003"
    profile, report = f"/v1/profiles/{ident}", f"/v1/reports/{ident}"
    slow = [
        [f"{profile}/export"],
        ["/v1/reports", f"{report}/resume", f"{report}/download"],
    ]
    quick = [profile, report, f"{report}/mail"]
    quick += [f"{profile}/{end}" for end in ("deletion", "readings", "reports", "export/x")]
    assert len(inner) == len(slow)
    for (path, _), mine in zip(inner, slow, strict=True):
        found = [uri for uri in [*slow[0], *slow[1], *quick] if re.search(path, uri)]
        assert found == mine
    # Inside the location of the profiles they keep the headers and the size of the body. Nginx
    # hands down neither these conditions nor where to pass the request.
    https = 'if ($scheme != https) { return 403 \'{"code":"FORBIDDEN"}\'; }'
    onward = "proxy_pass http://$api$uri;"
    assert [[line.strip() for line in body.splitlines()] for _, body in inner] == [
        [https, "proxy_read_timeout 30s;", onward],
        [https, "proxy_read_timeout 12s;", "proxy_max_temp_file_size 0;", onward],
    ]


def test_edge_redirects_plain_http_only_to_a_loopback_origin() -> None:
    config = edge_config()
    assert r"~^GET:(localhost|127\.0\.0\.1):[0-9]+$" in config
    assert "error_page 497 = @https_required;" in config
    assert "return 307 https://$loopback_redirect/;" in config


def edge_config() -> str:
    return "\n".join(
        (ROOT / "ops" / name).read_text()
        for name in ("nginx.conf", "nginx-http.conf", "nginx-routes.conf")
    )


def test_dev_overlay_exposes_only_http_loopback() -> None:
    command = ["docker", "compose", "--env-file", os.devnull]
    for file in ("compose.yaml", "compose.web.yaml", "compose.edge.yaml", "compose.dev-http.yaml"):
        command.extend(["-f", file])
    result = subprocess.run(
        [*command, "config", "--format", "json"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        timeout=20,
        env={**os.environ, "APP_ENV": "production"},
    )
    services = json.loads(result.stdout)["services"]
    edge = services.pop("edge")
    (port,) = edge["ports"]
    assert (port["host_ip"], port["target"], port["published"]) == ("127.0.0.1", 8080, "8080")
    assert not edge.get("secrets")
    assert all(not service.get("ports") for service in services.values())
    assert services["api"]["environment"]["APP_ENV"] == "local"
    assert services["api"]["environment"]["DEV_HTTP_ENABLED"] == "1"


def test_a_pattern_with_braces_is_quoted() -> None:
    """Nginx reads a bare brace as the start of a block and does not start at all."""
    for name in ("nginx-http.conf", "nginx-routes.conf"):
        for line in (ROOT / "ops" / name).read_text().splitlines():
            bare = re.sub(r"\"[^\"]*\"|'[^']*'|#.*", "", line)
            assert not re.search(r"\{\d", bare), f"{name}: {line}"
