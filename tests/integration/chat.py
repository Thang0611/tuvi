"""S08. A topic and a conversation about one chart, from the empty page to a restored database."""

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tests.integration.accounts import PASSWORD, Client
from tests.integration.admin import PEOPLE, save
from tests.integration.readings import BIRTH, BOOK, LIBRARY, ROOT, WORKER, settings

# Typed in the browser. None of it may be in a log, and the number not even in the database.
TYPED = (
    "Điểm mạnh của tôi",
    "0912 345 678",
    "thời tiết thế nào",
    "chán sống quá",
    "Tôi là người thế nào",
    "ngày mai nên bắt đầu",
)
QUESTIONS = "SELECT count(*) FROM tuvi.readings WHERE thread_id IS NOT NULL"


def exercise_chat(
    run: Callable[..., str],
    compose: Callable[..., str],
    boss: Client,
    guest: Client,
    sql: Callable[[str], str],
    phase: Callable[[str], None],
    private: list[str],
    directory: Path,
) -> Callable[[], None]:
    """What it returns looks at the same conversation once the database is back."""
    private.extend(TYPED)
    compose(*LIBRARY, "publish", "sach-thu-02", work_book(run, compose, sql, directory))
    path = f"/v1/profiles/{save(guest, BIRTH, 'Hồ sơ hỏi đáp', private)}"
    topics = {item["id"]: item for item in guest.request("GET", path + "/readings", 200)["topics"]}
    assert topics["cong_viec"]["enough"] and not topics["quan_he"]["enough"]

    # The door of the conversation is shut while articles are written. Staff open it in the browser.
    phase("chat-topic")
    phase("chat-staff")

    # The first question is sent twice, since its answer was lost on the way. It is one question.
    compose("stop", "worker-readings", timeout=120)
    phase("chat-ask")
    assert sql(QUESTIONS) == "1"
    compose(*WORKER)
    phase("chat-answer")
    board = guest.request("GET", path + "/thread", 200)
    first, second = remember(board, private)
    assert first["question"].endswith("(đã che).") and second["palace"] == "cong_viec"
    assert {first["state"], second["state"]} == {"ready"} and board["turns"]["left"] == 3
    boss.request("GET", path + "/thread", 404)
    boss.request("DELETE", f"/v1/threads/{board['thread']['id']}", 404, {})

    # Neither of these costs a turn, and the second is not even stored.
    phase("chat-outside")
    phase("chat-help")
    assert sql(QUESTIONS) == "3"

    # A model that will not read a question may have met somebody who needs people.
    settings(boss, model="gia-lap-tu-choi")
    phase("chat-delete")
    settings(boss, model="gia-lap")
    assert sql(QUESTIONS) == "0" and sql("SELECT count(*) FROM tuvi.threads") == "0"
    assert guest.request("GET", path + "/thread", 200)["turns"]["left"] == 3

    # Staff shut the door while a question waits. Its turn comes back.
    compose("stop", "worker-readings", timeout=120)
    phase("chat-wait")
    phase("chat-off")
    compose(*WORKER)
    kept = guest.request("GET", path + "/thread", 200)
    (stopped,) = remember(kept, private)
    assert (stopped["state"], stopped["reason"]) == ("canceled", "off")
    assert kept["state"] == "off" and kept["turns"]["left"] == 3
    assert guest.request("GET", path + "/readings", 200)["state"] == "on"

    def restored() -> None:
        """What was deleted before the archive stays gone. The rest opens once it is agreed to."""
        guest.request("POST", "/v1/sessions", 200, {"email": PEOPLE["guest"], "password": PASSWORD})
        shut = guest.request("GET", path + "/thread", 200)
        assert (shut["state"], shut["consent"], shut["total"]) == ("off", False, 1)
        assert shut["messages"] == [] and sql(QUESTIONS) == "1"
        choice = {"purpose": "ai_processing", "granted": True}
        guest.request("PUT", "/v1/me/consents", 200, choice)
        assert guest.request("GET", path + "/thread", 200)["messages"] == kept["messages"]

    return restored


def work_book(
    run: Callable[..., str], compose: Callable[..., str], sql: Callable[[str], str], directory: Path
) -> str:
    """The made-up book, with one line about the self that speaks of work. A topic needs one."""
    book, said = ROOT / BOOK, "được nhiều người giúp đỡ"
    text, profile = (
        book.with_suffix(suffix).read_text(encoding="utf-8") for suffix in (".md", ".toml")
    )
    assert said in text and 'id = "sach-gia"' in profile
    copy, built = directory / "sach-viec.toml", directory / "goi-viec.json"
    copy.with_suffix(".md").write_text(
        text.replace(said, said + " trong công việc"), encoding="utf-8"
    )
    copy.write_text(
        profile.replace('id = "sach-gia"', 'id = "sach-viec"').replace(
            'text = "sach-gia.md"', 'text = "sach-viec.md"'
        ),
        encoding="utf-8",
    )
    run(sys.executable, "tools/knowledge.py", "build", str(copy), str(built))
    compose(*LIBRARY, "import", given=built.read_text())
    return sql("SELECT id FROM tuvi.kb_packs WHERE source_id='sach-viec'")


def remember(board: dict[str, Any], private: list[str]) -> list[dict[str, Any]]:
    """The questions of a conversation. Neither their words nor their numbers belong in a log."""
    messages: list[dict[str, Any]] = board["messages"]
    private.append(board["thread"]["id"])
    for item in messages:
        private.extend([item["id"], item["question"]])
        if item["article"]:
            private.extend(claim["interpretation"] for claim in item["article"]["claims"])
    return messages
