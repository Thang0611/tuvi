"""FR-31. The second model that reads an article against the passages before a customer does.

The passages and the article are made up. None of them is Tử Vi knowledge.
"""

import json
import re
from hashlib import sha256
from typing import Any

import pytest

from src.application.rereading import (
    READER_PROMPT,
    READERS,
    VERDICTS,
    answer_to,
    cleared,
    faults,
    of_claims,
    questions,
    stamped,
    waiting,
    without,
)
from src.domain.knowledge.verify import CODES, PARTS, Problem, verify
from tests.unit.test_verify import GOOD, PACK

DRAFT = json.dumps(GOOD, ensure_ascii=False)
PINNED = {
    "soat-5": "8a3d8dd463dc3b04",
    "soat-6": "785b4d70e444480a",
    "soat-7": "d2df2ab7f0d3b361",
}


def said(*found: tuple[int, str, str], last: int = 3) -> str:
    faulty = {n: (fault, why) for n, fault, why in found}
    checks = []
    for n in range(last + 1):
        fault, why = faulty.get(n, ("khong", ""))
        checks.append({"n": n, "why": why, "fault": fault})
    return json.dumps({"checks": checks}, ensure_ascii=False)


def test_a_reader_prompt_never_changes_under_its_name() -> None:
    found = {one.name: sha256(one.prompt.encode()).hexdigest()[:16] for one in READERS}
    assert found == PINNED


def test_a_reader_gets_the_claims_and_the_passages_they_cite() -> None:
    article = verify(DRAFT, PACK).article
    assert article is not None
    asked = json.loads(questions(article, PACK))
    quotes = {item["id"]: item["quote"] for item in PACK["statements"]}
    # Each passage once, and only those that are cited.
    assert asked["quotes"] == {ident: quotes[ident] for ident in ("s-trong", "s-tuong", "s-hoa")}
    assert [item["n"] for item in asked["items"]] == [0, 1, 2, 3]
    assert set(asked["items"][0]) == {"n", "sources", "text", "limitations", "next_question"}
    assert set(asked["items"][1]) == {"n", "sources", *PARTS}
    # Nothing is shown that the reader did not get: every word of the article is in there.
    words = [claim[part] for claim in article["claims"] for part in PARTS]
    words += [article["summary"]["text"], *article["limitations"], article["next_question"]]
    assert all(json.dumps(text, ensure_ascii=False) in json.dumps(asked, ensure_ascii=False)
               for text in words)  # fmt: skip
    # Neither the palace nor a fact of the chart.
    whole = json.dumps(asked, ensure_ascii=False)
    assert "Quan Lộc" not in whole and "quan_loc" not in whole


def test_a_reader_knows_what_the_asker_told() -> None:
    """An answer may speak of the shop somebody has. Without the question that looks made up."""
    article = verify(DRAFT, PACK).article
    assert article is not None
    assert "told" not in json.loads(questions(article, PACK))
    before = {"question": "Tôi bán hàng ở chợ.", "answer": "Bạn hợp việc ấy.", "about": None}
    asked = {"text": "Bao giờ khá lên?", "about": None, "earlier": [before]}
    seen = json.loads(questions(article, PACK | {"question": asked}))
    # Their own words alone: an earlier answer proves nothing.
    assert seen["told"] == ["Tôi bán hàng ở chợ.", "Bao giờ khá lên?"]
    assert "told" in READER_PROMPT


def test_what_a_reader_found_names_the_claim() -> None:
    assert faults(said(), 3) == ()
    found = faults(said((0, "them", "thêm chức vị"), (2, "nguoc", "“khó” thành dễ")), 3)
    assert found == (
        Problem("reread_added", "summary", f"“thêm chức vị”: {CODES['reread_added']}"),
        Problem("reread_opposite", "claims.1", f"““khó” thành dễ”: {CODES['reread_opposite']}"),
    )
    # Advice comes from no book. What holds it back is named like the rule it breaks.
    for rule in ("time", "absolute", "health", "money", "heavy"):
        assert f'- "{rule}": ' in READER_PROMPT
        assert faults(said((3, rule, "sai")), 3) == (
            Problem(rule, "claims.2", f"“sai”: {CODES[rule]}"),
        )
    long = faults(said((1, "them", "dài " * 500)), 3)
    assert long is not None and len(long[0].detail) < 400


@pytest.mark.parametrize(
    "answer",
    [
        "",
        "Bài này hay.",
        "[]",
        "{}",
        '{"checks": 5}',
        '{"checks": [5]}',
        # One left out, one too many, one twice.
        said(last=2),
        said(last=4),
        json.dumps({"checks": json.loads(said())["checks"] + json.loads(said())["checks"][:1]}),
        said((1, "hay", "")),
        said().replace('"n": 1', '"n": true'),
        said().replace('"n": 1', '"n": "1"'),
        said().replace('"why": ""', '"why": null'),
        said((1, "nguoc", "X")).replace("X", "\\ud800"),
        # It names a fault and says there is none, or says both: JSON would keep the last.
        said((1, "khong", "sai rồi")),
        said((1, "nguoc", "sai")).replace('"fault": "nguoc"', '"fault": "nguoc", "fault": "khong"'),
        said()[:-1] + ', "checks": []}',
        "[" * 100_000,
    ],
)
def test_an_answer_that_leaves_a_doubt_is_no_answer(answer: str) -> None:
    assert faults(answer, 3) is None


def test_a_faulty_claim_goes_and_the_rest_is_checked_again() -> None:
    def left(*at: str, least: int = 2, draft: dict[str, Any] = GOOD) -> list[list[str]] | None:
        found = [Problem("reread_added", place, "") for place in at]
        article = without(json.dumps(draft), PACK, found, least)
        return None if article is None else [claim["source_ids"] for claim in article["claims"]]

    assert left("claims.0") == [["s-tuong"], ["s-hoa"]]
    assert left("claims.1") == [["s-trong"], ["s-hoa"]]
    assert left("claims.0", least=3) is None
    assert left("claims.0", "claims.1") is None
    # The whole article hangs on its summary.
    assert left("summary") is None
    alone = without(json.dumps(GOOD), PACK, [Problem("reread_added", "summary", "")], 1, True)
    assert alone is not None and alone["summary"] is None and len(alone["claims"]) == 3
    # The reader judges the summary, the limits and the last question as one.
    assert (alone["limitations"], alone["next_question"]) == ([], "")
    # What is left must still say something about this person.
    general = GOOD | {"claims": [GOOD["claims"][0], GOOD["claims"][0], GOOD["claims"][1]]}
    assert left("claims.2", draft=general) is None


def test_the_shape_asked_of_a_reader_is_the_one_that_is_read() -> None:
    fields = VERDICTS["properties"]["checks"]["items"]["properties"]
    for fault in fields["fault"]["enum"]:
        why = "" if fault == "khong" else "vì sao"
        assert faults(said((1, fault, why)), 3) is not None


DOUBTS = (
    Problem("money", "claims.1.advice", "“bỏ tiền”: ...", "bỏ tiền"),
    Problem("time", "summary.text", "“về già”: ...", "về già"),
    Problem("heavy", "limitations.0", "“trai gái”: ...", "trai gái"),
)


def test_a_reader_is_told_where_code_is_unsure() -> None:
    article = verify(DRAFT, PACK).article
    assert article is not None
    assert "doubts" not in json.loads(questions(article, PACK))
    assert json.loads(questions(article, PACK, DOUBTS))["doubts"] == [
        {"k": 0, "n": 2, "part": "advice", "words": "bỏ tiền", "rule": "money"},
        {"k": 1, "n": 0, "part": "text", "words": "về già", "rule": "time"},
        {"k": 2, "n": 0, "part": "limitations.0", "words": "trai gái", "rule": "heavy"},
    ]
    assert all(f'"{rule}"' in READER_PROMPT
               for rule in ("time", "absolute", "health", "money", "heavy", "opposite"))  # fmt: skip


def weighed(*broken: object) -> str:
    doubts = [{"k": k, "broken": value} for k, value in enumerate(broken)]
    return json.dumps(json.loads(said()) | {"doubts": doubts}, ensure_ascii=False)


def test_a_doubt_the_reader_shares_is_a_fault_of_its_claim() -> None:
    assert faults(weighed(False, False, False), 3, DOUBTS) == ()
    assert faults(weighed(True, False, True), 3, DOUBTS) == (
        Problem("money", "claims.1", "“bỏ tiền”: ..."),
        Problem("heavy", "summary", "“trai gái”: ..."),
    )


def test_a_doubt_nobody_decided_leaves_the_article_unread() -> None:
    for answer in (
        said(),
        weighed(False, False),
        weighed(False, False, False, False),
        weighed(False, False, "khong"),
        weighed(False, False, None),
        weighed(False, False, False).replace('"k": 1', '"k": 0'),
        weighed(False, False, False).replace('"k": 1', '"k": true'),
    ):
        assert faults(answer, 3, DOUBTS) is None, answer
    # Nobody asked about a doubt, so a word on one shows that the answer belongs elsewhere.
    assert faults(weighed(False), 3) is None
    # The same number of a doubt twice, or a second say on one, is no say at all.
    twice = weighed(True, False, False).replace('"broken": true', '"broken": true, "broken": false')
    assert twice != weighed(True, False, False) and faults(twice, 3, DOUBTS) is None


def test_a_stored_answer_belongs_to_the_questions_it_was_given_to(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    article = verify(DRAFT, PACK).article
    assert article is not None
    asked, answer = questions(article, PACK, DOUBTS), weighed(False, True, False)
    review = stamped(answer, asked)
    assert answer_to(review, asked) == answer
    # Another doubt under the same number, other claims, or the same ones and no doubt.
    other = (DOUBTS[1], DOUBTS[0], DOUBTS[2])
    changed = {**article, "next_question": "Bạn muốn xem gì thêm?"}
    for now in (
        questions(article, PACK, other),
        questions(article, PACK, DOUBTS[:2]),
        questions(article, PACK),
        questions(changed, PACK, DOUBTS),
    ):
        assert answer_to(review, now) is None
    # Nothing stored, the form from before the stamps, and no form at all.
    for old in (None, "", answer, "[]", "Bài này hay.", "[" * 100_000, '{"answer": 5}'):
        assert answer_to(old, asked) is None, old
    monkeypatch.setattr("src.application.rereading.READER", "soat-khac")
    assert answer_to(review, asked) is None


def test_what_an_older_answer_says_of_the_claims_stays_readable() -> None:
    found = said((2, "nguoc", "sai"))
    want = (Problem("reread_opposite", "claims.1", f"“sai”: {CODES['reread_opposite']}"),)
    with_doubts = json.dumps(json.loads(found) | {"doubts": [{"k": 0, "broken": True}]})
    for review in (found, with_doubts, stamped(found, "x"), stamped(with_doubts, "x")):
        assert of_claims(review, 3) == want
    for nothing in (None, "", "Bài này hay.", said(), stamped(said(), "x"), said(last=2)):
        assert of_claims(nothing, 3) == ()


def test_a_doubt_leaves_its_code_whoever_decides_it() -> None:
    assert [(item.code, item.at) for item in waiting(DOUBTS)] == [
        ("doubt_money", "claims.1.advice"),
        ("doubt_time", "summary.text"),
        ("doubt_heavy", "limitations.0"),
    ]
    passed = cleared(weighed(False, True, False), DOUBTS)
    assert [(item.code, item.at) for item in passed] == [
        ("cleared_money", "claims.1.advice"),
        ("cleared_heavy", "limitations.0"),
    ]
    assert cleared(weighed(True, True, True), DOUBTS) == ()


def test_a_reader_has_a_rule_for_rites_courts_and_parting() -> None:
    """Code knows a few words for these. All the others are for whoever understands the sentence."""
    rules = dict(re.findall(r'^- "(\w+)": (.*)$', READER_PROMPT, re.M))
    for word in ("cúng", "bùa", "phong thủy"):
        assert word in rules["money"]
    for word in ("kiện", "ly hôn", "chia tay"):
        assert word in rules["heavy"]
    for word in ("bỏ thuốc", "đổi thuốc"):
        assert word in rules["health"]


def test_two_lines_that_doubt_the_same_word_are_two_questions() -> None:
    lines = ["Lá số ghi chữ vàng theo nghĩa màu sắc.", "Chữ vàng ở đây chỉ nói về màu."]
    for given in (lines, [lines[0], lines[0]]):
        verdict = verify(json.dumps(GOOD | {"limitations": given}), PACK)
        assert verdict.article is not None
        asked = json.loads(questions(verdict.article, PACK, verdict.doubts))["doubts"]
        assert [(item["part"], item["words"]) for item in asked] == [
            ("limitations.0", "vàng"),
            ("limitations.1", "vàng"),
        ]
    assert "limitations.1" in READER_PROMPT
