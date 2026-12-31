"""S08. A guest reports a wrong chart, staff answer, and the code is all it takes to read the answer.

The conversation about a chart, in chat.py, runs in the same stage.
"""

import json
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import uuid4

from tests.integration.accounts import PASSWORD, Client, sign_up
from tests.integration.admin import ADMIN, PEOPLE, SCRIPT, STORE, bootstrap, enrol, save, wait
from tests.integration.chat import exercise_chat
from tests.integration.content import fixture_sql
from tests.integration.platform_edge import Edge
from tests.integration.readings import BIRTH, BOOK, LIBRARY, VERSION, settings

TICKETS = "/v1/tickets"
DESK = ADMIN + "/tickets"
COMMAND = ("run", "--rm", "--no-deps", "-T", "migrate", "python", "-m", "db.tickets")
# Typed in the browser. None of it may be in a log.
TYPED = ("Sao Thiên Mã của tôi", "Bạn nói đúng, bảng này", "Nút Lưu không bấm được", "Đoạn giữa")


def exercise_tickets(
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
    private.extend([PASSWORD, *PEOPLE.values(), BIRTH["date"], *TYPED])
    for name, email in PEOPLE.items():
        sign_up(clients[name], sql, email, private)
    bootstrap(compose)
    enrol(boss, private, directory / "boss_totp")
    body = {"email": PEOPLE["editor"], "roles": ["editor"], "reason": "Bộ thử S08"}
    boss.request("PUT", ADMIN + "/staff", 200, body)
    enrol(editor, private, directory / "editor_totp")

    # Nobody is signed in. The first answer is lost on its way back, and sending again from the page
    # makes no second ticket.
    phase("ticket-report")
    code = (directory / "ticket_code").read_text(encoding="ascii")
    private.extend([code, code.replace("-", "")])
    assert sql("SELECT code_start, kind, state FROM tuvi.tickets") == f"{code[:4]}|chart_wrong|open"
    assert sql("SELECT kind FROM tuvi.ticket_shares") == "birth"

    # An editor reads the ticket without the birth in it, and changes nothing.
    (line,) = editor.request("GET", DESK + "?state=open", 200)["items"]
    path = f"{DESK}/{line['id']}"
    ticket = editor.request("GET", path, 200)
    assert (ticket["shared"], ticket["birth"]) == ("birth", None)
    assert ticket["made_with"]["rules_version"]
    change = {"state": "closed", "answer": None, "revision": ticket["revision"]}
    editor.request("PUT", path, 403, change)
    guest.request("GET", DESK, 403)

    phase("ticket-answer")
    phase("ticket-follow")
    found = look(guest, code)
    assert set(found) == {"kind", "state", "created_at", "updated_at", "answer"}
    assert found["state"] == "answered" and found["answer"].startswith(TYPED[1])
    # Somebody who read an older copy does not write over the answer.
    assert boss.request("PUT", path, 409, change)["code"] == "TICKET_CHANGED"

    # The database goes away. What was written stays on the page and is sent once it is back.
    compose("stop", "postgres")
    guest.request("POST", TICKETS, 503, general("Lúc mất cơ sở dữ liệu"), key=str(uuid4()))
    phase("ticket-lost")
    compose("up", "-d", "--wait", "--no-deps", "postgres")
    healthy()
    phase("ticket-back")
    assert sql("SELECT count(*) FROM tuvi.tickets") == "2"

    # One request sent four times at once is one ticket. Other words need another key.
    words, key = general("Bốn lần cùng một phiếu"), str(uuid4())
    with ThreadPoolExecutor(max_workers=4) as pool:
        copies = list(
            pool.map(lambda _: guest.request("POST", TICKETS, 201, words, key=key), range(4))
        )
    assert len({copy["code"] for copy in copies}) == 1
    private.append(copies[0]["code"])
    guest.request("POST", TICKETS, 409, general("Lời khác"), key=key)
    assert sql("SELECT count(*) FROM tuvi.tickets") == "3"

    # Five in an hour for one guest, who is known by the cookie of the first ticket alone.
    stranger = Client(edge)
    for number in range(5):
        sent = stranger.request("POST", TICKETS, 201, general(f"Phiếu {number}"), key=str(uuid4()))
        private.append(sent["code"])
    private.append(stranger.cookies["tuvi_guest"])
    refusal = stranger.request("POST", TICKETS, 429, general("Phiếu 5"), key=str(uuid4()))
    assert refusal["code"] == "TOO_MANY_TICKETS"

    # An article, to be reported from the page of its owner.
    built = directory / "goi.json"
    run(sys.executable, "tools/knowledge.py", "build", BOOK, str(built))
    compose(*LIBRARY, "import", given=built.read_text())
    compose(*LIBRARY, "publish", VERSION, sql("SELECT id FROM tuvi.kb_packs"))
    settings(
        boss, enabled=True, model="gia-lap", reader="gia-lap", monthly_budget_cents=1000,
        daily_turns=20,
    )  # fmt: skip
    for purpose in ("profile_storage", "ai_processing"):
        guest.request("PUT", "/v1/me/consents", 200, {"purpose": purpose, "granted": True})
    profile = save(guest, BIRTH, "Hồ sơ phản ánh", private)
    question = {"profile_id": profile, "palace": "menh"}
    asked = guest.request("POST", "/v1/readings", 202, question, key=str(uuid4()))["id"]
    private.append(asked)
    wait(lambda: guest.request("GET", f"/v1/readings/{asked}", 200)["state"] == "ready", 60)
    theirs = general("Bài của người khác") | {"kind": "unclear", "about": {"reading_id": asked}}
    refusal = boss.request("POST", TICKETS, 404, theirs, key=str(uuid4()))
    assert refusal["code"] == "ABOUT_NOT_FOUND"
    phase("ticket-article")
    about = "FROM tuvi.tickets WHERE palace='menh'"
    assert sql(f"SELECT kind, state {about} ORDER BY kind") == "unclear|open\nuseful|closed"
    unclear = f"{DESK}/{sql(f"SELECT id {about} AND kind='unclear'")}"
    reported = boss.request("GET", unclear, 200)
    article = guest.request("GET", f"/v1/readings/{asked}", 200)
    claims = [claim["interpretation"] for claim in article["article"]["claims"]]
    private.extend(claims)
    assert claims and all(claim in reported["excerpt"] for claim in claims)
    names = ("knowledge_version", "prompt", "model", "reader")
    assert {name: reported["made_with"][name] for name in names} == {
        name: article[name] for name in names
    }

    # The same work without the staff area, on the server itself.
    listed = compose(*COMMAND, "list", "--state", "answered")
    assert code[:4] in listed and code not in listed
    answer = "Trả lời từ máy chủ."
    private.append(answer)
    compose(*COMMAND, "answer", line["id"], given=answer)
    found = look(Client(edge), code)
    assert found["answer"] == answer
    trail = [item["action"] for item in boss.request("GET", ADMIN + "/audit", 200)["items"]]
    assert {"ticket.read", "ticket.change"} <= {*trail}
    rights(sql)

    conversation = exercise_chat(run, compose, boss, guest, sql, phase, private, directory)

    # A backup first, then the profile goes and takes the words of its article along.
    compose("exec", "-T", "backup", *SCRIPT, "backup", timeout=120)
    archive = max(
        name for name in compose("exec", "-T", "backup", "ls", STORE).split() if ".dump" in name
    )
    guest.request("DELETE", f"/v1/profiles/{profile}", 202, {"password": PASSWORD})
    excerpts = "SELECT count(*) FROM tuvi.ticket_shares WHERE kind='excerpt'"
    wait(lambda: sql(excerpts) == "0", 30)
    bare = boss.request("GET", unclear, 200)
    assert (bare["shared"], bare["excerpt"]) == (None, None)
    assert bare["message"] == reported["message"] and bare["made_with"] == reported["made_with"]
    wait(lambda: profile in compose("exec", "-T", "backup", "cat", f"{STORE}/deletions.csv"), 90)

    # The database is lost. What comes back opens with the same code, without the deleted words.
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
    assert look(Client(edge), code) == found
    assert sql(excerpts) == "0"
    assert sql("SELECT count(*) FROM tuvi.tickets") == "11"

    # The sender asks for the birth data to go. The ticket stays, without a word in it.
    for _ in range(2):
        compose(*COMMAND, "erase", line["id"])
    assert look(Client(edge), code)["answer"] is None
    left = "(encrypted_message IS NOT NULL OR encrypted_answer IS NOT NULL)"
    assert sql(f"SELECT count(*) FROM tuvi.tickets WHERE id='{line['id']}' AND {left}") == "0"
    assert sql(f"SELECT count(*) FROM tuvi.ticket_shares WHERE ticket_id='{line['id']}'") == "0"
    conversation()


def general(message: str) -> dict[str, Any]:
    nothing = {"about": None, "share_excerpt": False, "share_birth": False}
    return {"kind": "other", "message": message} | nothing


def look(client: Client, code: str) -> dict[str, Any]:
    return client.request("POST", TICKETS + "/lookup", 200, {"code": code})


def rights(sql: Callable[[str], str]) -> None:
    """Asked of the real database of this project, not of a copy made for a unit test."""
    for table in ("tickets", "ticket_shares"):
        for role, right, expected in (
            ("tuvi_api", "SELECT", "t"),
            ("tuvi_api", "DELETE", "f"),
            ("tuvi_worker", "SELECT", "f"),
            ("tuvi_worker", "DELETE", "f"),
            ("tuvi_backup", "SELECT", "t"),
            ("tuvi_backup", "DELETE", "f"),
        ):
            may = sql(f"SELECT has_table_privilege('{role}','tuvi.{table}','{right}')")
            assert may == expected, (role, table, right)
