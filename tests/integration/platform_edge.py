"""Exercise the S00 edge only on a new loopback test project."""

import json
import re
import ssl
import time
from base64 import b64encode
from collections.abc import Callable
from http.client import HTTPSConnection
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

STATIC = "/_next/static/"


class Edge:
    def __init__(self, address: str, directory: Path, build: str):
        self.address = address
        self.build = build
        tls = directory / "tls"
        self.anonymous = ssl.create_default_context(cafile=str(tls / "ca.crt"))
        self.client = ssl.create_default_context(cafile=str(tls / "ca.crt"))
        self.client.load_cert_chain(tls / "client.crt", tls / "client.key")
        self.tokens = {}
        for role in ("admin", "viewer"):
            password = (directory / f"status_{role}").read_bytes().strip()
            self.tokens[role] = b64encode(role.encode() + b":" + password).decode()

    def check(
        self,
        path: str,
        expected: int | Literal["upstream_error"],
        role: str = "admin",
        *,
        certificate: bool = True,
    ) -> bytes:
        provided = str(uuid4())
        headers = {"X-Request-ID": provided, "X-User": "admin", "Cookie": "test=qa-private-marker"}
        if role and path.startswith("/v1"):
            headers["Authorization"] = "Basic " + self.tokens[role]
        conn = HTTPSConnection(
            self.address, context=self.client if certificate else self.anonymous, timeout=5
        )
        start = time.monotonic()
        try:
            conn.request("GET", path, headers=headers)
            response = conn.getresponse()
            body = response.read()
            elapsed = time.monotonic() - start
            if expected == "upstream_error":
                errors = {502: "BAD_GATEWAY", 504: "GATEWAY_TIMEOUT"}
                assert response.status in errors, (path, response.status)
                assert response.headers.get_content_type() == "application/json"
                if json.loads(body) != {"code": errors[response.status]}:
                    raise AssertionError("Unexpected proxy error payload")
            else:
                assert response.status == expected, (path, response.status, expected)
            rid = response.getheader("X-Request-ID", "")
            assert str(UUID(rid)) == rid and provided != rid
            self.last_id = rid
            self.last_elapsed = elapsed
            kept = response.getheader("Cache-Control", "")
            if not path.startswith(STATIC):
                assert kept == "no-store"
            elif expected == 200:
                assert kept == "public, max-age=31536000, immutable", (path, kept)
            else:
                assert "no-store" in kept, (path, kept)
            if expected == 401:
                assert response.getheader("WWW-Authenticate") == 'Basic realm="tuvi-internal"'
                assert json.loads(body) == {"code": "UNAUTHENTICATED"}
            if expected == 403:
                assert json.loads(body) == {"code": "FORBIDDEN"}
            if path == "/health/ready":
                assert elapsed < 2
                if expected == 503:
                    assert response.getheader("Retry-After") == "5"
                    assert json.loads(body)["status"] == "not_ready"
                else:
                    assert json.loads(body) == {"status": "ready"}
            if expected == 200 and path == "/health/live":
                assert json.loads(body) == {"status": "alive"}
            if expected == 200 and path == "/v1/internal/status":
                assert json.loads(body)["build"] == {"commit": self.build, "environment": "test"}
            print(path.split("?")[0], response.status, rid, f"{elapsed:.3f}s", flush=True)
            return body
        finally:
            conn.close()

    def measure_ready(self) -> None:
        """Sequential loopback sample with a fresh TLS connection per request."""
        samples = []
        for _ in range(20):
            self.check("/health/ready", 200)
            samples.append(self.last_elapsed * 1000)
        print(f"Ready: 20/20 HTTP 200, nearest-rank P95 {sorted(samples)[18]:.2f} ms", flush=True)

    def files(self) -> None:
        """A file named after its content may be kept. The page, and a file that is not there, not."""
        page = self.check("/", 200, role="").decode()
        found = sorted(set(re.findall(STATIC + r"[a-zA-Z0-9._/~-]+[.](?:js|css)", page)))
        assert {name.rsplit(".", 1)[1] for name in found} == {"js", "css"}, found
        for name in found:
            assert self.check(name, 200, role="")
        self.check(STATIC + "chunks/missing.js", 404, role="")

    def permissions(self) -> None:
        for path in ("/internal/status", "/v1/internal/status"):
            self.check(path, 403, role="", certificate=False)
        self.check("/v1/internal/status?qa-private-marker", 401, role="")
        self.check("/v1/internal/status", 403, role="viewer")
        self.check("/v1/internal/status", 200)


def verify_logs(logs: str, secrets: list[str], rid: str = "", build: str = "") -> None:
    forbidden = [
        "basic ",
        "authorization:",
        "cookie:",
        "incorrect",
        "qa-private-marker",
        "private key",
        "postgresql://",
        "postgresql+",
        "redis://",
        "rediss://",
        b64encode(b"admin:incorrect").decode(),
        *secrets,
    ]
    lowered = logs.lower()
    if any(value.lower() in lowered for value in forbidden):
        raise AssertionError("Sensitive value logged")
    if not rid:
        return
    matched = []
    for line in logs.splitlines():
        if rid not in line:
            continue
        item = json.loads(line)
        if item.get("request_id") != rid or item.get("status_code") != 200:
            raise AssertionError("Incorrect log correlation")
        service = item.get("service")
        if service == "tuvi-api" and (
            item.get("route") != "/health/live" or item.get("build") != build
        ):
            raise AssertionError("Unexpected API route or build")
        matched.append(service)
    if sorted(matched) != ["edge", "tuvi-api"]:
        raise AssertionError("Missing or duplicate request log")
    print("Filtered logs, correlated edge and API", rid, flush=True)


def rollback(
    run: Callable[..., str],
    compose: Callable[..., str],
    edge: Edge,
    project: str,
    folder: Path,
    check_logs: Callable[[], None],
) -> None:
    """Replace a good API with an intentionally misconfigured test image, then revert."""

    def image() -> str:
        return run("docker", "inspect", "-f", "{{.Image}}", compose("ps", "-q", "api"))

    edge.check("/health/ready", 200)
    good = image()
    tag = project + "-api:unready"
    context = folder / "rollback"
    context.mkdir()
    (context / "Dockerfile").write_text(f"FROM {project}-api:latest\nENV DB_HOST=127.0.0.1\n")
    run("docker", "build", "--network=none", "-t", tag, str(context), timeout=180)
    candidate = run("docker", "image", "inspect", "-f", "{{.Id}}", tag)
    assert candidate != good
    override = folder / "fault.yaml"
    override.write_text(json.dumps({"services": {"api": {"image": tag}}}))
    replace = ("up", "-d", "--no-build", "--no-deps", "--pull", "never", "--wait", "api")
    check_logs()
    try:
        compose("-f", str(override), *replace)
        assert image() == candidate
        edge.check("/health/live", 200)
        assert json.loads(edge.check("/health/ready", 503))["code"] == "DEPENDENCY_UNAVAILABLE"
        check_logs()
    finally:
        started = time.monotonic()
        compose(*replace)
        assert image() == good
        edge.check("/health/ready", 200)
    print("Rollback", candidate, "->", good, f"{time.monotonic() - started:.3f}s", flush=True)
