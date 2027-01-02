"""FR-32/72. What a ticket may say, and the code that is the only way back to it."""

from typing import Any
from uuid import UUID, uuid4

import pytest

from src.application.tickets import (
    ALPHABET,
    KINDS,
    MESSAGE_LENGTH,
    Report,
    TicketError,
    answered,
    code_for,
    code_hash,
    code_start,
    excerpt,
    shown,
)

KEY = "a" * 64
IDENT = str(uuid4())
SITE = {
    "kind": "site",
    "message": "Nút lưu không bấm được.",
    "about": None,
    "share_excerpt": False,
    "share_birth": False,
}
READING = SITE | {"kind": "wrong_fact", "about": {"reading_id": IDENT}}
CHART = SITE | {"kind": "chart_wrong", "about": {"chart_version_id": IDENT}}


@pytest.mark.parametrize(
    "body",
    [
        SITE,
        SITE | {"message": "Dòng một\nDòng hai, đủ dấu: ngã, hỏi. 🙂"},
        SITE | {"message": "ă" * MESSAGE_LENGTH},
        READING | {"share_excerpt": True},
        READING | {"kind": "useful", "message": ""},
        CHART | {"share_birth": True},
    ],
)
def test_what_may_be_sent(body: dict[str, Any]) -> None:
    report = Report.of(body)
    assert (report.kind, report.message) == (body["kind"], body["message"])
    assert report.about == (UUID(IDENT) if body["about"] else None)
    assert report.share == (body["share_excerpt"] or body["share_birth"])


@pytest.mark.parametrize(
    "body",
    [
        {},
        SITE | {"extra": 1},
        SITE | {"rules_version": "tu-khai"},
        SITE | {"kind": "praise"},
        SITE | {"kind": None},
        SITE | {"kind": ["site"]},
        SITE | {"message": ""},
        SITE | {"message": " \n "},
        SITE | {"message": None},
        SITE | {"message": "ă" * (MESSAGE_LENGTH + 1)},
        SITE | {"message": "có\x00rỗng"},
        SITE | {"message": "nửa \ud800 chữ"},
        SITE | {"about": {"reading_id": IDENT}},
        SITE | {"share_excerpt": True},
        SITE | {"share_birth": 0},
        READING | {"about": None},
        READING | {"about": {"reading_id": IDENT.upper()}},
        READING | {"about": {"reading_id": None}},
        READING | {"about": {"chart_version_id": IDENT}},
        READING | {"about": {"reading_id": IDENT, "chart_version_id": IDENT}},
        READING | {"share_birth": True},
        CHART | {"about": {"reading_id": IDENT}},
        CHART | {"share_excerpt": True},
        CHART | {"message": ""},
    ],
)
def test_what_may_not_be_sent(body: dict[str, Any]) -> None:
    with pytest.raises(TicketError) as stop:
        Report.of(body)
    assert (stop.value.status, stop.value.code) == (422, "VALIDATION_ERROR")


def test_a_code_belongs_to_one_request_and_reads_well() -> None:
    one = uuid4()
    code = code_for(KEY, one)
    assert code == code_for(KEY, one)
    assert code not in {code_for(KEY, uuid4()), code_for("b" * 64, one)}
    # 16 of 32 letters: 80 bits, and 60 for somebody who knows the first four.
    assert len(set(ALPHABET)) == 32 and len(code) == 16 and set(code) <= set(ALPHABET)
    assert not set("01IO") & set(ALPHABET)
    assert shown(code) == "-".join(code[i : i + 4] for i in range(0, 16, 4))
    assert code_start(code) == code[:4]


def test_a_code_is_found_the_way_people_type_it() -> None:
    code = code_for(KEY, uuid4())
    for typed in (code, shown(code), shown(code).lower(), f"  {shown(code).replace('-', ' ')}\n"):
        assert code_hash(KEY, typed) == code_hash(KEY, code)
    # Without the key the stored mark cannot be tried against guesses.
    assert code_hash("b" * 64, code) != code_hash(KEY, code)
    for typed in ("", "ABCD", "ă" * 300, code + "2"):
        assert len(code_hash(KEY, typed)) == 32
        assert code_hash(KEY, typed) != code_hash(KEY, code)
    with pytest.raises(TicketError):
        code_hash(KEY, 7)


def test_every_kind_says_what_it_is_about() -> None:
    assert [*KINDS] == [
        "useful",
        "wrong_fact",
        "unclear",
        "worrying",
        "chart_wrong",
        "site",
        "privacy",
        "other",
    ]


def test_the_excerpt_is_what_the_screen_showed() -> None:
    claim = {"title": "Tựa", "interpretation": "Sách viết.", "insight": "Suy ra.", "advice": ""}
    article = {
        "version": 1,
        "summary": {"text": "Tóm lại."},
        "claims": [claim, claim | {"title": "", "insight": "", "advice": "Thử việc này."}],
        "limitations": ["Chưa ai đọc lại."],
        "next_question": "Câu nào gần nhất?",
    }
    assert excerpt(article) == (
        "Tóm lại.\n\n"
        "Tựa\nSách viết. Suy ra.\n\n"
        "Sách viết.\nThử việc này.\n\n"
        "Chưa ai đọc lại.\n\nCâu nào gần nhất?"
    )
    assert excerpt(article | {"summary": None}).startswith("Tựa\n")
    essay = {
        "version": 2,
        "summary": "Nhận định.",
        "sections": [{"title": "Tựa", "paragraphs": ["Một.", "Hai."]}],
        "limits": None,
        "follow_ups": ["Còn gì nữa?"],
    }
    assert excerpt(essay) == "Nhận định.\n\nTựa\nMột.\nHai.\n\nCòn gì nữa?"


def test_what_staff_may_answer() -> None:
    assert answered("answered", "  Đã sửa.\nCảm ơn bạn. ") == "Đã sửa.\nCảm ơn bạn."
    assert answered("closed", None) is None
    for state, answer in (
        ("done", None),
        (None, None),
        ("answered", ""),
        ("answered", " "),
        ("answered", "ă" * (MESSAGE_LENGTH + 1)),
        ("answered", "x\x07"),
        ("answered", 3),
    ):
        with pytest.raises(TicketError):
            answered(state, answer)
