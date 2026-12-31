"""S06. A rule set is released after the machine check, rolled back, then the database is lost and restored."""

import json
import re
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import uuid4

from src.application.staff import totp
from src.domain.rulesets import BUILTIN
from tests.integration.accounts import PASSWORD, Client, sign_up
from tests.integration.content import fixture_sql
from tests.integration.platform_edge import Edge

ROOT = Path(__file__).resolve().parents[2]
ADMIN = "/v1/admin"
PEOPLE = {name: f"{name}@example.test" for name in ("boss", "editor", "guest")}
VERSION = "sach-thu-01"
STORE = "/var/lib/postgresql/data"
OFFSITE = ("python", "-I", "/opt/tuvi/offsite.py")
SCRIPT = ("bash", "/opt/tuvi/backup.sh")


def exercise_admin(
    run: Callable[..., str],
    compose: Callable[..., str],
    edge: Edge,
    phase: Callable[[str], None],
    healthy: Callable[[], None],
    private: list[str],
    directory: Path,
) -> None:
    sql = fixture_sql(compose)
    clients = {name: Client(edge) for name in PEOPLE}
    boss, guest = clients["boss"], clients["guest"]
    private.extend([PASSWORD, *PEOPLE.values()])
    for name, email in PEOPLE.items():
        sign_up(clients[name], sql, email, private)

    # Nobody is staff until the server says so.
    boss.request("GET", ADMIN + "/me", 403)
    bootstrap(compose)
    enrol(boss, private, directory / "boss_totp")
    body = {"email": PEOPLE["editor"], "roles": ["editor"], "reason": "Bộ thử S06"}
    boss.request("PUT", ADMIN + "/staff", 200, body)
    guest.request("GET", ADMIN + "/me", 403)
    guest.request("GET", ADMIN + "/releases", 403)
    Client(edge).request("GET", ADMIN + "/me", 401)
    edge.check(ADMIN + "/me", 403, role="", certificate=False)

    # A customer saves two charts under the built-in rules. One is deleted later.
    # 1992 is a Nhâm year, the row the release changes.
    birth = json.loads((ROOT / "contracts/examples/preview-solar.json").read_text())
    birth |= {"date": "1992-08-15"}
    private.append(birth["date"])
    for purpose in ("profile_storage", "marketing"):
        choice = {"purpose": purpose, "granted": True}
        guest.request("PUT", "/v1/me/consents", 200, choice)
    kept, removed = (save(guest, birth, name, private) for name in ("Hồ sơ giữ", "Hồ sơ xóa"))
    original = guest.request("GET", f"/v1/profiles/{kept}", 200)["chart"]
    assert original["rules_version"] == BUILTIN.version

    # The browser drafts as the editor and publishes as the admin once the worker passed it.
    phase("admin-draft")
    phase("admin-publish")
    released = preview(guest, birth)
    assert released["rules_version"] == VERSION
    guest.request("POST", "/v1/charts/preview/delete", 200, {"preview_id": released["preview_id"]})
    assert guest.request("GET", f"/v1/profiles/{kept}", 200)["chart"] == original
    changed = save(guest, birth, "Hồ sơ bản mới", private)
    new = guest.request("GET", f"/v1/profiles/{changed}", 200)["chart"]
    assert (khoa(original), khoa(new)) == ("Thiên Phủ", "Tả Phù")

    phase("admin-rollback")
    assert preview(guest, birth)["rules_version"] == BUILTIN.version
    # Rolling back moves a pointer. Charts cast with the withdrawn version stay as they were.
    assert guest.request("GET", f"/v1/profiles/{changed}", 200)["chart"] == new

    # Backup first, then a deletion the backup does not know about.
    compose("exec", "-T", "backup", *SCRIPT, "backup", timeout=120)
    archives = compose("exec", "-T", "backup", "ls", STORE).split()
    archive = max(name for name in archives if name.endswith(".dump.gpg"))
    head = compose("exec", "-T", "backup", "sh", "-c", f"head -c 5 {STORE}/{archive} | od -An -tx1")
    assert bytes.fromhex(head) != b"PGDMP"
    body = {"password": PASSWORD}
    guest.request("DELETE", f"/v1/profiles/{removed}", 202, body)
    wait(lambda: removed in compose("exec", "-T", "backup", "cat", f"{STORE}/deletions.csv"), 90)

    # The list travels on its own, so a deletion is away from this server within seconds too.
    def away() -> bool:
        listed = compose("exec", "-T", "backup", "sha256sum", f"{STORE}/deletions.csv")[:12]
        found = compose("exec", "-T", "offsite", *OFFSITE, "list")
        return archive in found and f"-{listed}.csv" in found

    wait(away, 60)
    assert "NOT" not in compose("exec", "-T", "offsite", *OFFSITE, "locks")
    path = ADMIN + "/metrics?days=7"
    wait(lambda: bool(boss.request("GET", path, 200)["operations"]["offsite"]), 90)
    phase("admin-operations")
    metrics = boss.request("GET", ADMIN + "/metrics?days=7", 200)
    assert metrics["operations"]["backup"]["ok"] and metrics["operations"]["drill"]["ok"]
    assert metrics["operations"]["offsite"]["ok"]
    assert metrics["alerts"] == [] and metrics["requests"]["errors"] == 0, metrics["alerts"]
    trail = boss.request("GET", ADMIN + "/audit", 200)["items"]
    actions = [item["action"] for item in trail]
    for action in ("release.create", "release.publish", "release.rollback"):
        assert action in actions
    session = dict(guest.cookies)

    # Lose the database and the archives next to it, as with a lost server. Only the bucket and
    # the secret files remain.
    volumes = json.loads(compose("config", "--format", "json"))["volumes"]
    lost = [volumes[name]["name"] for name in ("pgdata", "backups", "offsite_state")]
    assert all(re.fullmatch(r"tuviqa[0-9a-f]{32}_[a-z_]+", name) for name in lost)
    started = time.monotonic()
    # The edge keeps its loopback port and answers with an error meanwhile.
    compose("stop", "api", "worker", "worker-monitor", "backup", "offsite", timeout=120)
    edge.check("/v1/internal/status", "upstream_error")
    compose("rm", "-sf", "postgres", "backup", "offsite", timeout=60)
    run("docker", "volume", "rm", *lost)
    compose("up", "-d", "--wait", "--no-deps", "postgres", timeout=120)
    fetched = compose("--profile", "recovery", "run", "--rm", "--no-deps", "-T", "offsite-fetch")
    print(fetched, flush=True)
    assert archive in fetched and "1 known deletions" in fetched
    restore = ("run", "--rm", "--no-deps", "-T", "restore", "restore", archive)
    report = compose("--profile", "recovery", *restore, timeout=300)
    print(report, flush=True)
    # Three people, three profiles at backup time and one removed again by the list.
    assert "reapplied=1 staff_revoked=2" in report and "accounts=3 profiles=2" in report
    try:
        compose("--profile", "recovery", *restore, timeout=60)
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError("A second restore overwrote a server that already has data")
    compose(
        "up", "-d", "--wait", "api", "worker", "worker-monitor", "backup", "offsite", timeout=180
    )
    healthy()
    print("Restored and serving after", round(time.monotonic() - started, 1), "s", flush=True)

    # Old sessions and rights are gone. People sign in again with the same password.
    guest.request("GET", "/v1/me", 401)
    assert session["tuvi_session"]
    guest.request("POST", "/v1/sessions", 200, {"email": PEOPLE["guest"], "password": PASSWORD})
    assert guest.request("GET", f"/v1/profiles/{kept}", 200)["chart"] == original
    assert guest.request("GET", f"/v1/profiles/{changed}", 200)["chart"] == new
    guest.request("GET", f"/v1/profiles/{removed}", 404)
    # Withdrawals made after the backup are unknown, so optional consents are asked again.
    choices = guest.request("GET", "/v1/me/consents", 200)["choices"]
    assert choices == {"profile_storage": True, "ai_processing": False, "marketing": False}
    assert guest.request("GET", f"/v1/profiles/{removed}/deletion", 200)["status"] == "completed"
    assert preview(guest, birth)["rules_version"] == BUILTIN.version
    boss.request("POST", "/v1/sessions", 200, {"email": PEOPLE["boss"], "password": PASSWORD})
    boss.request("GET", ADMIN + "/me", 403)
    bootstrap(compose)
    assert boss.request("GET", ADMIN + "/me", 200)["mfa"] == "enrol"
    enrol(boss, private, directory / "boss_totp")
    items = boss.request("GET", ADMIN + "/releases", 200)["items"]
    assert [(item["version"], item["state"]) for item in items] == [(VERSION, "retired")]
    restored = boss.request("GET", ADMIN + "/audit", 200)["items"]
    assert "release.rollback" in [item["action"] for item in restored]
    # A new account proves the test mailbox, left out of archives, exists again.
    late = Client(edge)
    sign_up(late, sql, "late@example.test", private)


def bootstrap(compose: Callable[..., str]) -> None:
    command = ("run", "--rm", "--no-deps", "-T", "migrate", "python", "-m", "db.staff")
    compose(*command, PEOPLE["boss"], timeout=60)


def enrol(client: Client, private: list[str], file: Path) -> None:
    """Confirm a device and leave its key where the browser script can read it."""
    body = {"password": PASSWORD}
    secret = client.request("POST", ADMIN + "/mfa/enrolment", 200, body)["secret"]
    private.append(secret)
    file.write_text(secret, encoding="ascii")
    code = totp(secret, int(time.time()) // 30)
    client.request("POST", ADMIN + "/mfa", 200, {"code": code})
    client.request("POST", ADMIN + "/mfa", 403, {"code": code})


def preview(client: Client, birth: dict[str, Any]) -> dict[str, Any]:
    return client.request("POST", "/v1/charts/preview", 200, birth)


def save(client: Client, birth: dict[str, Any], name: str, private: list[str]) -> str:
    checked = preview(client, birth)
    ident = checked["preview_id"]
    confirm = {
        "preview_id": ident,
        "expected_rules_version": checked["rules_version"],
        "confirmed": True,
    }
    client.request("POST", "/v1/charts", 201, confirm, key=str(uuid4()))
    claim = {"preview_id": ident, "name": name}
    result = client.request("POST", "/v1/profiles/claim", 200, claim)
    private.extend([name, ident, client.cookies["tuvi_guest"]])
    return str(result["id"])


def khoa(chart: dict[str, Any]) -> str:
    return next(str(item["star"]) for item in chart["tu_hoa"]["natal"] if item["type"] == "Khoa")


def wait(done: Callable[[], bool], seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < deadline
        time.sleep(1)
