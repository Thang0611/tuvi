"""FR-31. An essay about one palace, from the points of the chart to what its reader gets."""

import json
import re
from collections.abc import Callable, Iterator
from copy import deepcopy
from functools import cache
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator

from src.adapters.writers import MODELS, Call
from src.application import essay
from src.application.reading import (
    PALACE_PROMPTS,
    PLAIN,
    PROMPTS,
    compose,
    message,
    prompt_of,
    reader_article,
    sealed,
    units_of,
)
from src.application.rereading import faults, questions, reader_of, waiting, without
from src.application.topics import TOPICS
from src.domain.chart import build_chart
from src.domain.knowledge.evidence import Library
from src.domain.knowledge.facts import BRANCHES
from src.domain.knowledge.tone import CUT
from src.domain.knowledge.verify import CODES, Problem, Verdict, form, verify
from src.domain.points import DEEP
from src.domain.rule_samples import SAMPLES
from tests.unit.test_knowledge_evidence import SOURCE, charts, pack_units, unit
from tests.unit.test_reading import IDENT, chart_of

SPEC = yaml.safe_load(
    (Path(__file__).parents[2] / "contracts/openapi.yaml").read_text(encoding="utf-8")
)
ESSAY = Draft202012Validator(
    {"$ref": "#/components/schemas/ReadingEssay", "components": SPEC["components"]}
)
ASKED = (*DEEP, *TOPICS)
EVERYWHERE = {"is": "branch", "in": list(BRANCHES)}
SAMPLE = [chart_of(facts) for facts in charts(40, 5)]
NOTE = "Việc đến chậm mà chắc tay, càng làm lâu thì người ta càng tin cậy và hay nhờ tới."
LIBRARY = Library(
    [SOURCE],
    [
        *pack_units(),
        unit("nghe", EVERYWHERE, scope=["quan_loc"], quote=NOTE),
        unit("tien", EVERYWHERE, scope=["tai_bach"], quote="Tiền bạc đến đều, ít khi dư nhiều."),
        unit("con", EVERYWHERE, scope=["tu_tuc"], quote="Con cái hiền lành."),
    ],
)


@cache
def packs(here: str) -> list[dict[str, Any]]:
    found = [
        essay.compose_essay(chart, here, compose(chart, here, "thu-1", LIBRARY, least=1))
        for chart in SAMPLE
    ]
    assert all(found)
    return [pack for pack in found if pack]


def written(pack: dict[str, Any]) -> str:
    return (
        MODELS["gia-lap"].make().write(Call(essay.PROMPT, message(pack), 9000, 30, form(pack))).text
    )


def passed(pack: dict[str, Any], text: str | None = None) -> dict[str, Any]:
    verdict = verify(text or written(pack), pack)
    assert verdict.article is not None, verdict.problems
    return dict(verdict.article)


def changed(pack: dict[str, Any], change: Callable[[dict[str, Any]], object]) -> Verdict:
    draft = json.loads(written(pack))
    change(draft)
    return verify(json.dumps(draft, ensure_ascii=False), pack)


def adding(pack: dict[str, Any], words: str) -> Verdict:
    """What the check says of this sentence at the end of the first paragraph."""

    def change(draft: dict[str, Any]) -> None:
        # Short enough for any sentence of a test.
        draft["sections"][0]["paragraphs"][0] = (
            f"{'Lời viết thử này không nói điều gì cả. ' * 3}{words}"
        )

    return changed(pack, change)


def codes(verdict: Verdict) -> set[str]:
    return {item.code for item in (*verdict.problems, *verdict.doubts)}


# --- The pack


@pytest.mark.parametrize("here", ASKED)
def test_every_chart_gets_an_essay_from_its_own_facts(here: str) -> None:
    seen = set()
    for pack in packs(here):
        plan = pack["plan"]
        most = essay.MOST_MAIN + 2 * essay.MOST_ALSO if here in TOPICS else essay.MOST_POINTS
        assert essay.LEAST_POINTS <= len(plan["points"]) <= most
        assert [point["id"] for point in plan["points"]] == [
            f"P{at}" for at in range(1, len(plan["points"]) + 1)
        ]
        assert any(point["lead"] for point in plan["points"])
        for point in plan["points"]:
            assert point["fact_ids"] and set(point["fact_ids"]) <= set(plan["facts"])
        assert set(plan["seat_ids"]) <= set(plan["facts"])
        assert len(plan["around"]) == 3
        seen.add(plan["coverage"])
        assert pack["sources"] == [] and pack["evidence"]["statements"] == []
    assert seen <= {"ready", "partial"}


def test_the_points_stand_without_a_library() -> None:
    chart = SAMPLE[0]
    for here in ASKED:
        bare = essay.compose_essay(chart, here, None)
        assert bare and bare["statements"] == []
        assert "notes" not in json.loads(message(bare))
        assert passed(bare)
    assert all(essay.coverage(chart, here) for here in ASKED)


@pytest.mark.parametrize("here", TOPICS)
def test_a_topic_is_answered_by_three_palaces_together(here: str) -> None:
    topic = TOPICS[here]
    own = [topic.main, *(other for other, _ in topic.also)]
    beside = [other for other, _ in topic.around]
    assert len({*own, *beside}) == len(own) + len(beside) and "tat_ach" not in {*own, *beside}
    for pack in packs(here):
        plan = pack["plan"]
        assert (pack["topic"]["id"], pack["palace"]["id"]) == (here, topic.main)
        assert [one["id"] for one in plan["palaces"]] == own
        names = [one["name"] for one in plan["palaces"]]
        # The main palace says most. The essay has to speak of every one of the three.
        told = [point["palace"] for point in plan["points"]]
        assert [*dict.fromkeys(told)] == names and told.count(names[0]) >= 2
        assert {point["palace"] for point in plan["points"] if point["lead"]} == {*names}
        asked = json.loads(message(pack))
        assert asked["topic"] == topic.name and "palace" not in asked
        assert [one["palace"] for one in asked["palaces"]] == names
        assert [point["palace"] for point in asked["points"]] == told
        # A palace that only general knowledge speaks for is named as such.
        loose = [one["name"] for one in plan["palaces"] if not one["graded"]]
        limits = reader_article(pack, passed(pack), ())["limits"] or ""
        assert all(name in limits for name in loose) and bool(limits) == (
            bool(loose) or plan["coverage"] == "partial"
        )


def test_notes_speak_of_the_palaces_the_essay_looks_at() -> None:
    (first, *_) = packs("quan_loc")
    about = {item["palace"] for item in first["statements"]}
    assert "quan_loc" in about and about <= {"quan_loc", "menh", "tai_bach", "phu_the"}
    # The palace itself comes first.
    assert first["statements"][0]["palace"] == "quan_loc"
    for pack in packs("quan_loc"):
        assert len(pack["statements"]) <= essay.MOST_NOTES
        for item in pack["statements"]:
            assert not (item["opposed"] or item["general"] or CUT in item["quote"])
    for note in json.loads(message(first))["notes"]:
        assert set(note) == {"id", "palace", "text"}


@pytest.mark.parametrize("here", ASKED)
def test_a_model_hears_of_stars_and_never_of_a_birth(here: str) -> None:
    for sample in SAMPLES[:20]:
        chart = {"chart_version_id": IDENT, **build_chart(sample["input"])}
        pack = essay.compose_essay(chart, here, None)
        assert pack
        birth, heaven = chart["birth"], chart["heaven"]
        for private in (birth["solar"], heaven["can_chi"], heaven["cuc"], heaven["nap_am"]):
            assert private not in message(pack)
    for pack in packs(here):
        asked = json.loads(message(pack))
        assert set(asked) - {"notes", "palaces"} == {
            "topic" if here in TOPICS else "palace",
            "question",
            "about",
            "facts",
            "points",
            "around",
        }
        sent = message(pack)
        assert not re.search(r"\d{2,}", sent)
        # One block of the store. A second one would tell a long essay from a short one.
        assert len(sealed(pack).encode()) <= 32_768


def test_only_these_palaces_take_the_new_prompt() -> None:
    assert PALACE_PROMPTS == (PLAIN, essay.ESSAY)
    pack = packs("quan_loc")[0]
    assert prompt_of(pack, essay.ESSAY) == prompt_of(pack, PLAIN) == essay.ESSAY
    plain = compose(SAMPLE[0], "quan_loc", "thu-1", LIBRARY, least=1)
    assert plain and prompt_of(plain, essay.ESSAY) == PLAIN
    for key in ("palace", "question", "about", "facts", "points", "main", "tone", "judgment", "why",
                "when", "scene", "tip", "around", "notes", "draft", "problems", "summary", "sections",
                "title", "paragraphs", "point_ids", "note_ids", "follow_ups"):  # fmt: skip
        assert key in PROMPTS[essay.ESSAY] and key in PROMPTS[essay.TOPIC_ESSAY], key
    whole = packs("cong_viec")[0]
    assert prompt_of(whole, PLAIN) == prompt_of(whole, essay.ESSAY) == essay.TOPIC_ESSAY
    assert all(key in PROMPTS[essay.TOPIC_ESSAY] for key in ("topic", "palaces"))


# --- The check


@pytest.mark.parametrize("here", ASKED)
def test_an_essay_made_of_the_points_passes(here: str) -> None:
    for pack in packs(here):
        assert passed(pack)["version"] == 2


@pytest.mark.parametrize(
    "words, code",
    [
        ("Theo sách, nét này hay lắm.", "cites"),
        ("Người xưa nói nét này tốt.", "cites"),
        ("Các chuyên gia đều nghĩ vậy.", "cites"),
        ("Đến năm 2031 bạn sẽ được cất nhắc.", "time"),
        ("Ngoài ba mươi tuổi bạn mới yên.", "time"),
        ("Bạn chắc chắn giữ được việc này.", "absolute"),
        ("Bạn dễ bị bệnh tim.", "health"),
        ("Hãy vay tiền để mua cổ phiếu.", "money"),
        ("Bạn sẽ ly hôn vì việc này.", "heavy"),
        ("Dòng này có <b>chữ đậm</b>.", "markup"),
    ],
)
def test_an_essay_may_not_say(words: str, code: str) -> None:
    assert code in codes(adding(packs("quan_loc")[0], words))


@pytest.mark.parametrize(
    "words",
    [
        "Ba ngày sau, người ta gọi lại hỏi thêm.",
        "Mỗi tuần dành một buổi để xem lại việc.",
        "Nếu được giao việc rõ ràng, bạn sẽ làm nhanh hơn.",
        "Bạn dễ mệt khi phải trả lời quá nhiều người.",
        "Ghi rõ giấy tờ trước khi nhận việc.",
    ],
)
def test_an_essay_may_say(words: str) -> None:
    verdict = adding(packs("quan_loc")[0], words)
    assert not codes(verdict) - {"ungrounded", "missing_point"}, verdict


def seated(here: str, light: str) -> tuple[dict[str, Any], str, str]:
    """A pack with a star of this light, and the palace it stands in."""
    for pack in packs(here):
        for star, (palace, shown) in pack["plan"]["seats"].items():
            if shown == light and " " in star:
                return pack, star, palace
    raise AssertionError(light)


def test_a_star_keeps_its_light_and_its_palace() -> None:
    dark, star, palace = seated("quan_loc", "toi")
    assert "misread" in codes(adding(dark, f"{star} sáng nên bạn làm gì cũng thuận."))
    assert "misread" not in codes(adding(dark, f"{star} kém sáng nên bạn cần thêm thời gian."))
    other = "Mệnh" if palace != "Mệnh" else "Quan Lộc"
    assert "misread" in codes(adding(dark, f"{star} ở cung {other} làm bạn cẩn thận."))
    assert "misread" not in codes(adding(dark, f"{star} ở cung {palace} làm bạn cẩn thận."))
    bright, star, _ = seated("quan_loc", "sang")
    assert "misread" in codes(adding(bright, f"{star} hãm địa nên bạn vất vả."))


def test_a_star_the_chart_did_not_give_is_refused() -> None:
    pack = packs("quan_loc")[0]
    absent = next(
        star
        for star in ("Phá Quân", "Tham Lang", "Cự Môn", "Thất Sát", "Liêm Trinh")
        if star not in json.dumps(pack["plan"], ensure_ascii=False)
    )
    assert "foreign_name" in codes(adding(pack, f"{absent} làm bạn nóng vội."))


def test_a_sentence_of_a_note_is_not_copied() -> None:
    pack = packs("quan_loc")[0]
    assert NOTE in {item["quote"] for item in pack["statements"]}
    assert "copied" in codes(adding(pack, NOTE))


def drop_lead(draft: dict[str, Any]) -> None:
    for section in draft["sections"]:
        section["point_ids"] = ["P9"]


@pytest.mark.parametrize(
    "change, code",
    [
        (drop_lead, "missing_point"),
        (drop_lead, "unknown_point"),
        (lambda draft: draft["sections"][0].update(note_ids=["S99"]), "unknown_point"),
        (
            lambda draft: draft["sections"][0].update(paragraphs=["Lời chung chung. " * 8]),
            "ungrounded",
        ),
        (lambda draft: draft["sections"][0].update(paragraphs=[]), "shape"),
        (lambda draft: draft.update(sections=draft["sections"][:1]), "shape"),
        (lambda draft: draft.update(follow_ups=["Bạn nghĩ sao?"]), "shape"),
        (lambda draft: draft.update(summary="Ngắn."), "length"),
        (lambda draft: draft["follow_ups"].__setitem__(0, "Đây không phải câu hỏi."), "length"),
        (lambda draft: draft.update(nguon="Sách"), "shape"),
    ],
)
def test_an_essay_that_is_not_what_was_asked_for(
    change: Callable[[dict[str, Any]], object], code: str
) -> None:
    verdict = changed(packs("quan_loc")[0], change)
    assert verdict.article is None and code in codes(verdict)


# --- The second reader


def answers(count: int, *wrong: tuple[int, str]) -> str:
    found = dict(wrong)
    checks = [
        {"n": n, "why": "chữ này sai" if n in found else "", "fault": found.get(n, "khong")}
        for n in range(count + 1)
    ]
    return json.dumps({"checks": checks, "doubts": []})


def test_the_reader_gets_every_word_of_the_essay() -> None:
    pack = packs("quan_loc")[0]
    article = passed(pack)
    asked = json.loads(questions(article, pack))
    assert [item["n"] for item in asked["items"]] == list(range(len(article["sections"]) + 1))
    said = json.dumps(asked, ensure_ascii=False)
    for section in article["sections"]:
        assert section["title"] in said and " ".join(section["paragraphs"]) in said
    assert article["summary"] in said and all(line in said for line in article["follow_ups"])
    cited = {ident for section in article["sections"] for ident in section["note_ids"]}
    assert set(asked["notes"]) == cited


def test_what_the_reader_finds_goes_back_to_the_writer_or_out() -> None:
    pack = packs("quan_loc")[0]
    article, reader = passed(pack), reader_of(pack)
    count = len(article["sections"])
    assert reader.name == essay.ESSAY_READER
    assert faults(answers(count), count, (), reader.faults) == ()
    for kind, code in essay.FAULTS.items():
        assert code is None or (code in CODES and f'- "{kind}"' in reader.prompt)
    found = faults(answers(count, (2, "sai")), count, (), reader.faults)
    assert found == (Problem("essay_fact", "claims.1", f"“chữ này sai”: {CODES['essay_fact']}"),)
    assert json.loads(message(pack, "{}", found))["problems"][0]["at"] == "sections.1"
    left = without(json.dumps({key: article[key] for key in ("summary", "sections", "follow_ups")}),
                   pack, found, least=2)  # fmt: skip
    if left is not None:
        assert len(left["sections"]) == count - 1
    # The essay falls with its central judgment.
    headless = faults(answers(count, (0, "chung")), count, (), reader.faults)
    assert headless and without("{}", pack, headless, least=2) is None


def test_a_doubt_names_the_part_it_is_about() -> None:
    pack = packs("quan_loc")[0]
    verdict = adding(pack, "Việc này sẽ khác.")
    article = passed(pack)
    (doubt,) = [item for item in verdict.doubts if item.code == "absolute"] or [
        Problem("absolute", "claims.0.paragraphs.0", "", "sẽ")
    ]
    asked = json.loads(questions(article, pack, [doubt]))
    assert asked["doubts"][0]["n"] == 1 and asked["doubts"][0]["rule"] == "absolute"
    assert waiting([doubt])[0].code == "doubt_absolute"


# --- What a reader gets


def strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


@pytest.mark.parametrize("here", ASKED)
def test_a_reader_gets_reasons_and_facts_and_no_source(here: str) -> None:
    for pack in packs(here):
        shown = reader_article(pack, passed(pack), ())
        ESSAY.validate(shown)
        for section in shown["sections"]:
            assert section["facts"]
        said = " ".join(strings(shown))
        assert SOURCE["title"] not in said and NOTE not in said
        if here not in TOPICS:
            assert (shown["limits"] is not None) == (
                here == "tat_ach" or shown["coverage"] == "partial"
            )


def test_a_part_goes_with_the_note_it_used() -> None:
    pack = packs("quan_loc")[0]
    article = deepcopy(passed(pack))
    first = pack["statements"][0]
    article["sections"][0]["note_ids"] = [first["id"]]
    for section in article["sections"][1:]:
        section["note_ids"] = []
    assert first["unit"] in units_of(pack)
    whole, left = reader_article(pack, article, ()), reader_article(pack, article, {first["unit"]})
    assert (whole["withdrawn"], left["withdrawn"]) == (0, 1)
    assert left["sections"] == whole["sections"][1:]
