"""S07. A book is imported and published, guests read it, a model writes, and all of it can be taken back."""

import json
import subprocess
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import uuid4

from src.domain.rule_samples import GENERATED
from tests.integration.accounts import PASSWORD, Client, sign_up
from tests.integration.admin import ADMIN, PEOPLE, SCRIPT, STORE, bootstrap, enrol, save, wait
from tests.integration.content import fixture_sql
from tests.integration.platform_edge import Edge

ROOT = Path(__file__).resolve().parents[2]
BOOK = "tests/fixtures/knowledge/sach-gia.toml"
SOURCE = "sach-gia"
VERSION = "sach-thu-01"
LIBRARY = ("run", "--rm", "--no-deps", "-T", "migrate", "python", "-m", "db.knowledge")
WORKER = ("up", "-d", "--wait", "--no-deps", "worker-readings")
# The made-up book speaks about two palaces of this chart.
BIRTH = GENERATED[85]["input"]
PALACES = ("menh", "quan_loc")


def exercise_readings(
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
    boss, editor, guest = (clients[name] for name in ("boss", "editor", "guest"))
    private.extend([PASSWORD, *PEOPLE.values(), BIRTH["date"]])
    for name, email in PEOPLE.items():
        sign_up(clients[name], sql, email, private)
    bootstrap(compose)
    enrol(boss, private, directory / "boss_totp")
    body = {"email": PEOPLE["editor"], "roles": ["editor"], "reason": "Bộ thử S07"}
    boss.request("PUT", ADMIN + "/staff", 200, body)
    choice = {"purpose": "profile_storage", "granted": True}
    guest.request("PUT", "/v1/me/consents", 200, choice)
    profile = save(guest, BIRTH, "Hồ sơ đọc", private)
    path = f"/v1/profiles/{profile}"

    # Without a book the chart is whole and the rest says why it is empty.
    empty = guest.request("GET", path + "/overview", 200)
    assert empty["knowledge_version"] is None and empty["sources"] == []
    assert not any(section["statements"] for section in empty["sections"])
    board = guest.request("GET", path + "/readings", 200)
    assert board["state"] == "off" and not any(item["enough"] for item in board["palaces"])
    phase("reading-none")

    # The owner builds the pack, and the server checks it again before it stores a line.
    built = directory / "goi.json"
    run(sys.executable, "tools/knowledge.py", "build", BOOK, str(built))
    pack = json.loads(built.read_text())
    wrong = json.loads(built.read_text())
    wrong["units"][0]["quote"] += " thêm"
    refused(lambda: compose(*LIBRARY, "import", given=json.dumps(wrong, ensure_ascii=False)))
    assert sql("SELECT count(*) FROM tuvi.kb_packs") == "0"
    assert "Đã nhập" in compose(*LIBRARY, "import", given=built.read_text())
    assert "đã có" in compose(*LIBRARY, "import", given=built.read_text())
    assert sql("SELECT count(*) FROM tuvi.kb_packs") == "1"

    # Published in the browser. An editor reads the library and changes nothing.
    phase("reading-publish")
    shelf = boss.request("GET", ADMIN + "/knowledge", 200)
    assert shelf["channel"]["version"] == VERSION
    enrol(editor, private, directory / "editor_totp")
    editor.request("GET", ADMIN + "/knowledge", 200)
    editor.request("GET", ADMIN + "/ai", 200)
    away = {"version": None, "revision": shelf["channel"]["revision"], "reason": "Thử"}
    editor.request("POST", ADMIN + "/knowledge/rollback", 403, away)
    guest.request("GET", ADMIN + "/knowledge", 403)

    # Guests read without an account, with the AI off and nobody there to write.
    compose("stop", "worker-readings")
    phase("reading-overview")
    given = guest.request("GET", path + "/overview", 200)
    assert given["knowledge_version"] == VERSION and given["origin"] == "template"
    said = [item for section in given["sections"] for item in section["statements"]]
    assert said and all(item["facts"] and item["pages"] for item in said)
    printed = " ".join((ROOT / "tests/fixtures/knowledge/sach-gia.md").read_text().split())
    assert all(item["quote"] in printed for item in said)
    assert sql("SELECT count(*) FROM tuvi.llm_calls") == "0"

    # Trials first, then the switch, all in the browser.
    compose(*WORKER)
    phase("reading-staff")
    config = boss.request("GET", ADMIN + "/ai", 200)
    assert config["settings"]["enabled"] and config["month"]["calls"] == 8
    compose("stop", "worker-readings", timeout=120)

    # One request sent four times, and one palace asked for twice, is one article and one turn.
    phase("reading-ask")
    asked = sql(f"SELECT id FROM tuvi.readings WHERE profile_id='{profile}'")
    private.append(asked)
    again = {"profile_id": profile, "palace": "menh"}
    assert guest.request("POST", "/v1/readings", 202, again, key=str(uuid4()))["id"] == asked
    other, key = {"profile_id": profile, "palace": "quan_loc"}, str(uuid4())
    with ThreadPoolExecutor(max_workers=4) as pool:
        copies = list(
            pool.map(lambda _: guest.request("POST", "/v1/readings", 202, other, key=key), range(4))
        )
    assert len({copy["id"] for copy in copies}) == 1
    private.append(copies[0]["id"])
    guest.request("POST", "/v1/readings", 409, again, key=key)
    turns = guest.request("GET", path + "/readings", 200)["turns"]
    assert (turns["per_day"], turns["left"]) == (20, 18)
    assert counted(sql) == {"queued": 2}

    # Six more jobs wait while the database goes away. One of them was in the hands of a worker
    # that died. Two workers then share them. Each is written once and read again once.
    more = [save(guest, BIRTH, f"Hồ sơ {number}", private) for number in range(3)]
    for ident in more:
        for palace in PALACES:
            body = {"profile_id": ident, "palace": palace}
            private.append(guest.request("POST", "/v1/readings", 202, body, key=str(uuid4()))["id"])
    sql(
        "UPDATE tuvi.readings SET state='running', attempt=1, lease_token=gen_random_uuid(), "
        f"lease_until=clock_timestamp()-interval '1 second' WHERE id='{asked}'"
    )
    # The page asks every moment or so. It has to see this before the database goes.
    phase("reading-held")
    compose("stop", "postgres")
    guest.request("POST", "/v1/readings", 503, again, key=str(uuid4()))
    phase("reading-lost")
    compose("up", "-d", "--wait", "--no-deps", "postgres")
    healthy()
    compose("up", "-d", "--wait", "--no-deps", "--scale", "worker-readings=2", "worker-readings")
    phase("reading-article")
    wait(lambda: counted(sql) == {"ready": 8}, 60)
    written = "FROM tuvi.llm_calls c JOIN tuvi.readings r ON r.id=c.reading_id"
    assert sql(f"SELECT count(*), count(DISTINCT r.id) {written} WHERE profile_id IS NOT NULL") == (
        "16|8"
    )
    compose("up", "-d", "--wait", "--no-deps", "--scale", "worker-readings=1", "worker-readings")
    article = guest.request("GET", f"/v1/readings/{asked}", 200)
    assert article["state"] == "ready" and article["simulated"] and article["reader"] == "gia-lap"
    private.extend(claim["interpretation"] for claim in article["article"]["claims"])
    assert guest.request("GET", path + "/readings", 200)["turns"]["left"] == 12
    # The same question again costs nothing. Nobody else can read the answer.
    assert guest.request("POST", "/v1/readings", 200, again, key=str(uuid4()))["id"] == asked
    boss.request("GET", f"/v1/readings/{asked}", 404)
    boss.request("GET", path + "/readings", 404)
    Client(edge).request("GET", f"/v1/readings/{asked}", 401)

    # An article that fails the check twice is not shown and costs no turn.
    fresh = save(guest, BIRTH, "Hồ sơ hỏng", private)
    settings(boss, model="gia-lap-sai")
    phase("reading-failed")
    failed = guest.request("GET", f"/v1/profiles/{fresh}/readings", 200)
    assert [(item["state"], item["reason"]) for item in failed["items"]] == [
        ("needs_review", "failed_check")
    ]
    assert failed["turns"]["left"] == 12

    # The switch and the budget close the door and leave what is written.
    question = {"profile_id": fresh, "palace": "quan_loc"}
    settings(boss, model="gia-lap", enabled=False)
    refusal = guest.request("POST", "/v1/readings", 503, question, key=str(uuid4()))
    assert refusal["code"] == "AI_OFF"
    phase("reading-off")
    settings(boss, enabled=True, monthly_budget_cents=0)
    refusal = guest.request("POST", "/v1/readings", 503, question, key=str(uuid4()))
    assert refusal["code"] == "AI_BUDGET_REACHED"
    assert guest.request("GET", f"/v1/readings/{asked}", 200)["article"] == article["article"]
    settings(boss, monthly_budget_cents=1000)

    # Consent withdrawn hides the articles, also from the export. Given again, they are back.
    phase("reading-consent")
    exported = guest.request("POST", path + "/export", 200, {"password": PASSWORD})
    assert {item["palace"] for item in exported["readings"]} == set(PALACES)
    assert guest.request("GET", path + "/impact", 200)["readings"] == 2

    # Another prompt writes essays, also about the palace that no book covers for a customer.
    settings(boss, prompt="luan-1")
    phase("reading-essay")
    essay = f"SELECT id FROM tuvi.readings WHERE profile_id='{profile}' AND palace='tat_ach'"
    shown = guest.request("GET", f"/v1/readings/{sql(essay)}", 200)
    assert shown["article"]["version"] == 2 and shown["sources"] == []
    phase("reading-guest")
    settings(boss, prompt="cung-2")

    # A withdrawn book is gone from the next request on, from old articles as well.
    phase("reading-revoke")
    bare = guest.request("GET", path + "/overview", 200)
    assert not any(section["statements"] for section in bare["sections"])
    stripped = guest.request("GET", f"/v1/readings/{asked}", 200)
    assert stripped["article"]["claims"] == [] and stripped["evidence"]["statements"] == []
    assert stripped["article"]["withdrawn"] == len(article["article"]["claims"])
    channel = boss.request("GET", ADMIN + "/knowledge", 200)["channel"]
    back = {"revoked": False, "revision": channel["revision"], "reason": "Dùng lại"}
    boss.request("PUT", f"{ADMIN}/knowledge/sources/{SOURCE}", 200, back)
    assert guest.request("GET", f"/v1/readings/{asked}", 200) == article

    # A deleted profile takes its articles along. What they cost stays on the books.
    spent = boss.request("GET", ADMIN + "/ai", 200)["month"]
    guest.request("DELETE", f"/v1/profiles/{more[0]}", 202, {"password": PASSWORD})
    left = f"SELECT count(*) FROM tuvi.readings WHERE profile_id='{more[0]}'"
    wait(lambda: sql(left) == "0", 30)
    assert boss.request("GET", ADMIN + "/ai", 200)["month"] == spent

    rights(sql)
    trail = [item["action"] for item in boss.request("GET", ADMIN + "/audit", 200)["items"]]
    wanted = {f"knowledge.{done}" for done in ("import", "publish", "revoke", "restore")}
    assert wanted | {"ai.trial", "ai.settings"} <= {*trail}

    # The archive holds the book, the articles and the ledger, and the keys still open them.
    compose("exec", "-T", "backup", *SCRIPT, "backup", timeout=120)
    archive = max(
        name for name in compose("exec", "-T", "backup", "ls", STORE).split() if ".dump" in name
    )
    compose("stop", "api", "worker", "worker-monitor", "worker-readings", "backup", timeout=120)
    compose("rm", "-sf", "postgres", timeout=60)
    volumes = json.loads(compose("config", "--format", "json"))["volumes"]
    run("docker", "volume", "rm", volumes["pgdata"]["name"])
    compose("up", "-d", "--wait", "--no-deps", "postgres", timeout=120)
    restore = ("run", "--rm", "--no-deps", "-T", "restore", "restore", archive)
    print(compose("--profile", "recovery", *restore, timeout=300), flush=True)
    compose("up", "-d", "--wait", "api", "worker", "worker-monitor", "worker-readings", "backup",
            timeout=180)  # fmt: skip
    healthy()
    guest.request("POST", "/v1/sessions", 200, {"email": PEOPLE["guest"], "password": PASSWORD})
    # A book withdrawn or a switch turned off after the archive would be back. So the library and
    # the writing stay shut until the owner opens them again.
    assert guest.request("GET", path + "/overview", 200)["knowledge_version"] is None
    assert guest.request("GET", path + "/readings", 200)["state"] == "off"
    boss.request("POST", "/v1/sessions", 200, {"email": PEOPLE["boss"], "password": PASSWORD})
    bootstrap(compose)
    enrol(boss, private, directory / "boss_totp")
    compose(*LIBRARY, "rollback", VERSION)
    settings(boss, enabled=True)
    assert guest.request("GET", path + "/overview", 200) == given
    # Withdrawals after the archive are unknown, so nobody's article opens before they agree again.
    guest.request("GET", f"/v1/readings/{asked}", 403)
    choice = {"purpose": "ai_processing", "granted": True}
    guest.request("PUT", "/v1/me/consents", 200, choice)
    assert guest.request("GET", f"/v1/readings/{asked}", 200) == article
    assert guest.request("POST", "/v1/readings", 202, question, key=str(uuid4()))
    wait(lambda: counted(sql, fresh) == {"needs_review": 1, "ready": 1}, 60)
    assert len(pack["units"]) == int(sql("SELECT count(*) FROM tuvi.kb_units"))


def settings(boss: Client, **changes: Any) -> None:
    now = boss.request("GET", ADMIN + "/ai", 200)["settings"]
    now.pop("changed_at")
    boss.request("PUT", ADMIN + "/ai", 200, now | changes | {"reason": "Bộ thử S07"})


def counted(sql: Callable[[str], str], profile: str = "") -> dict[str, int]:
    """Readings of customers by state."""
    chosen = f"profile_id='{profile}'" if profile else "profile_id IS NOT NULL"
    rows = sql(f"SELECT state, count(*) FROM tuvi.readings WHERE {chosen} GROUP BY 1 ORDER BY 1")
    return {state: int(count) for state, count in (row.split("|") for row in rows.splitlines())}


def rights(sql: Callable[[str], str]) -> None:
    """Asked of the real database of this project, not of a copy made for a unit test."""

    def may(role: str, table: str, right: str) -> bool:
        return sql(f"SELECT has_table_privilege('{role}','tuvi.{table}','{right}')") == "t"

    for role in ("tuvi_api", "tuvi_worker"):
        for table in ("kb_units", "kb_expert_reviews", "kb_packs"):
            for right in ("INSERT", "UPDATE", "DELETE"):
                assert not may(role, table, right), (role, table, right)
    for table in ("profiles", "profile_consents", "accounts"):
        assert not may("tuvi_worker", table, "SELECT"), table
    article = "SELECT has_column_privilege('tuvi_api','tuvi.readings','encrypted_article','UPDATE')"
    assert sql(article) == "f"


def refused(action: Callable[[], object]) -> None:
    started = time.monotonic()
    try:
        action()
    except subprocess.CalledProcessError:
        print("Refused after", round(time.monotonic() - started, 1), "s", flush=True)
        return
    raise AssertionError("A damaged pack was stored")
