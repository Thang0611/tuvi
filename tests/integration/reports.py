"""S10. A chart bought whole becomes one PDF, whatever fails on the way, and nobody else gets it.

The model, the bank and the mail server are made up and live inside the project.
"""

import json
import re
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from http.client import HTTPSConnection
from pathlib import Path
from typing import Any

from tests.integration.accounts import PASSWORD, Client, sign_up
from tests.integration.admin import PEOPLE, SCRIPT, STORE, bootstrap, enrol, save, wait
from tests.integration.content import fixture_sql
from tests.integration.platform_edge import Edge
from tests.integration.readings import BIRTH, BOOK, LIBRARY, PALACES, VERSION, settings
from tests.integration.shop import ACCOUNT, ORDERS, PAYER, QUOTES, SALES, Bank, shown

REPORTS = "/v1/reports"
SITE = "https://thu.example.test"
CHART = "Hồ sơ báo cáo"
CODE = r"\b[a-f0-9]{32}\b"
# What the compose files of this stage read, next to those of the shop.
ENV = {
    "MAIL_HOST": "mailbox",
    "MAIL_PORT": "1025",
    "MAIL_TLS": "none",
    "MAIL_FROM": "Trang thử <bao@thu.example.test>",
    "SITE_URL": SITE,
}
WRITERS = ("worker-readings", "worker-reports", "worker-mail")
SHUT = ("api", "worker", "worker-monitor", *WRITERS, "shop-worker", "backup")
# What was written for customers, by section: how many articles, and how often a model was asked.
WRITTEN = (
    "SELECT r.palace, count(DISTINCT r.id), count(c.id) FROM tuvi.readings r "
    "LEFT JOIN tuvi.llm_calls c ON c.reading_id=r.id WHERE r.profile_id='{}' GROUP BY 1 ORDER BY 1"
)


class Mailbox:
    def __init__(self, compose: Callable[..., str]) -> None:
        self.compose = compose

    def _run(self, verb: str, given: str = "") -> dict[str, Any]:
        command = ("python", "/opt/fake_mail.py", verb)
        shown: dict[str, Any] = json.loads(
            self.compose("exec", "-T", "mailbox", *command, given=given)
        )
        return shown

    def tell(self, **orders: Any) -> None:
        self._run("tell", json.dumps(orders))

    def mails(self) -> list[dict[str, Any]]:
        mails: list[dict[str, Any]] = self._run("show")["mails"]
        return mails

    def code(self, email: str) -> str:
        """The one that came for this address."""
        found: list[str] = []

        def came() -> bool:
            for mail in self.mails():
                if mail["to"] == email:
                    found.extend(re.findall(CODE, mail["text"]))
            return bool(found)

        wait(came, 60)
        return found[-1]


def fetch(client: Client, report: str) -> bytes:
    """The file as a browser gets it."""
    line = HTTPSConnection(client.edge.address, context=client.edge.client, timeout=15)
    cookies = "; ".join(f"{name}={value}" for name, value in client.cookies.items())
    try:
        line.request("GET", f"{REPORTS}/{report}/download", headers={"Cookie": cookies})
        answer = line.getresponse()
        data = answer.read()
        assert answer.status == 200, answer.status
        assert answer.getheader("Content-Type") == "application/pdf"
        assert answer.getheader("Cache-Control") == "no-store"
        assert answer.getheader("X-Content-Type-Options") == "nosniff"
        named = answer.getheader("Content-Disposition") or ""
        assert re.fullmatch(r'attachment; filename="bao-cao-TVP[2-9A-HJ-NP-Z]{8}\.pdf"', named)
        assert data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF")
        return data
    finally:
        line.close()


def exercise_reports(
    run: Callable[..., str],
    compose: Callable[..., str],
    edge: Edge,
    phase: Callable[[str], None],
    healthy: Callable[[], None],
    private: list[str],
    directory: Path,
) -> None:
    sql, box = fixture_sql(compose), Mailbox(compose)
    clients = {name: Client(edge) for name in PEOPLE}
    boss, other, guest = (clients[name] for name in ("boss", "editor", "guest"))
    private.extend([PASSWORD, *PEOPLE.values(), BIRTH["date"], PAYER, ACCOUNT])
    for name, email in PEOPLE.items():
        sign_up(clients[name], sql, email, private, box.code)
    private.extend(re.findall(CODE, str(box.mails())))
    # Nothing of a code is in clear, and no address is left behind.
    assert sql("SELECT count(*) FROM tuvi.account_test_mail") == "0"
    wait(lambda: sql("SELECT count(*) FROM tuvi.mails WHERE state<>'sent'") == "0", 30)
    assert sql("SELECT count(*) FROM tuvi.mails WHERE encrypted_to IS NOT NULL") == "0"
    box.tell(forget=True)
    bootstrap(compose)
    enrol(boss, private, directory / "boss_totp")
    bank = Bank(compose, edge, (directory / "sepay_webhook").read_text().strip())
    built = directory / "goi.json"
    library(run, compose, sql, built)
    settings(
        boss, enabled=True, chat_enabled=True, model="gia-lap", reader="gia-lap",
        monthly_budget_cents=1000, daily_turns=20,
    )  # fmt: skip
    revision = boss.request("GET", SALES, 200)["settings"]["revision"]
    opening = {"mode": "open", "revision": revision, "reason": "Bộ thử S10"}
    boss.request("PUT", SALES, 200, opening)
    for purpose in ("profile_storage", "ai_processing"):
        guest.request("PUT", "/v1/me/consents", 200, {"purpose": purpose, "granted": True})
    profile = save(guest, BIRTH, CHART, private)
    shelf = f"/v1/profiles/{profile}/reports"

    def up(*services: str) -> None:
        compose("up", "-d", "--wait", "--no-deps", *services, timeout=120)

    def state(report: str) -> str:
        return str(guest.request("GET", f"{REPORTS}/{report}", 200)["state"])

    def ask(ident: str, year: int, expected: int = 202) -> dict[str, Any]:
        wish = {"profile_id": ident, "year": year}
        made = guest.request("POST", REPORTS, expected, wish)
        if expected < 300:
            private.append(made["id"])
        return made

    # It comes with the whole chart and with nothing less.
    board = guest.request("GET", shelf, 200)
    year = board["years"]["default"]
    assert not board["available"] and board["items"] == []
    assert ask(profile, year, 402)["code"] == "PAYMENT_REQUIRED"
    order = buy_whole(guest, bank, profile, private)
    sections = {one["id"] for one in order["sections"]}
    assert set(PALACES) <= sections

    # Asked for in the browser, which then goes away. Nobody is there to write yet.
    compose("stop", *WRITERS, timeout=120)
    phase("report-ask")
    (item,) = guest.request("GET", shelf, 200)["items"]
    report = str(item["id"])
    private.append(report)
    assert (item["state"], item["total"], item["year"]) == ("waiting", len(sections), year)
    # Pressed again in two windows it is the same report with the same articles.
    wish = {"profile_id": profile, "year": year}
    with ThreadPoolExecutor(max_workers=2) as pool:
        twins = list(pool.map(lambda _: guest.request("POST", REPORTS, 200, wish), range(2)))
    assert {one["id"] for one in twins} == {report}
    assert sql(f"SELECT count(*) FROM tuvi.readings WHERE profile_id='{profile}'") == str(
        len(sections)
    )
    guest.request("GET", f"{REPORTS}/{report}/download", 409)

    # A worker died with one article in its hands. Every article is written once all the same.
    sql(
        "UPDATE tuvi.readings SET state='running', attempt=1, lease_token=gen_random_uuid(), "
        "lease_until=clock_timestamp()-interval '1 second' WHERE id=(SELECT reading_id "
        f"FROM tuvi.report_parts WHERE report_id='{report}' ORDER BY place LIMIT 1)"
    )
    up("worker-readings")
    wait(lambda: state(report) == "checking", 60)
    once = "\n".join(f"{one}|1|2" for one in sorted(sections))
    assert sql(WRITTEN.format(profile)) == once

    # The same with the one that sets the pages. The mail server takes nothing at first, and the
    # file is there all the same.
    sql(
        "UPDATE tuvi.reports SET state='building', attempt=1, lease_token=gen_random_uuid(), "
        f"lease_until=clock_timestamp()-interval '1 second' WHERE id='{report}'"
    )
    box.tell(answers={"end": "451 4.3.0 try later"})
    up("worker-reports", "worker-mail")
    wait(lambda: state(report) == "ready", 60)
    tried = f"SELECT state, attempt FROM tuvi.mails WHERE report_id='{report}'"
    wait(lambda: sql(tried) == "queued|1", 30)
    file = fetch(guest, report)
    assert sha256(file).hexdigest() == sql(
        f"SELECT encode(sha256,'hex') FROM tuvi.report_files WHERE report_id='{report}'"
    )
    ready = guest.request("GET", f"{REPORTS}/{report}", 200)
    assert ready["file"]["bytes"] == len(file) and ready["mail"]["state"] == "sending"
    assert box.mails() == []
    box.tell()
    # All mail rests after trouble. A new worker begins without that.
    compose("restart", "worker-mail", timeout=60)
    sql(f"UPDATE tuvi.mails SET next_at=clock_timestamp() WHERE report_id='{report}'")
    wait(lambda: len(box.mails()) == 1, 30)
    (mail,) = box.mails()
    assert mail["to"] == PEOPLE["guest"] and f"{SITE}/bao-cao/{report}" in mail["text"].split()
    for word in (CHART, BIRTH["date"], str(ready["code"]), "%PDF"):
        assert word not in mail["raw"] + mail["text"] + mail["html"], word
    wait(lambda: sql(tried) == "sent|2", 15)
    assert sql(f"SELECT encrypted_to IS NULL FROM tuvi.mails WHERE report_id='{report}'") == "t"

    # From the mail to the file by keyboard. A second mail is asked for there.
    (directory / "report").write_text(report, encoding="ascii")
    phase("report-ready")
    assert (directory / "bao-cao.pdf").read_bytes() == file
    # Whatever stays in this folder is looked for in the logs as a secret.
    (directory / "bao-cao.pdf").unlink()
    wait(lambda: len(box.mails()) == 2, 30)

    # Nobody else, and nobody without an account.
    for path, method in (("", "GET"), ("/download", "GET"), ("/resume", "POST"), ("/mail", "POST")):
        given = {} if method == "POST" else None
        other.request(method, f"{REPORTS}/{report}{path}", 404, given)
        Client(edge).request(method, f"{REPORTS}/{report}{path}", 401, given)
    other.request("POST", REPORTS, 404, wish)
    other.request("GET", shelf, 404)

    # A file that is not what was made is never handed over, and is made again for nothing.
    for change in (
        "sha256=decode(repeat('00',32),'hex')",
        "bytes=bytes-1",
        "encrypted_file=substring(encrypted_file FROM 1 FOR 2000)",
    ):
        sql(f"UPDATE tuvi.report_files SET {change} WHERE report_id='{report}'")
        refusal = guest.request("GET", f"{REPORTS}/{report}/download", 409)
        assert refusal["code"] == "REPORT_NOT_READY", change
        broken = guest.request("GET", f"{REPORTS}/{report}", 200)
        assert (broken["state"], broken["reason"], broken["file"]) == (
            "needs_action", "damaged", None
        )  # fmt: skip
        guest.request("POST", f"{REPORTS}/{report}/resume", 200, {})
        wait(lambda: state(report) == "ready", 60)
        assert fetch(guest, report) == file, change
    assert sql(WRITTEN.format(profile)) == once and len(box.mails()) == 2

    # The database goes away while somebody wants the file.
    phase("report-open")
    compose("stop", "postgres")
    phase("report-lost")
    compose("up", "-d", "--wait", "--no-deps", "postgres")
    healthy()
    phase("report-back")

    # Consent withdrawn while it is being made: no file, no mail, and the old file is shut too.
    compose("stop", "worker-reports", timeout=60)
    second = str(ask(profile, year + 1)["id"])
    stopped = f"SELECT state, reason FROM tuvi.reports WHERE id='{second}'"
    for granted in (False, True):
        choice = {"purpose": "ai_processing", "granted": granted}
        guest.request("PUT", "/v1/me/consents", 200, choice)
        if not granted:
            guest.request("GET", f"{REPORTS}/{report}/download", 403)
            up("worker-reports")
            wait(lambda: sql(stopped) == "canceled|consent", 60)
            assert sql(f"SELECT count(*) FROM tuvi.report_files WHERE report_id='{second}'") == "0"
    assert len(box.mails()) == 2 and fetch(guest, report) == file
    guest.request("POST", f"{REPORTS}/{second}/resume", 200, {})
    wait(lambda: state(second) == "ready", 60)
    wait(lambda: len(box.mails()) == 3, 60)
    # Another year needs no further article.
    assert sql(WRITTEN.format(profile)) == once and fetch(guest, second) != file

    # A section goes back while the report waits for its article.
    compose("stop", "worker-readings", timeout=60)
    away = save(guest, BIRTH, "Hồ sơ trả lại", private)
    order = buy_whole(guest, bank, away, private)
    third = str(ask(away, year)["id"])
    sql(
        "UPDATE tuvi.readings SET state='needs_review', reason='failed_check', reserved=0, "
        f"finished_at=clock_timestamp() WHERE profile_id='{away}' AND palace='quan_loc'"
    )
    grants = {(one["section"] or {}).get("id"): one for one in shown(guest, order)["grants"]}
    grant = grants["quan_loc"]
    guest.request("POST", f"/v1/grants/{grant['id']}/return", 200, {})
    up("worker-readings")
    wait(lambda: sql(f"SELECT state FROM tuvi.reports WHERE id='{third}'") == "canceled", 60)
    assert guest.request("GET", f"{REPORTS}/{third}", 200)["reason"] == "returned"
    assert guest.request("GET", f"{REPORTS}/{third}/download", 402)["code"] == "PAYMENT_REQUIRED"
    assert len(box.mails()) == 3

    # A deleted profile takes its reports along.
    guest.request("DELETE", f"/v1/profiles/{away}", 202, {"password": PASSWORD})
    guest.request("GET", f"{REPORTS}/{third}", 404)
    wait(lambda: sql(f"SELECT count(*) FROM tuvi.reports WHERE profile_id='{away}'") == "0", 60)

    rights(sql)
    restored(run, compose, healthy, boss, guest, box, sql, private, directory, report, file)


def library(
    run: Callable[..., str], compose: Callable[..., str], sql: Callable[[str], str], built: Path
) -> None:
    run(sys.executable, "tools/knowledge.py", "build", BOOK, str(built))
    compose(*LIBRARY, "import", given=built.read_text())
    compose(*LIBRARY, "publish", VERSION, sql("SELECT id FROM tuvi.kb_packs"))


def buy_whole(client: Client, bank: Bank, profile: str, private: list[str]) -> dict[str, Any]:
    wish = {"product": "tron_la_so", "profile_id": profile, "section": None, "pay": "bank"}
    offer = client.request("POST", QUOTES, 201, wish)
    order = client.request("POST", ORDERS, 200, {"quote_id": offer["id"]})
    private.append(order["payment"]["content"])
    bank.tell(bank.transfer(order["payment"]["content"], order["payment"]["amount_vnd"]))
    paid = shown(client, order)
    assert paid["state"] == "paid"
    return paid


def restored(
    run: Callable[..., str],
    compose: Callable[..., str],
    healthy: Callable[[], None],
    boss: Client,
    guest: Client,
    box: Mailbox,
    sql: Callable[[str], str],
    private: list[str],
    directory: Path,
    report: str,
    file: bytes,
) -> None:
    """An archive with a report on its way and a mail that waits. The mail left after all, so the
    restored copy must not send it again."""
    profile = sql(f"SELECT profile_id FROM tuvi.reports WHERE id='{report}'")
    year = int(sql(f"SELECT year FROM tuvi.reports WHERE id='{report}'"))
    compose("stop", "worker-reports", "worker-mail", timeout=60)
    guest.request("POST", f"{REPORTS}/{report}/mail", 200, {})
    wish = {"profile_id": profile, "year": year + 2}
    going = str(guest.request("POST", REPORTS, 202, wish)["id"])
    private.append(going)
    compose("exec", "-T", "backup", *SCRIPT, "backup", timeout=120)
    archive = max(
        name for name in compose("exec", "-T", "backup", "ls", STORE).split() if ".dump" in name
    )
    before = len(box.mails())
    compose("up", "-d", "--wait", "--no-deps", "worker-mail", timeout=60)
    wait(lambda: len(box.mails()) == before + 1, 60)
    compose("stop", *SHUT, timeout=120)
    compose("rm", "-sf", "postgres", timeout=60)
    volumes = json.loads(compose("config", "--format", "json"))["volumes"]
    run("docker", "volume", "rm", volumes["pgdata"]["name"])
    compose("up", "-d", "--wait", "--no-deps", "postgres", timeout=120)
    restore = ("run", "--rm", "--no-deps", "-T", "restore", "restore", archive)
    print(compose("--profile", "recovery", *restore, timeout=300), flush=True)
    compose("up", "-d", "--wait", *SHUT, timeout=180)
    healthy()
    guest.request("POST", "/v1/sessions", 200, {"email": PEOPLE["guest"], "password": PASSWORD})
    # What was agreed to after the archive is unknown, so nothing opens before it is said again.
    guest.request("GET", f"{REPORTS}/{report}/download", 403)
    choice = {"purpose": "ai_processing", "granted": True}
    guest.request("PUT", "/v1/me/consents", 200, choice)
    boss.request("POST", "/v1/sessions", 200, {"email": PEOPLE["boss"], "password": PASSWORD})
    bootstrap(compose)
    enrol(boss, private, directory / "boss_totp")
    compose(*LIBRARY, "rollback", VERSION)
    settings(boss, enabled=True)
    assert fetch(guest, report) == file
    told = guest.request("GET", f"{REPORTS}/{report}", 200)["mail"]
    assert told["state"] == "none", told
    there = guest.request("GET", f"{REPORTS}/{going}", 200)
    if there["state"] in {"stopped", "needs_action"}:
        guest.request("POST", f"{REPORTS}/{going}/resume", 200, {})

    def done() -> bool:
        return bool(guest.request("GET", f"{REPORTS}/{going}", 200)["state"] == "ready")

    wait(done, 60)
    assert fetch(guest, going) != file
    # One more press is one more mail.
    guest.request("POST", f"{REPORTS}/{report}/mail", 200, {})
    about = f"{SITE}/bao-cao/{report}"
    wait(lambda: sum(about in mail["text"].split() for mail in box.mails()) == 4, 60)


def rights(sql: Callable[[str], str]) -> None:
    """Asked of the real database of this project, not of a copy made for a unit test."""

    def may(role: str, table: str, right: str) -> bool:
        return sql(f"SELECT has_table_privilege('{role}','tuvi.{table}','{right}')") == "t"

    for right in ("INSERT", "UPDATE"):
        assert not may("tuvi_api", "report_files", right), right
    for table in ("profiles", "profile_consents", "accounts", "grants", "orders"):
        assert not may("tuvi_worker", table, "SELECT"), table
    for table in ("reports", "report_parts", "report_files", "mails"):
        assert may("tuvi_backup", table, "SELECT") and not may("tuvi_backup", table, "UPDATE")
