"""S07 wiring: customer routes pass the edge, and the images hold what the new code imports."""

import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

from src.application.reading import reading_key

ROOT = Path(__file__).resolve().parents[2]
SPEC = yaml.safe_load((ROOT / "contracts/openapi.yaml").read_text(encoding="utf-8"))
IDENT = "65318b4c-9354-43ab-9b32-93c196c39a25"
METHODS = ("get", "post", "put", "patch", "delete")


def edge() -> tuple[list[str], list[tuple[str, str]]]:
    """The allowed "METHOD:path" rules and the locations with their bodies."""
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    routes = (ROOT / "ops/nginx-routes.conf").read_text(encoding="utf-8")
    block = maps.split("$allowed_method {")[1].split("}\nmap")[0]
    rules = [
        line.split()[0].strip(chr(34))
        for line in block.splitlines()
        if line.strip().endswith(" 1;")
    ]
    places = re.findall(r"location (~|=) (\S+) \{(.*?)(?=\n    location |\Z)", routes, re.DOTALL)
    return rules, [
        (path if kind == "~" else f"^{re.escape(path)}$", body) for kind, path, body in places
    ]


def test_edge_reaches_every_customer_operation() -> None:
    rules, places = edge()
    paths = [path for path in SPEC["paths"] if not path.startswith(("/v1/admin/", "/health/"))]
    assert len(paths) > 20
    for path in paths:
        concrete = (
            path.replace("{id}", IDENT)
            .replace("{slug}", "huong-dan")
            .replace("{tool}", "van-han" if "/profiles/" in path else "lich-thang")
        )
        body = next((body for pattern, body in places if re.search(pattern, concrete)), None)
        assert body is not None, path
        # What the browser sends to say who it is depends on the route, never on the client.
        named = {name for item in SPEC["paths"][path].values() for name in str(item).split("'")}
        if "guestSession" in named and "accountSession" not in named:
            assert "$guest_cookie" in body, path
        if "accountSession" in named:
            assert "$account_cookie" in body, path
            # A ticket may come from a guest too. The API holds those to HTTPS by itself.
            assert "$scheme != https" in body or "guestSession" in named, path
        for method in METHODS:
            line = f"{method.upper()}:{concrete}"
            passes = any(re.search(r[1:], line) if r[0] == "~" else r == line for r in rules)
            assert passes == (method in SPEC["paths"][path] or method == "get"), line


def test_a_malformed_chart_id_never_reaches_the_api_as_typed() -> None:
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    block = maps.split("$chart_part {")[1].split("}\n")[0]
    (rule,) = re.findall(r"~(\S+) \$uri;", block)
    for part in ("periods", "overview", "map"):
        assert re.search(rule, f"/v1/charts/{IDENT}/{part}")
    for wrong in ("x/overview", f"{IDENT}/overview/x", f"{IDENT}/birth", f"{IDENT}%2f/overview"):
        assert not re.search(rule, f"/v1/charts/{wrong}")


def test_the_edge_hands_over_the_key_of_a_reading_and_of_a_question() -> None:
    """Without it a second click would be a second job."""
    _, places = edge()
    for path in ("/v1/readings", f"/v1/threads/{IDENT}/messages"):
        (body,) = [body for pattern, body in places if re.search(pattern, path)]
        assert "proxy_set_header Idempotency-Key $http_idempotency_key;" in body


def test_the_reading_worker_holds_nothing_it_does_not_need() -> None:
    config = yaml.safe_load((ROOT / "compose.readings.yaml").read_text(encoding="utf-8"))
    ((name, service),) = config["services"].items()
    # The database password of its role and the key of readings. No key that opens a profile.
    assert service["secrets"] == ["worker", "reading_key"]
    assert service["command"] == ["python", "-m", "apps.worker.readings"]
    assert service["read_only"] is True and service["cap_drop"] == ["ALL"]
    assert "ports" not in service and service["networks"] == ["backend"]
    base = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))["services"]
    assert name not in base and service["image"] == base["worker-monitor"]["image"]
    public = (ROOT / "compose.production.yaml").read_text(encoding="utf-8")
    assert "compose.readings.yaml" not in public


def test_only_the_reading_worker_reaches_a_real_model() -> None:
    config = yaml.safe_load((ROOT / "compose.writer.yaml").read_text(encoding="utf-8"))
    assert set(config["services"]) == {"api", "worker-readings"}
    # The API only needs to know that the models may be chosen.
    assert config["services"]["api"] == {"environment": {"WRITER_ENABLED": "1"}}
    worker = config["services"]["worker-readings"]
    assert worker["networks"] == ["writer"] and worker["secrets"] == ["writer_key"]
    assert worker["environment"]["WRITER_ENABLED"] == "1"
    # The repository is public. Where the calls go is told to the server, not written down.
    assert worker["environment"]["WRITER_URL"].startswith("${WRITER_URL:?")
    public = (ROOT / "compose.production.yaml").read_text(encoding="utf-8")
    assert "compose.writer.yaml" not in public


def test_add_s07_derives_the_reading_key(tmp_path: Path) -> None:
    folder = tmp_path / "secrets"
    script = [sys.executable, str(ROOT / "ops/scripts/init-secrets.py")]
    env = os.environ | {"TUVI_SECRETS_DIR": str(folder)}

    def run(*args: str, code: int = 0) -> None:
        done = subprocess.run(
            [*script, *args], env=env, check=False, capture_output=True, timeout=30
        )
        assert done.returncode == code, done.stderr

    run()
    # It opens readings of saved profiles, so the key of profiles comes first.
    run("--add-s07", code=2)
    run("--add-s05")
    profile_key = (folder / "profile_key").read_text().strip()
    for _ in range(2):
        run("--add-s07")
        assert (folder / "reading_key").read_text() == reading_key(profile_key) + "\n"
    # Another key would make every waiting reading unreadable. Say so instead of starting.
    (folder / "reading_key").chmod(0o600)
    (folder / "reading_key").write_text("0" * 64 + "\n")
    run("--add-s07", code=2)


def test_add_writer_takes_the_key_from_a_pipe(tmp_path: Path) -> None:
    folder, key = tmp_path / "secrets", "sk-thu-" + "0123456789abcdef" * 3
    script = [sys.executable, str(ROOT / "ops/scripts/init-secrets.py")]
    env = os.environ | {"TUVI_SECRETS_DIR": str(folder)}

    def run(*args: str, given: str = "", code: int = 0) -> None:
        done = subprocess.run(
            [*script, *args], env=env, input=given, text=True, capture_output=True, timeout=30
        )
        assert done.returncode == code, done.stderr
        assert key not in done.stdout + done.stderr

    run()
    for wrong in ("", "ngắn\n", key + " " + key):
        run("--add-writer", given=wrong, code=2)
        assert not (folder / "writer_key").exists()
    for _ in range(2):
        run("--add-writer", given=f" {key} \n")
        assert (folder / "writer_key").read_text() == key + "\n"
    # A new key never replaces the old one without a word.
    run("--add-writer", given=key[::-1], code=2)
    assert (folder / "writer_key").read_text() == key + "\n"


def test_images_hold_every_module_the_api_imports() -> None:
    """.dockerignore lists files one by one, so a new module is easy to forget."""
    kept = [
        line[1:]
        for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.startswith("!")
    ]
    found = subprocess.run(
        [
            ".venv/bin/python",
            "-c",
            "import sys, apps.api.main, apps.worker.celery_app, apps.worker.mail,"
            "apps.worker.readings, apps.worker.reports, apps.worker.shop, db.knowledge, db.migrate, db.tickets;"
            "print(*{m.__file__ for m in sys.modules.values() if getattr(m, '__file__', None)}, sep='\\n')",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.splitlines()
    own = [
        Path(name).relative_to(ROOT)
        for name in found
        if name.startswith(str(ROOT)) and "/.venv/" not in name
    ]
    assert len(own) > 30
    for module in own:
        assert any(module.full_match(pattern) for pattern in kept), module
