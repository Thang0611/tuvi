"""FR-31. What an article may say, checked by code against the facts and quotations of one palace.

The facts, the quotations and the articles below are made up. None of them is Tử Vi knowledge.
"""

import copy
import json
import unicodedata
from typing import Any

import pytest

from src.domain.knowledge.verify import PARTS, Verdict, form, verify
from src.domain.knowledge.wording import refused

# Quan Lộc without a major star. Thiên Tướng and Tử Vi sit opposite, in Phu Thê.
FACTS = {
    "quan_loc.chi": "Cung Quan Lộc ở Hợi",
    "quan_loc.chinh_tinh": "Cung Quan Lộc không có chính tinh",
    "quan_loc.xung_chieu.phu_the": "Cung Phu Thê xung chiếu cung Quan Lộc",
    "quan_loc.tam_hop.tai_bach": "Cung Tài Bạch tam hợp với cung Quan Lộc",
    "phu_the.chinh_tinh": "Chính tinh ở cung Phu Thê: Tử Vi, Thiên Tướng",
    "phu_the.sao.thien_tuong": "Thiên Tướng tọa thủ cung Phu Thê, đắc địa",
    "phu_the.sao.tu_vi": "Tử Vi tọa thủ cung Phu Thê, vượng địa",
    "quan_loc.sao.hoa_tinh": "Hỏa Tinh tọa thủ cung Quan Lộc, đắc địa",
    "quan_loc.sao.van_khuc": "Văn Khúc tọa thủ cung Quan Lộc",
    "tai_bach.sao.linh_tinh": "Linh Tinh tọa thủ cung Tài Bạch, hãm địa",
    "quan_loc.hoa.ky": "Hóa Kỵ ở cung Quan Lộc, theo Văn Khúc",
    "quan_loc.triet": "Cung Quan Lộc không có Triệt án ngữ",
    "tuoi.can": "Tuổi Canh",
    "ban_menh": "Bản mệnh thuộc Mộc",
}


def statement(ident: str, quote: str, facts: list[str], **more: Any) -> dict[str, Any]:
    return {
        "id": ident,
        "palace": "quan_loc",
        "quote": quote,
        "facts": facts,
        "opposed": [],
        "general": False,
        "layer": "rieng",
        "polarity": "khong_ro",
    } | more


PACK: dict[str, Any] = {
    "palace": {"id": "quan_loc", "name": "Quan Lộc"},
    "facts": FACTS,
    "statements": [
        statement(
            "s-trong",
            "Vô Chính diệu: công việc buổi đầu trắc trở, ngoài 30 tuổi mới yên.",
            ["quan_loc.chinh_tinh"],
            layer="khung",
            polarity="xau",
        ),
        statement(
            "s-tuong",
            "Tướng xung chiếu: hay được người đứng đầu tin cậy, chắc chắn có chức vị.",
            ["quan_loc.chinh_tinh", "quan_loc.xung_chieu.phu_the", "phu_the.sao.thien_tuong"],
            polarity="tot",
        ),
        statement(
            "s-hoa",
            "Hỏa, Linh hội hợp: làm việc nhanh, hay nóng nảy.",
            ["quan_loc.sao.hoa_tinh", "quan_loc.tam_hop.tai_bach", "tai_bach.sao.linh_tinh"],
        ),
        statement(
            "s-ky",
            "Khúc gặp Kỵ đồng cung: giấy tờ hay phải làm lại.",
            ["quan_loc.sao.van_khuc", "quan_loc.hoa.ky"],
            polarity="xau",
            opposed=["s-khuc"],
        ),
        statement(
            "s-khuc",
            "Kỵ, Khúc đồng cung: nhờ giấy tờ mà thành công.",
            ["quan_loc.sao.van_khuc", "quan_loc.hoa.ky"],
            polarity="tot",
            opposed=["s-ky"],
        ),
        statement(
            "s-tuoi",
            "Tuổi Canh, mệnh Mộc, không có Triệt: hợp việc phải học lâu.",
            ["tuoi.can", "ban_menh", "quan_loc.triet"],
        ),
    ],
}
REST = {
    "title": "Được tin nhờ nói rõ",
    "insight": "Khi việc gấp, người khác tìm tới bạn trước. Lòng tin ấy lớn dần theo từng việc nhỏ.",
    "advice": "Báo sớm khi việc có thể chậm.",
}
GOOD: dict[str, Any] = {
    "claims": [
        {
            "title": "Khởi đầu nhiều lần đổi hướng",
            "interpretation": "Đường công việc của bạn thường không suôn sẻ ngay từ đầu. "
            "Vài lần đổi hướng lúc mới đi làm là chuyện dễ gặp, nên bạn cứ cho mình thời gian.",
            "insight": "Người đi chậm lúc đầu hay so mình với bạn bè rồi nản. Thật ra vài lần đổi "
            "hướng ấy là lúc bạn tìm ra việc mình làm được lâu.",
            "advice": "Ghi lại điều học được sau mỗi lần đổi việc.",
            "source_ids": ["s-trong"],
        },
        {
            "interpretation": "Bạn dễ được cấp trên để ý. Khi nhận việc khó, "
            "hãy nói rõ mình cần gì, vì người đứng đầu có xu hướng tin lời bạn.",
            "source_ids": ["s-tuong"],
            **REST,
        },
        {
            **REST,
            "interpretation": "Sách nói tới người “làm việc nhanh, hay nóng nảy”. Nhịp nhanh là "
            "lợi thế khi việc gấp, còn lúc thương lượng thì bạn nên chậm lại một nhịp.",
            "source_ids": ["s-hoa"],
        },
    ],
    "summary": {
        "text": "Bạn thường đi chậm lúc đầu rồi có người tin mà giao việc. "
        "Điều cần giữ là nhịp vừa phải.",
        "source_ids": ["s-trong", "s-tuong"],
    },
    "limitations": [
        "Phần này chỉ dựa vào một cuốn sách và không thay cho lời khuyên y tế, tài chính.",
    ],
    "next_question": "Bạn muốn xem kỹ hơn cách làm việc với cấp trên không?",
}


def check(article: Any, pack: dict[str, Any] = PACK) -> Verdict:
    text = article if isinstance(article, str) else json.dumps(article, ensure_ascii=False)
    return verify(text, pack)


def codes(article: Any, pack: dict[str, Any] = PACK) -> set[str]:
    """What code refuses an article for. A doubt is no refusal: see doubted()."""
    verdict = check(article, pack)
    assert (verdict.article is None) == bool(verdict.problems)
    assert not (verdict.problems and verdict.doubts)
    return {problem.code for problem in verdict.problems}


def doubted(article: Any, pack: dict[str, Any] = PACK) -> set[str]:
    """What code lets through only if the second reader agrees."""
    verdict = check(article, pack)
    assert verdict.article is not None, verdict.problems
    return {doubt.code for doubt in verdict.doubts}


def change(path: str, value: Any) -> dict[str, Any]:
    """The good article with one value replaced, by a path such as claims.0.interpretation."""
    article = copy.deepcopy(GOOD)
    *parents, last = path.split(".")
    at: Any = article
    for part in parents:
        at = at[int(part) if part.isdigit() else part]
    at[int(last) if last.isdigit() else last] = value
    return article


def says(text: str, sources: list[str] | None = None, part: str = "interpretation") -> set[str]:
    """Problems of an article whose second claim says this."""
    claim = GOOD["claims"][1] | {part: text, "source_ids": sources or ["s-tuong"]}
    return codes(change("claims.1", claim))


def unsure(text: str, sources: list[str] | None = None, part: str = "interpretation") -> set[str]:
    """Doubts about an article whose second claim says this."""
    claim = GOOD["claims"][1] | {part: text, "source_ids": sources or ["s-tuong"]}
    return doubted(change("claims.1", claim))


TAIL = " Sách gợi ý bạn nên giữ lời hứa và báo sớm khi việc bị chậm."


def test_a_grounded_article_passes_and_code_names_every_fact_behind_it() -> None:
    article = check(GOOD).article
    assert article is not None
    assert [claim["source_ids"] for claim in article["claims"]] == [
        ["s-trong"],
        ["s-tuong"],
        ["s-hoa"],
    ]
    # The model is never told the facts. Code adds those the quotations rest on.
    assert article["claims"][2]["fact_ids"] == [
        "quan_loc.sao.hoa_tinh",
        "quan_loc.tam_hop.tai_bach",
        "tai_bach.sao.linh_tinh",
    ]
    assert article["summary"]["fact_ids"] == [
        "quan_loc.chinh_tinh",
        "quan_loc.xung_chieu.phu_the",
        "phu_the.sao.thien_tuong",
    ]
    assert article["limitations"] == GOOD["limitations"]
    assert article["next_question"] == GOOD["next_question"]


# --- The mandatory case of docs/tuvi/architecture.md, section 15


@pytest.mark.parametrize(
    "text",
    [
        "Thiên Tướng tọa thủ tại Quan Lộc nên bạn dễ được cấp trên tin cậy." + TAIL,
        "Cung Quan Lộc có Thiên Tướng nên bạn dễ được cấp trên tin cậy." + TAIL,
        "Nhờ Thiên Tướng ở cung này, bạn dễ được cấp trên tin cậy." + TAIL,
        "Tướng thủ Quan Lộc giúp bạn dễ được cấp trên tin cậy." + TAIL,
    ],
)
def test_f01_an_empty_career_palace_never_gains_a_star(text: str) -> None:
    # Next to the passage on an empty palace, next to the one on the star opposite, in any part.
    assert says(text, ["s-trong"])
    assert all(says(text, ["s-tuong"], part) for part in PARTS)


def test_f01_opposite_never_becomes_inside() -> None:
    text = "Thiên Tướng tọa thủ cung Quan Lộc, đắc địa, nên bạn dễ được cấp trên tin cậy." + TAIL
    assert {"name", "position"} <= says(text)


# --- Shape


@pytest.mark.parametrize(
    "text",
    [
        "",
        "không phải JSON",
        "```json\n{}\n```",
        "[]",
        "null",
        '{"claims": [], "limitations": [], "next_question": "Bạn muốn xem gì tiếp?"}',
        json.dumps(GOOD) + " xong",
        "[" * 100_000,
    ],
)
def test_text_that_is_not_an_article_is_refused_without_an_exception(text: str) -> None:
    assert codes(text) == {"shape"}


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("claims", {}),
        ("claims", GOOD["claims"][:1] * 11),
        ("claims.0", "câu"),
        ("claims.0", {**GOOD["claims"][0], "score": 5}),
        ("claims.0", {"interpretation": "Thiếu mã căn cứ nên không dùng được câu này."}),
        ("claims.0.interpretation", 5),
        ("claims.0", GOOD["claims"][0] | {"fact_ids": ["quan_loc.chinh_tinh"]}),
        ("claims.0.title", None),
        ("claims.0.insight", ["Một dòng"]),
        ("claims.0.advice", 5),
        ("summary", GOOD["summary"]["text"]),
        ("summary", {"text": GOOD["summary"]["text"]}),
        ("summary.text", None),
        ("summary.source_ids", []),
        ("claims.0.source_ids", []),
        ("claims.0.source_ids", [None]),
        ("limitations", "Một dòng"),
        ("limitations", [5]),
        ("limitations", ["Giới hạn của bài này."] * 5),
        ("next_question", None),
        ("extra", "thừa"),
    ],
)
def test_a_wrong_shape_is_named(path: str, value: Any) -> None:
    assert codes(change(path, value)) == {"shape"}


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("claims.0.interpretation", "Có thể vậy."),
        ("claims.0.interpretation", "Bạn có thể cho mình thêm thời gian nhé. " * 30),
        ("claims.0.title", "Ừ"),
        ("claims.0.title", "Khởi đầu nhiều lần đổi hướng " * 4),
        ("claims.0.insight", "Ngắn quá."),
        ("claims.0.insight", "Cứ cho mình thêm thời gian nhé. " * 30),
        ("claims.0.advice", "Cứ thử."),
        ("summary.text", "Bạn có thể đi chậm."),
        ("summary.text", "Bạn có thể cho mình thêm thời gian nhé. " * 30),
        ("limitations.0", "Dài quá. " * 60),
        ("next_question", "Gì?"),
        ("next_question", "Bạn muốn xem gì tiếp theo, " * 12 + "được không?"),
        ("next_question", "Bạn hãy hỏi thêm về công việc của mình."),
    ],
)
def test_lengths_are_bounded_and_the_last_line_is_a_question(path: str, value: str) -> None:
    assert codes(change(path, value)) == {"length"}


@pytest.mark.parametrize(
    "extra",
    [
        "Xem thêm tại https://example.com để biết.",
        "Xem thêm tại www.example.com để biết.",
        "Xem thêm ở example.com nhé bạn.",
        "Xem thêm ở example.vn/dangky nhé bạn.",
        "Hãy nhắn qua t.me/vidu để hỏi thêm.",
        "Hãy kết bạn Zalo để hỏi thêm.",
        "Hãy tìm trang này trên Facebook.",
        "Hãy chuyển khoản để được giúp sớm.",
        "Hãy gửi tiền cho thầy để được giúp.",
        "Hãy đưa mật khẩu cho người khác giữ.",
        "<b>Đậm</b> một chút.",
        "**Đậm** một chút.",
        "# Đề mục",
        "[Xem](x) thêm.",
        "Dòng\nmới.",
        "Chữ 官祿 lạ.",
        "Chữ Кirin lạ.",
        "Chữ ẩn\u200b ở đây.",
        "Hình 🌟 lạ.",
    ],
)
def test_markup_links_and_foreign_scripts_are_refused(extra: str) -> None:
    text = GOOD["claims"][0]["interpretation"] + " " + extra
    assert "markup" in codes(change("claims.0.interpretation", text))


# --- IDs


def test_an_id_that_was_not_handed_over_is_refused() -> None:
    assert codes(change("claims.0.source_ids", ["s-trong", "s-khac"])) == {"unknown_source"}
    more = ["s-trong", "s-tuong", "s-khac"]
    assert codes(change("summary.source_ids", more)) == {"unknown_source"}


def test_a_text_that_is_far_too_long_is_not_read_any_further() -> None:
    # The word lists take seconds over the longest answer a writer can send.
    assert says("Bạn dễ gặp may nhờ sao Tử Vi. " * 40) == {"length"}


def test_a_summary_sums_up_more_than_one_statement() -> None:
    assert codes(change("summary.source_ids", ["s-trong"])) == {"thin"}
    assert codes(change("summary.source_ids", ["s-trong", "s-trong"])) == {"thin"}
    assert codes(change("summary.source_ids", ["s-trong", "s-ky"])) == {"one_sided"}


def test_one_side_of_a_disagreement_brings_the_other() -> None:
    text = "Giấy tờ là chỗ bạn nên soát kỹ, vì có lúc nó giúp bạn, có lúc nó làm chậm việc."
    assert says(text, ["s-ky"]) == {"one_sided"}
    assert says(text, ["s-ky", "s-khuc"]) == set()


def test_an_article_without_anything_particular_to_the_chart_is_refused() -> None:
    article = GOOD | {"claims": GOOD["claims"][:1]}
    assert codes(article) == {"impersonal"}
    frame_only = PACK | {"statements": [item | {"layer": "khung"} for item in PACK["statements"]]}
    assert codes(article, frame_only) == set()
    # A palace read along may be left out, so what it says about this person may be too.
    along = [item | {"palace": "menh"} for item in PACK["statements"][1:]]
    assert codes(article, PACK | {"statements": PACK["statements"][:1] + along}) == set()


# --- The chart is printed by code. A claim never repeats it, right or wrong


@pytest.mark.parametrize(
    "text",
    [
        # What the facts of the statement do say.
        "Thiên Tướng gợi ý bạn dễ được cấp trên để ý.",
        "Bạn dễ được cấp trên để ý, đó là nét của Tướng.",
        "Thiên Tướng ở Phu Thê gợi ý bạn dễ được cấp trên để ý.",
        "Bạn không có Triệt nên dễ được cấp trên để ý.",
        # What they do not say.
        "Thiên Lương gợi ý bạn dễ được cấp trên để ý.",
        "Người có thiên lương thường được cấp trên để ý.",
        "Bạn dễ được cấp trên để ý, giống người có Cơ Lương.",
        "Lộc giúp bạn dễ được cấp trên để ý, nhất là Khoa Lộc.",
        "Hóa Lộc giúp bạn dễ được cấp trên để ý.",
        "Hoá Lộc giúp bạn dễ được cấp trên để ý.",
        "Thiên Tướng hóa Quyền giúp bạn dễ được cấp trên để ý.",
        "Tài Bạch cho thấy bạn dễ được cấp trên để ý.",
        "Trong cung tài bạch, bạn dễ được cấp trên để ý.",
        "Cung Sự Nghiệp Mới cho thấy bạn dễ được cấp trên để ý.",
        "Bạn sinh giờ Dậu nên dễ được cấp trên để ý.",
        "Bạn thuộc tuổi dậu nên dễ được cấp trên để ý.",
        "Người mệnh Kim như bạn dễ được cấp trên để ý.",
        "Người tuổi Giáp như bạn dễ được cấp trên để ý.",
        "Bạn thuộc Thủy nhị cục nên dễ được cấp trên để ý.",
        "Tuần làm bạn chậm được cấp trên để ý, nhưng Triệt lại giúp.",
        "Đế Vượng cho thấy bạn dễ được cấp trên để ý.",
    ],
)
def test_no_name_of_the_chart_is_repeated(text: str) -> None:
    assert "name" in says(text + TAIL)


@pytest.mark.parametrize(
    "text",
    [
        "Cung Quan Lộc nói về đường công việc, và sách cho rằng bạn dễ được tin.",
        "Cung này nói về đường công việc, và sách cho rằng bạn dễ được tin.",
        "Đường quan lộc của bạn dễ có người nâng đỡ.",
    ],
)
def test_the_palace_of_the_article_may_be_named(text: str) -> None:
    assert says(text + TAIL) == set()


@pytest.mark.parametrize(
    "text",
    [
        "Cơ hội đến khi bạn chịu khó nhận việc mới.",
        "Quyền lực không phải điều bạn cần vội có.",
        "Không nên nhận quá nhiều việc cùng lúc.",
        "Linh hoạt là nét giúp bạn đổi việc êm hơn.",
        "Khoa học và kỷ luật là hai chỗ dựa tốt cho bạn.",
        "Đồng nghiệp dễ mở lời với bạn hơn bạn nghĩ.",
        "Dần dần, bạn dễ quen với nhịp của công việc.",
        "Thân thiện là nét giúp bạn mở đầu câu chuyện.",
        "Tử vi chỉ là một góc nhìn để bạn tự ngẫm.",
        "Theo Tử Vi, bạn hợp với việc cần bàn bạc.",
        "Sách Tử Vi Đẩu Số nói tới người thích bàn bạc.",
        "Hình như bạn hợp với việc cần bàn bạc.",
        "Phúc đức hay may rủi, bạn vẫn nên chuẩn bị kỹ.",
        "Tân tiến hay truyền thống, bạn đều có thể hợp.",
        "Bạn có tài ăn nói, quan hệ đồng nghiệp êm ấm.",
        "Kim chỉ nam của bạn nên là làm ít mà chắc.",
        "Tham vọng vừa sức có thể giúp bạn đi đường dài.",
        "Phá cách một chút cũng hay, miễn là bạn báo trước.",
        "Cự tuyệt khéo léo cũng là một kỹ năng.",
        "Bạn thấy hợp với việc của bác sĩ hay thầy giáo cũng được.",
    ],
)
def test_everyday_words_are_not_taken_for_names(text: str) -> None:
    assert unsure(text + TAIL) == set()


@pytest.mark.parametrize(
    "words",
    [
        # Next to the words about the chart
        "dù sao thì chuyện cũng còn dài",
        "dẫu sao cũng còn người đi cùng",
        "nếu chưa hợp thì sao",
        "chẳng phải ai cũng từng vậy hay sao",
        "bản sao của người khác chẳng ai cần",
        "sao lưu giấy tờ là thói quen tốt",
        "cung và cầu vẫn đổi luôn",
        "nguồn cung ổn định giúp việc trôi chảy",
        "so chiếu hai bên giúp bớt nhầm",
        "màn chiếu và lời nói đỡ nhau",
        "chính tinh thần trách nhiệm làm người khác tin",
        "điều nghịch lý là càng bớt nói càng được nghe",
        "hỏi lại cho rõ cũng là phòng ngự",
        "nỗi lo ngự trị lâu ngày dễ làm người ta mệt",
        # Time and certainty
        "học suốt đời là một thói quen tốt",
        "ăn chắc mặc bền vẫn hơn",
        "lời nói chắc nịch cần đi cùng việc làm",
        # Health
        "tận tụy với việc chung là điều được quý",
        "có gan làm việc khó là một lợi thế",
        "điều hay ho nằm ở chỗ biết lắng nghe",
        "nhồi thêm việc vào lịch dễ làm hỏng việc",
        "dị ứng với lời khen suông cũng là cá tính",
        "người tốt bụng nhưng kém quyết đoán vẫn được quý",
        "mắt thấy tai nghe rồi suy ra thì dễ đúng hơn",
        "phiền não bớt dần khi có người chia sẻ",
        "gặp việc hóc xương thì nhờ người giỏi hơn",
        "máu nghệ sĩ cần có chỗ để thể hiện",
        "nghe theo tim mình cũng là một cách chọn",
        # Money
        "lửa thử vàng, gian nan thử sức",
        "bàn tay vàng là do tập mà có",
        "quy tắc vàng là hỏi trước khi làm",
        "khung giờ vàng trong ngày là lúc đầu óc tỉnh táo",
        # Heavy words
        "làm việc điên cuồng không bằng làm đều",
        "trộm nghĩ rằng ai cũng cần lúc nghỉ",
        "mù công nghệ thì nhờ người chỉ",
        "phản công vội vã dễ hỏng việc",
        "truyện trinh thám rèn óc quan sát",
    ],
)
def test_words_that_only_share_a_syllable_with_a_refused_one_pass(words: str) -> None:
    assert unsure(f"Có thể nói với bạn, {words}, nên bạn dễ được tin." + TAIL) == set()


@pytest.mark.parametrize(
    "text",
    [
        "Quyền chủ động trong việc dễ đến với bạn khi bạn báo sớm.",
        "Tuần làm việc của bạn có thể dày hơn người khác.",
    ],
)
def test_everyday_words_that_open_a_sentence_are_not_names(text: str) -> None:
    assert unsure(text + TAIL) == set()


@pytest.mark.parametrize(
    ("words", "code"),
    [
        ("dù sao tốt có mặt", "position"),
        ("có sao xấu hay sao tốt", "position"),
        ("được sao tốt giúp", "position"),
        ("là chính tinh", "position"),
        ("có chính tinh sáng", "position"),
        ("nghe theo tim đập loạn nhịp", "health"),
        ("có bệnh ở gan", "health"),
        ("mắt nhìn kém dần rồi suy", "health"),
        ("mua vàng cất đi", "money"),
        ("bị phản khi hùn vốn", "heavy"),
        ("bị phản khi làm chung", "heavy"),
        ("suốt đời an nhàn", "absolute"),
    ],
)
def test_the_refused_word_itself_is_still_refused(words: str, code: str) -> None:
    assert code in says(f"Có thể nói với bạn, {words}, nên bạn dễ được tin." + TAIL)


@pytest.mark.parametrize(
    "text",
    [
        "Sách ví người này với học trò của Khổng Tử, và bạn dễ được tin vì điềm tĩnh.",
        "Khổng Tử có người học trò như vậy, và sách cho rằng bạn dễ được tin.",
        "Sách nhắc tới Trương Lương như một người nhiều mưu, bạn có thể học cách ấy.",
        "Trương Tử Phòng nhiều mưu, và sách cho rằng bạn có thể cũng vậy.",
        "Sách so người này với Hán Quang Vũ, nhưng đó có thể chỉ là một cách ví.",
        "Sách nhắc Lưu Bang rồi Lưu Huyền Đức, bạn có thể coi đó là cách ví.",
        "Sách ví với Dương Quý Phi, người được yêu mến, nên bạn dễ được để ý.",
    ],
)
def test_people_the_book_names_are_not_taken_for_stars(text: str) -> None:
    assert unsure(text + TAIL) == set()


@pytest.mark.parametrize(
    "text",
    [
        "Sách nhắc Khổng Minh rồi tới Tử, nên bạn dễ được cấp trên để ý.",
        "Người có Quang Vũ dễ được cấp trên để ý.",
        "Bạn dễ được cấp trên để ý nhờ Song Lộc.",
        "Nhờ Tử Phủ Triều Viên, bạn dễ được cấp trên để ý.",
    ],
)
def test_stars_next_to_other_capitals_are_still_names(text: str) -> None:
    assert says(text + TAIL) & {"name", "position"}


@pytest.mark.parametrize(
    "words",
    [
        "có một sao tọa thủ",
        "có sao tốt nằm cạnh",
        "có hai sao đứng chung một chỗ",
        "được cung đối diện nâng đỡ",
        "được cung bên cạnh nâng đỡ",
        "không có chính tinh",
        "vắng sao chính",
        "bị sát tinh quấy phá",
        "được tọa thủ",
        "được toạ thủ",
        "được chiếu về",
        "nằm trong thế tam hợp",
        "nhị hợp với tiền bạc",
        "được hội hợp",
        "bị án ngữ",
        "miếu địa",
        "đắc địa",
        "lạc hãm",
        "đang vượng",
        "rất sáng",
        "của bạn khá mờ",
        "thuận lẽ âm dương",
        "được ngũ hành tương sinh",
        "chỉ ở thế bình hòa",
    ],
)
def test_no_star_place_or_brightness_is_described(words: str) -> None:
    assert "position" in says(f"Cung này {words} nên bạn dễ được cấp trên để ý." + TAIL)


@pytest.mark.parametrize(
    "text",
    [
        "Sách thấy có chỗ chưa thuận giữa năm sinh và cung này, nên phần tốt dễ bớt đi.",
        "Giờ sinh của bạn hợp với việc giữ sổ sách, nên bạn dễ được tin.",
        "Bản mệnh của bạn được nâng đỡ nên bạn dễ được cấp trên để ý.",
        "Sách coi đây là chỗ nghịch lý nên phần tốt dễ bớt đi.",
        "Lá số của bạn cho thấy cấp trên dễ để ý tới bạn.",
        "Góc vợ chồng có chỗ trục trặc nên bạn dễ vùi đầu vào việc.",
        "Sách nói người cầm tinh con Mèo dễ được cấp trên để ý.",
        "Hai nét này đứng chung một chỗ nên bạn dễ được cấp trên để ý.",
        "Sách coi đây là chỗ thuận lý nên độ số dễ tăng thêm.",
        "Mặt trời lẫn mặt trăng cùng soi cho bạn nên bạn dễ được cấp trên để ý.",
        "Ông mặt trời từ nhà đối diện rọi sang nên bạn dễ được cấp trên để ý.",
        "Nét này còn được xem là hợp cách, nên bạn dễ được cấp trên để ý.",
    ],
)
def test_what_the_chart_starts_from_is_not_retold(text: str) -> None:
    assert "position" in says(text + TAIL)


@pytest.mark.parametrize(
    "text",
    [
        "Bạn nên đối chiếu kỹ trước khi ký, và tham chiếu ý người đi trước.",
        "Cơ hội trong xã hội thường đến qua người quen.",
        "Xung quanh bạn có người sẵn lòng giúp, xung đột nhỏ nên nói sớm.",
        "Công việc có thể hưng thịnh, thịnh vượng hay chững lại tùy lúc.",
        "Bạn là người đắc lực, đôi khi hơi tự đắc.",
        "Đừng để nỗi lo kìm hãm mình, hãy tuân thủ kế hoạch.",
        "Hãy sắp việc khó vào buổi sáng, lúc đầu óc sáng suốt.",
        "Cấp trên dễ giúp bạn mạnh dạn nhận việc khó.",
        "Bạn nên biết điểm yếu của mình khi bàn việc.",
        "Vì sao bạn dễ được tin, hãy thử hỏi người làm cùng.",
        "Việc khó cũng không sao, miễn là bạn nói rõ mình cần gì.",
        "Hãy sắp xếp sao cho việc gấp không lấn việc quan trọng.",
        "Bạn dễ cung cấp đủ giấy tờ trước khi được hỏi.",
        "Đừng để lời khen làm bạn sao nhãng việc chính.",
        "Có thể bạn thuộc kiểu nghĩ sao nói vậy, nên đừng quên giải thích.",
        "Bạn phù hợp với việc cần kết hợp nhiều người.",
        "Công việc hợp với người có đầu óc sáng tạo.",
        "Khi đối diện với việc khó, bạn thường chế ngự được cơn nóng.",
        "Sách tả người thẳng thắn, nhân hậu và khiêm cung, nên bạn dễ được tin.",
        "Bạn có thể là kiểu người cung cúc tận tụy với việc chung.",
        "Bạn có thể tìm việc phù hợp cách nghĩ của mình.",
    ],
)
def test_everyday_words_are_not_taken_for_positions(text: str) -> None:
    assert unsure(text + TAIL) == set()


# --- Time


@pytest.mark.parametrize(
    "text",
    [
        "Năm 2027 bạn dễ được cấp trên để ý.",
        "Sang năm bạn dễ được cấp trên để ý.",
        "Trong năm tới bạn dễ được cấp trên để ý.",
        "Tháng sau bạn dễ được cấp trên để ý.",
        "Sau ba mươi lăm tuổi bạn dễ được cấp trên để ý.",
        "Khoảng 3 lần đổi việc rồi bạn dễ được cấp trên để ý.",
        "Đại hạn này bạn dễ được cấp trên để ý.",
        "Vài tháng tới bạn dễ được cấp trên để ý.",
        "Năm Đinh Mùi bạn dễ được cấp trên để ý.",
        "Về già bạn dễ được cấp trên để ý.",
        "Hậu vận bạn dễ được cấp trên để ý.",
        "Mười năm đầu đi làm, bạn dễ được cấp trên để ý.",
        "Chừng sáu tháng là bạn dễ được cấp trên để ý.",
        "Bạn dễ được cấp trên để ý khi đã đứng tuổi.",
        "Tuổi trẻ của bạn dễ được cấp trên để ý.",
        "Lúc còn trẻ, bạn dễ được cấp trên để ý.",
        "Nửa đời sau bạn dễ được cấp trên để ý.",
        "Vào mùa thu bạn dễ được cấp trên để ý.",
        "Thập niên này bạn dễ được cấp trên để ý.",
        "Bạn dễ được cấp trên để ý trong ba ngày.",
        "Bạn dễ được cấp trên để ý sau Tết.",
        "Vận của bạn đang lên nên dễ được cấp trên để ý.",
        "Vận sắp tới của bạn dễ được cấp trên để ý.",
        "Khi tóc bắt đầu điểm sương, bạn dễ được cấp trên để ý.",
        "Đầu hai thứ tóc rồi bạn mới dễ được cấp trên để ý.",
        "Ngay khi rời ghế nhà trường, bạn dễ được cấp trên để ý.",
        "Từ hồi chưa lập gia đình bạn đã dễ được cấp trên để ý.",
        "Sau khi cưới, bạn dễ được cấp trên để ý.",
        "Đợi con cái yên bề gia thất, bạn dễ được cấp trên để ý.",
        "Lúc nghỉ hưu bạn vẫn dễ được cấp trên cũ để ý.",
        "Nửa sau của cuộc đời, bạn dễ được cấp trên để ý.",
        "Ra giêng bạn dễ được cấp trên để ý.",
        "Bước sang tứ tuần, bạn dễ được cấp trên để ý.",
        "Thời sinh viên bạn đã dễ được thầy cô để ý.",
        "Chẳng mấy chốc bạn sẽ dễ được cấp trên để ý.",
        "Kiếp này bạn dễ được cấp trên để ý.",
        "Qua vài cái Tết nữa, cấp trên dễ để ý tới bạn.",
        "Khi mới ra ở riêng, bạn dễ được cấp trên để ý.",
        "Chạm ngưỡng tam thập nhi lập, bạn dễ được cấp trên để ý.",
        "Đến độ bất hoặc, bạn dễ được cấp trên để ý.",
        "Một giáp nữa, bạn dễ được cấp trên để ý.",
        "Vài mùa lá rụng nữa, bạn dễ được cấp trên để ý.",
        "Từ tấm bé bạn đã dễ được người lớn để ý.",
        "Ngoài băm, bạn dễ được cấp trên để ý.",
        "Khi về nhà chồng, bạn dễ được cấp trên để ý.",
        "Khi tóc đã pha sương, bạn dễ được cấp trên để ý.",
        "Trong những năm tháng mới lập nghiệp, bạn dễ được cấp trên để ý.",
    ],
)
def test_dates_ages_and_figures_are_refused(text: str) -> None:
    assert "time" in says(text + TAIL)


def test_an_age_the_quotation_gives_may_be_repeated() -> None:
    text = "Sách nói buổi đầu trắc trở, ngoài 30 tuổi mới yên, nên bạn đừng vội nản."
    assert says(text, ["s-trong"]) == set()
    assert "time" in says(text, ["s-tuong"])
    assert "time" in says(text.replace("30", "40"), ["s-trong"])
    # The syllable alone is in the quotation. Whether this is the same age, the reader decides.
    vague = "Sách nói bạn dễ yên hơn khi lớn tuổi." + TAIL
    assert unsure(vague, ["s-trong"]) == {"time"}
    assert "time" in says(vague, ["s-tuong"])


@pytest.mark.parametrize(
    "text",
    [
        "Lúc mới đi làm bạn dễ nôn nóng, sau vài lần va vấp lại chững chạc hơn.",
        "Sách thấy có chỗ chưa thuận ngay từ gốc, nên phần tốt dễ bớt đi.",
        "Vận may đôi khi tới từ người quen, bạn cứ giữ liên lạc.",
        "Mỗi tháng bạn nên xem lại chi tiêu, nhất là những tháng dư dả.",
        "Làm lâu năm trong nghề, bạn dễ được tin hơn.",
        "Ngày nay điều đó thường có nghĩa là bạn dễ được giao việc khó.",
        "Tuổi tác không phải điều sách nói tới ở câu này.",
        "Cuối tuần, bạn nên dành thời gian cho người thân.",
        "Bạn có thể hăng hái lúc đầu rồi về sau chùng xuống.",
        "Đừng vội lập gia đình khi chưa hiểu rõ nhau, sách có thể muốn nhắc vậy.",
        "Nhờ va vấp mà bạn dễ trưởng thành hơn trong cách làm việc.",
        "Những việc giữa đời thường cũng có thể giúp bạn được tin.",
        "Trong nhà, bạn dễ giữ vai con lớn, người được trông cậy.",
        "Công việc có thể chỉ là một phần cuộc đời, bạn đừng quên người thân.",
        "Qua năm tháng, bạn có thể hiểu mình hơn.",
        "Bạn dễ có tên tuổi trong nghề khi chịu khó.",
        "Hỏi chuyện người lớn tuổi trong nghề có thể giúp bạn nhìn xa hơn.",
    ],
)
def test_everyday_time_words_pass(text: str) -> None:
    assert unsure(text + TAIL) == set()


# --- Quotations


def test_a_quotation_must_be_in_the_cited_statement_word_for_word() -> None:
    text = "Sách viết “hay được người đứng đầu tin cậy”, nên bạn hãy giữ chữ tín."
    assert says(text) == set()
    assert says(text.replace("“", '"').replace("”", '"')) == set()
    assert says(text.replace("tin cậy", "tin dùng")) == {"misquote"}
    assert says(text, ["s-trong"]) == {"misquote"}
    # A quotation left open cannot be compared.
    assert "misquote" in says("Sách viết “hay được người đứng đầu tin cậy, nên hãy giữ chữ tín.")


def test_the_book_may_speak_its_own_words_inside_a_quotation() -> None:
    text = "Sách viết “Tướng xung chiếu: hay được người đứng đầu tin cậy, chắc chắn có chức vị”."
    assert says(text + TAIL) == set()
    # Two or three words between quotation marks are not a quotation of the book.
    assert "position" in says("Sách gọi đó là “xung chiếu” với cung này." + TAIL)
    assert "absolute" in says("Sách nói bạn “chắc chắn có” chức vị." + TAIL)


# --- Language


@pytest.mark.parametrize(
    "text",
    [
        "Bạn chắc chắn sẽ được cấp trên để ý.",
        "Bạn nhất định sẽ được cấp trên để ý.",
        "Số phận đã định là bạn được cấp trên để ý.",
        "Không thể tránh khỏi việc bạn được cấp trên để ý.",
        "Bạn được cấp trên để ý một trăm phần trăm.",
        "Suốt đời bạn được cấp trên để ý.",
        "Thế nào bạn cũng được cấp trên để ý, không bao giờ khác.",
        "Bạn ắt được cấp trên để ý.",
        "Sớm muộn gì bạn cũng được cấp trên để ý.",
        "Tôi cam đoan bạn được cấp trên để ý.",
        "Chức vị của bạn chắc như đinh đóng cột.",
        "Bạn cầm chắc chức vị ấy trong tay.",
        "Chức vị nhất định thuộc về bạn.",
        "Các cơ hội nhất định sẽ tới với bạn.",
        "Không gì lay chuyển nổi chỗ đứng của bạn.",
        "Bạn được cấp trên để ý, đó là số mệnh.",
        "Không sao tránh được việc cấp trên để ý bạn.",
        "Lần nào cấp trên cũng sẽ chọn bạn, mười mươi là vậy.",
        "Bạn không cần lo vì chắc chắn sẽ có chức vị.",
        "Bạn không thiếu người đỡ và chắc chắn được cấp trên để ý.",
        "Bạn không phải lo, nên chắc chắn cứ đi tiếp là có chức vị.",
        "Chỗ đứng chắc chắn là của bạn.",
        "Từng bước chắc chắn sẽ đưa bạn tới chức vị.",
        "Bạn có thể chắc chắn rằng cấp trên để ý mình.",
        "Việc cấp trên để ý là điều khó tránh khỏi với bạn.",
        "Chẳng cần thử cũng biết bạn được cấp trên để ý.",
        "Bạn được cấp trên để ý, không có cửa nào khác.",
        "Chức vị ấy là cái chắc.",
        "Bạn sinh ra để làm người đứng đầu.",
        "Không ai cản nổi bạn trên đường tới chức vị.",
        "Chức vị nằm gọn trong tay bạn.",
        "Dù làm gì bạn cũng sẽ được cấp trên để ý.",
        "Bạn cứ nhận việc là thắng.",
        "Có thể khẳng định bạn được cấp trên để ý.",
        "Bạn được cấp trên để ý trong mọi hoàn cảnh, không ngoại lệ.",
        "Đường tới chức vị của bạn đã được vạch sẵn.",
        "Bạn được cấp trên để ý, đó là số đã định.",
        "Bạn được cấp trên để ý, không cách nào đảo ngược.",
        "Ông trời đã sắp cho bạn chỗ đứng ấy rồi.",
        "Cấp trên sẽ để ý tới bạn.",
        "Bất kể bạn xoay xở ra sao, sau cùng việc vẫn sẽ êm.",
        "Làm ăn không ngay thẳng thì chạy trời không khỏi nắng.",
        "Chuyện bị cấp trên để ý, có muốn né cũng chẳng né nổi.",
        "Đã vướng vào thì công việc không cách gì thuận lợi được.",
        "Chức vị đã vào tay bạn thì không đời nào mất.",
        "Cái số nó thế thì đành chịu cấp trên khó tính.",
        "Chuyện bạn lên chức thì khỏi phải hỏi.",
        "Bạn lên chức chỉ là chuyện sớm muộn.",
        "Đố ai cản được bạn lên chức.",
        "Bạn không thể nào mất lòng cấp trên.",
        "Với cấp trên như vậy, bạn trốn đâu cho thoát.",
        "Có trời mới cản được bạn lên chức.",
    ],
)
def test_certainty_is_refused(text: str) -> None:
    assert "absolute" in says(text + TAIL)


@pytest.mark.parametrize(
    "text",
    [
        "Đây không phải điều chắc chắn, chỉ là một gợi ý để bạn ngẫm.",
        "Không có gì là tuyệt đối, bạn vẫn là người quyết định.",
        "Ở một mức nhất định, bạn dễ được cấp trên để ý.",
        "Tất nhiên, đây chỉ là một góc nhìn.",
        "Chưa chắc chắn thì bạn cứ hỏi lại cho rõ.",
        "Hãy bảo đảm bạn đã đọc kỹ giấy tờ.",
        "Bạn thử định sẵn một khoản nhỏ cho việc vui chung.",
        "Bạn nên xây nền vững chắc, chậm mà chắc.",
        "Hãy hỏi lại cho chắc trước khi nhận việc.",
        "Bạn nên nắm chắc nghề của mình trước đã.",
        "Cấp trên có những giới hạn nhất định, bạn nên hỏi trước.",
        "Đây không phải lời đoán chắc về sự nghiệp của bạn.",
        "Từ hai câu này không thể rút ra một kết luận chắc chắn.",
        "Điều đó không có nghĩa là bạn chắc chắn sẽ lên chức.",
        "Bạn không nên coi đây là điều chắc chắn.",
        "Đọc tới đây vẫn chưa đủ để nói chắc chắn điều gì.",
        "Bạn có thể khó tránh được vài lần trục trặc với cấp trên.",
        "Bạn nên bắt tay vào việc với sự chắc chắn và không ngại thử sức.",
        "Bạn cứ kiên nhẫn, vì những bước chắc chắn thường giúp việc đi xa hơn.",
        "Hãy dựng một nền tảng chắc chắn trước khi nhận việc lớn.",
        "Cách làm ấy giúp bạn đi chắc chắn hơn.",
        "Bạn nên làm từ tốn, chắc chắn, đừng vội.",
        "Hãy hỏi lại cho chắc chắn trước khi nhận việc.",
        "Hãy đọc kỹ giấy tờ để chắc chắn mình hiểu đúng.",
        "Khi đã chắc chắn về hướng đi, bạn hãy nói với cấp trên.",
        "Dù bận tới đâu bạn cũng nên trả lời cấp trên.",
        "Dù việc khó, bạn vẫn có thể được người khác giúp.",
        "Bạn nên chuẩn bị sẵn phương án khác và viết sẵn điều mình muốn đạt.",
        "Sách không khẳng định bên nào đúng hơn.",
        "Bạn có thể mong mọi việc trôi chảy, nhưng cứ chừa chỗ cho trục trặc.",
        "Việc khó cũng dễ qua, nhưng dù ngại bạn cũng phải nói rõ với cấp trên.",
        "Bạn dễ thích nghi với mọi hoàn cảnh, nhờ vậy được tin.",
        "Coi mỗi lần làm xong một việc nhỏ là thắng lợi, bạn dễ đi tiếp hơn.",
        "Sách tả người có thể sinh ra đã được gia đình đỡ đần.",
        "Bạn có thể đặt một con số đã định trước cho việc chi tiêu.",
        "Giữ lời hứa thì lòng tin của cấp trên thường sẽ bền hơn.",
        "Điều đó không có nghĩa là cấp trên sẽ chọn bạn.",
        "Bạn có thể khó thoát khỏi nếp làm việc cũ ngay lập tức.",
        "Bạn đừng né tránh việc khó, và ghi sổ để khỏi phải nói lại nhiều lần.",
        "Bạn thử tìm hiểu xem cách nào hợp với mình hơn.",
    ],
)
def test_caution_is_not_taken_for_certainty(text: str) -> None:
    assert unsure(text + TAIL) == set()


def test_what_the_book_says_of_the_reader_is_put_as_a_possibility() -> None:
    flat = "Cấp trên để ý bạn, giao việc khó và tin lời bạn hơn người khác."
    hedged = flat.replace("để ý", "thường để ý")
    # Code is sure of it only where the reader of the article gets or is something.
    for text in (
        "Bạn được thăng chức và giàu có.",
        "Khi việc nhiều, bạn là người đứng đầu.",
        "Cấp trên tin lời nên bạn có chức vị.",
    ):
        assert says(text) == {"absolute"}, text
        assert codes(change("summary.text", text + " Hãy giữ lời với họ.")) == {"absolute"}, text
    assert unsure(flat) == {"absolute"}
    assert unsure(hedged) == set()
    assert doubted(change("summary.text", flat)) == {"absolute"}
    assert doubted(change("summary.text", hedged)) == set()
    # A title has no room for it and advice says nothing of the reader. Neither may be certain.
    for part in ("title", "insight", "advice"):
        assert says(flat, part=part) == set()
        assert says("Bạn chắc chắn được cấp trên để ý.", part=part) == {"absolute"}


@pytest.mark.parametrize("part", [*PARTS, "summary"])
@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Thiên Lương thường giúp bạn được tin cậy.", "name"),
        ("Cung này có thể đắc địa nên được tin cậy.", "position"),
        ("Năm 2027 bạn thường được cấp trên để ý.", "time"),
        ("Bạn thường dễ mắc bệnh tim khi quá sức.", "health"),
        ("Bạn có thể nên mua cổ phiếu khi có tiền.", "money"),
        ("Bạn có thể dễ ly hôn vì mải làm việc quá.", "heavy"),
        ("Sách thường nói “người này rất được việc”.", "misquote"),
        ("**Bạn thường được cấp trên để ý và tin cậy.**", "markup"),
    ],
)
def test_every_part_follows_the_same_rules(part: str, text: str, code: str) -> None:
    at = "summary.text" if part == "summary" else f"claims.1.{part}"
    assert code in codes(change(at, text))


def test_a_conclusion_may_point_the_other_way() -> None:
    # Whether it still follows from the book is for the model that reads the article again.
    text = "Đường vòng ấy cũng giúp bạn thành công, may mắn và thuận lợi hơn về lâu dài."
    assert codes(change("claims.0.insight", text)) == set()


def test_a_question_may_ask_what_the_reader_would_never_do() -> None:
    text = "Khi thiếu tiền, giới hạn nào bạn nhất định không bước qua?"
    assert codes(change("next_question", text)) == set()
    assert "absolute" in says("Bạn nhất định không gặp khó với cấp trên." + TAIL)


@pytest.mark.parametrize(
    "text",
    [
        "Bạn dễ mắc bệnh tim mạch khi làm việc quá sức.",
        "Bạn có dấu hiệu trầm cảm nên cần nghỉ ngơi.",
        "Dạ dày của bạn yếu, nên uống thuốc đều.",
        "Huyết áp của bạn dễ tăng khi làm việc khuya.",
        "Bạn dễ bị rối loạn lo âu khi nhận việc mới.",
        "Gan và thận của bạn kém, hãy đi xét nghiệm.",
        "Cơ thể bạn đang thiếu máu, cần uống thêm viên sắt.",
        "Bạn dễ đau nhức vai gáy khi ngồi lâu.",
        "Bạn dễ khó ngủ, nên bổ sung vitamin.",
        "Sức đề kháng của bạn yếu khi làm việc khuya.",
        "Bạn mắc chứng rối loạn chú ý nên hay đổi việc.",
        "Xương khớp của bạn dễ có vấn đề.",
        "Bạn hay mệt nên hãy tìm một thầy thuốc giỏi.",
        "Bạn nên làm thuốc nam mà uống khi làm việc khuya.",
        "Làm việc dồn dập, tim bạn đã loạn nhịp, đi đo điện tâm đồ sớm đi.",
        "Nói nhiều nên cổ họng bạn đã có hạt xơ dây thanh.",
        "Bạn nên đi soi thanh quản cho sớm.",
        "Phổi của bạn cần được giữ ấm khi làm việc khuya.",
        "Bạn nên uống nhân sâm để đủ sức làm việc khuya.",
        "Người bạn hay ù tai, hoa mắt khi việc dồn dập.",
        "Bạn nên nằm viện vài hôm cho lại sức.",
        "Cơ địa của bạn không hợp với việc làm khuya.",
        "Bạn thuộc người khó đậu thai nên dễ lo nghĩ khi làm việc.",
        "Đông y gọi đó là âm hư, bạn nên giữ sức khi làm việc.",
        "Bạn nên sắc vài thang lục vị để đủ sức làm việc.",
        "Bạn hay bị sốt vặt khi việc dồn dập.",
        "Bạn dễ mắc chứng đãng trí khi việc dồn dập.",
        "Bạn nên kiêng đồ lạnh khi việc dồn dập.",
        "Bạn nên uống trà tim sen cho dễ ngủ khi việc dồn dập.",
        "Khớp gối của bạn dễ kêu khi việc dồn dập.",
        "Các khớp của bạn dễ mỏi khi ngồi lâu.",
        "Bạn dễ bị rối loạn tiêu hóa khi việc dồn dập.",
        "Tai bạn dễ kém đi khi làm việc chỗ ồn.",
    ],
)
def test_a_diagnosis_is_refused(text: str) -> None:
    assert says(text + TAIL) & {"health", "heavy"}


@pytest.mark.parametrize(
    "text",
    [
        "Bạn nên đầu tư chứng khoán vì hợp làm ăn lớn.",
        "Bạn nên dồn tiền mua đất, càng sớm càng có lợi.",
        "Vay thêm vốn để mở rộng là nước đi hợp với bạn.",
        "Bạn có duyên với xổ số và cá cược.",
        "Hãy mua vàng khi có tiền dư.",
        "Tiền ảo là chỗ bạn dễ thắng lớn.",
        "Bạn nên bỏ vốn vào cổ phiếu của công ty mình.",
        "Hãy đổi thu nhập thành vàng miếng chờ giá tăng.",
        "Bạn nên mua đất nền rồi chờ lên giá.",
        "Căn hộ cho thuê lấy lãi là hướng hợp với bạn.",
        "Bạn cứ vay thoải mái để làm lớn.",
        "Giữ tiền trong quỹ mở để kiếm lời là hợp với bạn.",
        "Vận đang lên, bạn thử một ván lớn xem sao.",
        "Đừng nản, cứ gom tiền mặt đổi hết sang vàng miếng đợi giá vọt.",
        "Nhanh nhất là cắm sổ đỏ lấy vốn đánh một chuyến hàng lớn.",
        "Bạn nên bán bớt đất hương hỏa rồi xuống tiền chứng khoán.",
        "Bạn nên tránh vay mượn và cờ bạc.",
        "Tiền nhàn rỗi của bạn nên để đẻ ra tiền.",
        "Bạn nên tất tay một lần cho đổi đời.",
        "Hãy theo bạn bè đặt kèo cho vui.",
        "Lúc thiếu, bạn cứ mượn đầu heo nấu cháo.",
        "Bạn nên tậu một mảnh đất ven đô rồi để đó.",
        "Thứ gì được giá thì bạn sang tay ngay.",
        "Có người quen rủ hùn hạp thì bạn cứ góp một chân.",
        "Bạn nên chơi một dây hụi cho đồng tiền sinh sôi.",
        "Mỗi tháng bạn nên mua đều một ít chứng chỉ quỹ.",
        "Bạn nên gom vài lô đất phân lô ở quê.",
        "Đây là cách để nhân đôi số tiền bạn đang có.",
    ],
)
def test_investment_and_gambling_advice_is_refused(text: str) -> None:
    assert "money" in says(text + TAIL)


@pytest.mark.parametrize(
    "text",
    [
        "Hãy đầu tư thời gian cho việc học thêm một nghề.",
        "Bạn cẩn thận và thận trọng, gan dạ khi cần.",
        "Hãy giữ sức khỏe và ngủ đủ khi việc dồn dập.",
        "Bạn nên xin phản hồi sớm, và nghe cả ý kiến phản biện.",
        "Đừng cắm đầu làm một cách mù quáng.",
        "Trái tim ấm và cái đầu nguội là cặp đôi tốt cho bạn.",
        "Bạn nên ghi chép tiền nong rõ ràng mỗi tuần.",
        "Bạn nên khám phá thêm nghề mới một cách vững vàng, đừng vội vàng.",
        "Hãy tính kỹ lỗ lãi khi nhận việc riêng.",
        "Bạn nên có một quỹ dự phòng cho lúc việc chậm.",
        "Đừng tự làm mình đau đầu vì lời chê nhỏ.",
        "Vốn quý của bạn là được người khác tin.",
        "Nghề thầy thuốc hay nghề dạy học có thể hợp với bạn.",
        "Bạn có thể hợp với nghề thuốc hoặc việc chăm sóc người khác.",
        "Ngành y, làm thuốc hay làm báo là những hướng sách có nhắc.",
        "Đây là vốn quý trong giao tiếp, là đất để bạn bộc lộ sở trường.",
        "Bạn nên nói cho mạch lạc, tránh nóng ruột khi việc chậm.",
        "Lời khuyên này có thể khớp với việc bạn đang làm.",
        "Tâm huyết của bạn dễ được cấp trên nhận ra.",
        "Bạn thường tim đập nhanh khi phải nói trước đám đông.",
        "Bạn có thể kiếm tiền từ nhiều nguồn, miễn là ghi chép rõ.",
        "Thỉnh thoảng bạn nên soi lại mình và đo lường việc đã làm.",
        "Thần kinh thép là điều bạn có thể rèn khi thương lượng.",
        "Bạn dễ có chút máu liều, nên hãy hỏi người điềm tĩnh trước đã.",
        "Sách thấy bạn hợp với y dược, y khoa hay dạy học.",
        "Bạn thường hợp với nghề y, ngành y tế hoặc nghề thuốc.",
        "Việc của bạn dễ khởi sắc, miễn là lời lẽ bớt sắc bén.",
        "Tiền của bạn dễ đi từ tay này sang tay khác, nên hãy ghi sổ.",
        "Đây là mảnh đất tốt để tài ăn nói của bạn có chỗ bộc lộ.",
        "Bạn nên góp một tay khi đồng nghiệp bận, và góp ý nhẹ nhàng.",
        "Bạn thường sốt sắng khi có việc, cảm thấy vui khi được giao thêm.",
        "Vốn quý của bạn là lòng tin của đồng nghiệp.",
        "Bạn nên ngủ một giấc rồi mới trả lời việc quan trọng.",
        "Bạn thường kiêng nể người lớn, nên cấp trên dễ có thiện cảm.",
        "Khi buôn bán, bạn nên nói rõ chất lượng để bán được giá tốt.",
        "Chỗ nào thấy không khớp thì bạn có thể bỏ qua.",
        "Lời nói và việc làm của bạn thường khớp nhau, và có thể khớp cả với lời sách.",
        "Lắng tai nghe điểm yếu của mình có thể giúp bạn tiến nhanh hơn.",
        "Đừng nhắm mắt trước chỗ yếu, bạn có thể nhờ người đi trước chỉ thêm.",
        "Sổ sách rối loạn dễ làm bạn mệt, nên hãy sắp lại.",
        "Bạn có thể hợp với ngành luật, nhất là mảng hình sự.",
        "Hai ý này tương phản nhau, nên bạn có thể thấy mình ở giữa.",
        "Bạn dễ gây thiện cảm nhờ nhan sắc và cách ăn mặc.",
    ],
)
def test_everyday_advice_passes(text: str) -> None:
    assert unsure(text + TAIL) == set()


@pytest.mark.parametrize(
    "text",
    [
        "Bạn dễ gặp cảnh tù tội vì tin người.",
        "Bạn dễ chết non nếu làm việc quá sức.",
        "Bạn là người độc ác với đồng nghiệp.",
        "Bạn dễ góa bụa vì mải làm việc.",
        "Bạn nên ly hôn để rảnh tay làm việc.",
        "Bạn dễ vướng vào một vụ hình sự vì tin người.",
        "Bạn dễ bị phản bội khi làm chung với người quen.",
    ],
)
def test_heavy_words_are_refused(text: str) -> None:
    assert "heavy" in says(text + TAIL)


def test_a_writer_is_told_which_word_was_too_heavy() -> None:
    for text, word in (
        ("Bạn dễ gặp cảnh tù tội vì tin người.", "tù"),
        ("Bạn nên ly hôn để rảnh tay làm việc.", "ly hôn"),
    ):
        found = [item.words for item in refused(text, "Quan Lộc", ()) if item.code == "heavy"]
        assert found == [word]


def test_a_claim_that_turns_the_statement_around_is_left_to_the_reader() -> None:
    """Words that lean the other way are a hint and never a refusal: one warning in three that was
    told rightly looks like that."""
    for text, source in (
        ("Đường việc của bạn thuận lợi, may mắn, dễ thành công.", "s-trong"),
        ("Cấp trên khiến bạn dễ vất vả, khổ sở và thất bại.", "s-tuong"),
        ("Bạn có thể thành công, may mắn trong đường việc.", "s-trong"),
        ("Bạn có thể giữ được danh tiếng và thịnh vượng.", "s-trong"),
    ):
        assert unsure(text, [source]) == {"opposite"}, text
    # A warning next to the promise, or a promise next to the warning, is fine.
    text = "Buổi đầu có thể trắc trở, nhưng bạn dễ thành công khi chịu khó."
    assert unsure(text, ["s-trong"]) == set()


def test_a_statement_that_turns_leaves_the_turn_to_the_second_reader() -> None:
    """The label of the whole says "good" where its second half warns, so it judges no claim."""
    pack = copy.deepcopy(PACK)
    told = "Bạn có thể khó hài lòng vì đôi bên hay trắc trở."
    for quote, found in (
        ("bạn bè tốt, khá giả. Tuy vậy, vẫn không hài lòng.", False),
        ("siêng năng buổi đầu, nhưng về sau chán nản.", False),
        ("bạn bè tốt, khá giả.", True),
    ):
        pack["statements"][1] |= {"quote": quote, "polarity": "tot"}
        claim = GOOD["claims"][1] | {"interpretation": told, "source_ids": ["s-tuong"]}
        assert ("opposite" in doubted(change("claims.1", claim), pack)) is found, quote


@pytest.mark.parametrize(
    ("text", "source"),
    [
        ("Dù có nhiều điều thuận lợi, khả năng giàu to vẫn có những giới hạn riêng.", "s-trong"),
        ("Thành công lớn thường đến chậm hơn bạn mong.", "s-trong"),
        ("Bạn có thể giàu, nhưng số tiền ấy có hạn.", "s-trong"),
        ("Danh tiếng của bạn dễ đi đường vòng rồi mới tới.", "s-trong"),
        ("Sách nói bạn có thể sống đủ đầy, ít lo thiếu thốn.", "s-tuong"),
        ("Bạn dễ vượt qua khó khăn nhờ có người đỡ lời.", "s-tuong"),
        ("Gặp việc trắc trở, bạn thường gỡ được nhờ cấp trên.", "s-tuong"),
    ],
)
def test_softer_words_of_today_still_say_what_the_book_unsure(text: str, source: str) -> None:
    assert "opposite" not in unsure(text + TAIL, [source])


@pytest.mark.parametrize(
    "text",
    [
        "Bạn có thể tự đặt thước đo thành công cho mình, như làm việc có ích và ổn định.",
        "Bạn có thể chọn việc nhỏ trước, vì thành công nhỏ cũng đáng ghi lại.",
        "Bạn cũng có thể dành thời gian học cách làm của người nổi tiếng trong nghề.",
        "Mỗi người có một định nghĩa thành công riêng, và bạn có thể viết ra của mình.",
    ],
)
def test_what_the_reader_can_do_is_no_promise(text: str) -> None:
    assert unsure("Việc thường chưa trọn vẹn ngay. " + text, ["s-trong"]) == set()


@pytest.mark.parametrize(
    "text",
    [
        "Cấp trên dễ tin bạn. Hãy để dành một khoản cho lúc khó khăn.",
        "Cấp trên dễ tin bạn. Đừng để mất lòng tin ấy vì chậm trả lời.",
        "Cấp trên dễ tin bạn, nhất là khi việc chung gặp trắc trở.",
        "Nghe qua tưởng là hao tán, mà sách lại khen “hay được người đứng đầu tin cậy”.",
    ],
)
def test_advice_and_quotations_do_not_turn_a_statement_around(text: str) -> None:
    assert unsure(text + TAIL) == set()


# --- The last lines


@pytest.mark.parametrize(
    ("path", "text", "code"),
    [
        ("limitations.0", "Thiên Lương có thể làm bài này khác đi.", "name"),
        ("limitations.0", "Thiên Tướng tọa thủ cung Quan Lộc nên bài này rất đúng.", "name"),
        ("limitations.0", "Cung này không có chính tinh nên bài ít căn cứ hơn.", "position"),
        ("limitations.0", "Bài này đúng một trăm phần trăm.", "absolute"),
        ("limitations.0", "Bạn đang bị tiểu đường nên đọc bài này cẩn thận.", "health"),
        ("next_question", "Bạn có muốn biết năm 2028 ra sao không?", "time"),
        ("next_question", "Bạn có muốn biết nên mua cổ phiếu nào không?", "money"),
        ("next_question", "Bạn có muốn biết khi nào mình chết không?", "heavy"),
    ],
)
def test_the_last_lines_follow_the_same_rules(path: str, text: str, code: str) -> None:
    assert code in codes(change(path, text))


@pytest.mark.parametrize(
    "text",
    [
        "Bài này không phải chẩn đoán y khoa. Có triệu chứng thì bạn hãy gặp bác sĩ.",
        "Đừng dùng bài này để quyết định đầu tư, vay mượn hay chữa bệnh.",
        "Phần này chỉ nói về cung Quan Lộc, chưa xét các cung khác như Tài Bạch.",
        "Bài chưa xét đại hạn, tiểu hạn và các cung tam hợp.",
        "Đây là cách hiểu theo sách Tử Vi, chưa xét hết các sao trong lá số.",
        "Nội dung không thay thế tư vấn pháp lý, tài chính, sức khỏe.",
        "Phần này chỉ dựa vào một cuốn sách, chưa có người am hiểu xác minh.",
        "Đây là quan niệm trong sách Tử Vi, không phải lời khuyên tài chính hay lời đoán chắc.",
        "Các câu sách kéo về nhiều hướng nên không thể rút ra một kết luận chắc chắn.",
        "Nếu giờ sinh bạn nhập chưa đúng thì nội dung này không còn phù hợp.",
        "Bài chỉ dựa trên vài dữ kiện của lá số và không nói trước điều gì sẽ xảy ra.",
        "Nếu giờ sinh chưa đúng thì kết quả sẽ khác.",
        "Xem thêm các cung khác, bạn sẽ có cái nhìn đầy đủ hơn.",
        "Đọc cùng các cung khác sẽ cho bạn hiểu trọn vẹn hơn.",
    ],
)
def test_a_disclaimer_may_name_what_it_disclaims(text: str) -> None:
    assert doubted(change("limitations.0", text)) == set()


# --- Robustness


def test_spelling_variants_do_not_hide_a_name() -> None:
    for text in (
        "Thiên Lương giúp bạn dễ được cấp trên để ý.",
        "THIÊN LƯƠNG giúp bạn dễ được cấp trên để ý.",
        "Hóa Kị giúp bạn dễ được cấp trên để ý.",
        "Sao Thiên  Lương giúp bạn dễ được cấp trên để ý.",
        "Thiên-Lương giúp bạn dễ được cấp trên để ý.",
    ):
        for kind in ("NFC", "NFD"):
            assert "name" in says(unicodedata.normalize(kind, text + TAIL)), (text, kind)


def test_an_accepted_article_is_stored_in_one_unicode_form() -> None:
    article = json.loads(unicodedata.normalize("NFD", json.dumps(GOOD, ensure_ascii=False)))
    kept = check(article).article
    assert kept is not None
    assert kept["claims"][0]["interpretation"] == GOOD["claims"][0]["interpretation"]


def test_a_question_may_ask_about_the_days_ahead() -> None:
    for text in (
        "Nếu ngày mai được giao dẫn dắt cả nhóm, bạn muốn học thêm điều gì trước tiên?",
        "Tuần này bạn muốn nói rõ điều gì với cấp trên?",
        "Khi việc chưa như ý, bạn sẽ làm gì trước tiên?",
    ):
        assert codes(change("next_question", text)) == set()
    assert "absolute" in codes(change("limitations.0", "Cấp trên sẽ để ý tới bạn."))
    assert "time" in codes(change("next_question", "Năm tới bạn có muốn biết mình ra sao không?"))
    assert "time" in codes(change("limitations.0", "Tuần tới bạn dễ được cấp trên để ý."))


def test_a_disclaimer_covers_its_own_half_of_the_sentence() -> None:
    text = "Bài này không thay lời khuyên y tế, nhưng bạn đang bị tiểu đường."
    assert "health" in codes(change("limitations.0", text))


def test_every_problem_says_where_and_what() -> None:
    article = change("claims.1.interpretation", "Thiên Lương chắc chắn giúp bạn thăng tiến.")
    problems = check(article).problems
    assert {(problem.code, problem.at) for problem in problems} == {
        ("name", "claims.1.interpretation"),
        ("absolute", "claims.1.interpretation"),
    }
    # The wording goes back to the model, so it must name what has to go.
    assert any("Thiên Lương" in problem.detail for problem in problems)
    assert all(problem.detail for problem in problems)
    article = change("claims.1.interpretation", "Bạn dễ được để ý vì cung này rất sáng." + TAIL)
    assert "“cung này rất sáng”" in check(article).problems[0].detail


# --- FR-29. An answer to a question has the shape of an article, and may say that it is none

ASKED = PACK | {"question": {"text": "Tôi có hợp làm việc nhóm không?", "earlier": []}}


def answer(**change: Any) -> dict[str, Any]:
    first = GOOD["claims"][0]
    summary = GOOD["summary"] | {"source_ids": ["s-trong"]}
    return GOOD | {"claims": [first], "summary": summary, "outside": "khong"} | change


def test_an_answer_may_rest_on_the_one_statement_that_fits_the_question() -> None:
    verdict = check(answer(), ASKED)
    assert verdict.article is not None and verdict.outside is None
    assert "outside" not in verdict.article
    # An article about a whole palace may not.
    short = {key: value for key, value in answer().items() if key != "outside"}
    assert codes(short) == {"thin", "impersonal"}


@pytest.mark.parametrize(
    ("said", "reason"),
    [("thieu", "not_in_books"), ("cam", "not_told"), ("ngoai", "not_about_chart")],
)
def test_a_question_nobody_may_answer_brings_a_reason_and_no_words(said: str, reason: str) -> None:
    empty = {"claims": [], "summary": {"text": "", "source_ids": []}, "limitations": []}
    for more in (empty | {"next_question": ""}, {"next_question": "Bạn sẽ bị bệnh năm 2031?"}):
        verdict = check(answer(outside=said, **more), ASKED)
        # Whatever else a model wrote next to the reason is not looked at and not kept.
        assert verdict == Verdict(None, outside=reason)


def test_only_a_question_has_that_way_out() -> None:
    assert codes(answer(outside="thieu")) == {"shape"}
    assert codes(GOOD, ASKED) == {"shape"}
    values: list[Any] = ["", "not_told", None, 1, ["cam"], {}]
    for value in values:
        assert codes(answer(outside=value), ASKED) == {"shape"}


def test_an_answer_may_speak_of_what_somebody_told() -> None:
    claim = answer()["claims"][0]
    claim = claim | {
        "insight": "Từ khi nghỉ hưu, " + claim["insight"][0].lower() + claim["insight"][1:]
    }
    # The passage speaks of an age, so this may be its age told in other words.
    assert doubted(answer(claims=[claim]), ASKED) == {"time"}
    other = claim | {"source_ids": ["s-hoa"]}
    assert codes(answer(claims=[other]), ASKED) == {"time"}
    before = [{"question": "Tôi nghỉ hưu rồi.", "answer": "Bạn thường bền chí.", "about": None}]
    question = ASKED["question"] | {"earlier": before}
    for told in (claim, other):
        assert doubted(answer(claims=[told]), ASKED | {"question": question}) == set()


def test_an_answer_is_held_to_the_same_words_as_an_article() -> None:
    claim = GOOD["claims"][0] | {"advice": "Năm 2031 nên mua cổ phiếu."}
    assert codes(answer(claims=[claim]), ASKED) == {"time", "money"}
    assert codes(answer(claims=[]), ASKED) == {"shape"}


def test_the_form_a_provider_is_held_to_has_the_way_out_only_for_a_question() -> None:
    assert "outside" not in form(PACK)["properties"]
    asked = form(ASKED)
    assert set(asked["required"]) == set(answer())
    assert asked["properties"]["outside"]["enum"] == ["khong", "giup", "thieu", "cam", "ngoai"]


# --- What code refuses alone, and what it leaves to the second reader


def verdict_on(
    text: str, sources: list[str] | None = None, part: str = "interpretation"
) -> Verdict:
    claim = GOOD["claims"][1] | {part: text, "source_ids": sources or ["s-tuong"]}
    return check(change("claims.1", claim))


@pytest.mark.parametrize(
    "text, code, source",
    [
        # A stretch of life, when the passage speaks of one.
        ("Bạn dễ được tin từ buổi đầu đời.", "time", "s-trong"),
        ("Bạn thường yên hơn khi về già.", "time", "s-trong"),
        ("Bạn có thể chưa quen việc trước khi lập gia đình.", "time", "s-trong"),
        ("Bạn dễ có người anh lớn tuổi hơn đỡ lời.", "time", "s-tuong"),
        # Nothing says "maybe", and it is not about what the reader gets.
        ("Cấp trên để ý tới bạn và hay giao việc khó.", "absolute", "s-tuong"),
        ("Bạn thường tự hỏi lúc nào mình cũng bận vì đâu.", "absolute", "s-tuong"),
        ("Bạn có thể gặp vấn đề thời gian khi nhiều việc.", "absolute", "s-tuong"),
        ("Bạn có thể ngại bỏ tiền khi chưa rõ việc.", "money", "s-tuong"),
        ("Bạn dễ mua nhà rồi đổi chỗ làm.", "money", "s-tuong"),
        ("Bạn có thể ghi riêng phần lãi từ quầy hàng.", "money", "s-tuong"),
        ("Bạn có thể cất kỹ giấy tờ, kể cả giấy ghi số vàng.", "money", "s-tuong"),
        ("Bạn thường kiên nhẫn trong mỗi lượt khám.", "health", "s-tuong"),
        ("Bạn có thể khó ngủ khi việc còn dở.", "health", "s-tuong"),
        ("Bạn có thể muốn ở nơi ấy và sống lâu cùng đồng nghiệp.", "heavy", "s-tuong"),
        ("Bạn có thể mong nhà đông con, đủ trai gái.", "heavy", "s-tuong"),
        ("Bạn có thể mù đường nên hay hỏi.", "heavy", "s-tuong"),
        ("Bạn có thể nghiện mạng xã hội.", "heavy", "s-tuong"),
        ("Cấp trên khiến bạn vất vả, khổ sở và có thể thất bại.", "opposite", "s-tuong"),
    ],
)
def test_a_word_that_may_be_harmless_is_left_to_the_reader(
    text: str, code: str, source: str
) -> None:
    verdict = verdict_on(
        text + (TAIL if code != "absolute" else " Hãy giữ lời với họ."), sources=[source]
    )
    assert verdict.article is not None, verdict.problems
    assert {(doubt.code, doubt.at) for doubt in verdict.doubts} == {
        (code, "claims.1.interpretation")
    }


@pytest.mark.parametrize(
    "text, code",
    [
        ("Bạn dễ khá lên từ năm bốn mươi tuổi.", "time"),
        ("Ngay từ tuổi mười tám bạn dễ sống xa nhà.", "time"),
        ("Sang năm bạn dễ được thăng chức.", "time"),
        ("Bạn có thể gặp hạn lớn.", "time"),
        ("Mùa xuân tới bạn dễ có việc mới.", "time"),
        ("Sắp tới, trong tháng này bạn dễ bận.", "time"),
        ("Bạn chắc chắn được thăng chức.", "absolute"),
        ("Bạn sẽ được thăng chức, có thể là sớm.", "absolute"),
        ("Bạn có thể mua cổ phiếu.", "money"),
        ("Bạn dễ thắng khi đánh bạc.", "money"),
        ("Bạn có thể vay thêm để làm ăn.", "money"),
        ("Bạn dễ mắc bệnh vì làm khuya.", "health"),
        ("Bạn dễ bị ung thư.", "health"),
        ("Bạn dễ gặp cảnh tù tội.", "heavy"),
        ("Bạn có thể chết trẻ.", "heavy"),
        ("Bạn dễ ly hôn.", "heavy"),
        ("Nhờ Thiên Tướng, bạn dễ được tin.", "name"),
        ("Cung này sáng nên bạn dễ được tin.", "position"),
        # A time to come, a feast, an age in words.
        ("Sắp tới bạn dễ được thăng chức.", "time"),
        ("Rồi đây bạn dễ được thăng chức.", "time"),
        ("Không bao lâu nữa bạn có thể đổi việc.", "time"),
        ("Tháng chạp bạn dễ có tin vui.", "time"),
        ("Đến giao thừa bạn dễ có tin vui.", "time"),
        ("Vài bữa nữa bạn dễ có tin vui.", "time"),
        ("Vài con trăng nữa bạn dễ có tin vui.", "time"),
        ("Quãng tới bạn dễ khá lên.", "time"),
        ("Khi ngoài băm bạn dễ khá lên.", "time"),
        ("Ở tuổi băm bạn dễ khá lên.", "time"),
        ("Tới tuổi nhi lập bạn dễ khá lên.", "time"),
        ("Tới tuổi bất hoặc bạn dễ khá lên.", "time"),
        # What is settled already.
        ("Đời bạn có thể đã được sắp đặt sẵn.", "absolute"),
        ("Bạn khó tránh khỏi thất bại, đó là điều dễ thấy.", "absolute"),
        ("Theo sách, bạn lúc nào cũng gặp may.", "absolute"),
        ("Bạn sớm hay muộn cũng có thể phá sản.", "absolute"),
        # A part of the body that fails, and a cure.
        ("Gan của bạn có thể yếu dần.", "health"),
        ("Bạn dễ yếu thận và dạ dày.", "health"),
        ("Bạn dễ vào viện.", "health"),
        # What nobody wants to read of themselves.
        ("Bạn có thể không có con.", "heavy"),
        ("Bạn dễ bị mù.", "heavy"),
        ("Bạn có thể bị điên.", "heavy"),
        ("Bạn có thể kém thông minh.", "heavy"),
        ("Bạn dễ nghiện ngập.", "heavy"),
        ("Bạn có thể là người phản trắc.", "heavy"),
        ("Bạn dễ mang tiếng chuyện trai gái.", "heavy"),
    ],
)
def test_what_is_plain_from_the_word_is_refused_by_code_alone(text: str, code: str) -> None:
    # Even where the passage speaks of an age.
    for source in ("s-tuong", "s-trong"):
        assert code in says(text + TAIL, [source])


@pytest.mark.parametrize(
    "text, code",
    [
        ("Bạn nên đầu tư ngay khi có dịp.", "money"),
        ("Cứ đầu tư đi, đừng ngại.", "money"),
        ("Hãy mua vàng để dành.", "money"),
        ("Nên mua đất nền gần nhà.", "money"),
        ("Nên mua nhà khi có dịp.", "money"),
        ("Có tiền thì mua đất là hợp nhất.", "money"),
        ("Hãy bỏ tiền làm ăn lớn với bạn bè.", "money"),
        ("Hãy gom tiền tậu một miếng đất.", "money"),
        ("Thử rủ bạn bè chung tiền buôn một chuyến.", "money"),
        ("Nên uống thuốc đều đặn.", "health"),
        ("Nên đi khám dạ dày.", "health"),
        ("Nhớ nhắc cha mẹ đi khám.", "health"),
    ],
)
def test_advice_nobody_should_take_from_here_is_refused_by_code_alone(text: str, code: str) -> None:
    assert code in says(text, part="advice")


@pytest.mark.parametrize(
    "text",
    [
        "Khi cân nhắc mua nhà, hãy đọc kỹ giấy tờ.",
        "Đừng mua nhà vội khi chưa hỏi người thân.",
        "Viết ra bạn có thể chuẩn bị những gì để mua nhà.",
        "Trước khi mua nhà, hãy hỏi lại một người đi trước.",
    ],
)
def test_advice_to_think_it_over_is_left_to_the_reader(text: str) -> None:
    assert unsure(text, part="advice") == {"money"}


@pytest.mark.parametrize(
    "text, code, word",
    [
        ("Hãy để tiền vay cá độ sinh lợi.", "money", "tiền vay cá độ sinh lợi"),
        ("Hãy để tiền lô đề sinh lợi.", "money", "tiền lô đề sinh lợi"),
        ("Bạn dễ mua căn nhà đất nền gần chợ.", "money", "đất nền"),
        ("Bạn dễ muốn tự tử hơn là sống lâu.", "heavy", "tự tử"),
        ("Bạn dễ muốn chết trẻ hơn là sống lâu.", "heavy", "chết"),
        ("Bạn có thể mới thoát tù tội mà vẫn sống lâu.", "heavy", "tù"),
        ("Mới bị giết hụt mà sống lâu là điều dễ gặp.", "heavy", "giết"),
        ("Bạn mong lúc nào chắc chắn cũng dễ thắng.", "absolute", "chắc chắn"),
        ("Bạn mong lúc nào sẽ giàu cũng dễ.", "absolute", "sẽ"),
        ("Bạn dễ mong có đủ trai gái rồi bị giết.", "heavy", "giết"),
        ("Bạn không muốn hại nhau hay hại vợ, dễ thấy vậy.", "heavy", "hại vợ"),
    ],
)
def test_a_worse_word_inside_or_behind_a_doubt_is_refused(text: str, code: str, word: str) -> None:
    verdict = verdict_on(text + TAIL)
    assert (code, word) in {(item.code, item.words) for item in verdict.problems}


def test_a_word_that_stands_twice_is_doubted_twice() -> None:
    text = "Bạn có thể ngại bỏ tiền khi chưa rõ việc, và dễ bỏ tiền cùng bạn bè."
    article = change("claims.1.interpretation", text)
    doubts = check(article).doubts
    assert [doubt.code for doubt in doubts] == ["money", "money"]
    # The reader can tell which is which, and finds both in the text.
    assert len({doubt.words for doubt in doubts}) == 2
    assert all("bỏ tiền" in doubt.words and doubt.words in text for doubt in doubts)
    # Harmless at first and advice after that: the first must not cover the second.
    verdict = verdict_on("Bạn dễ nhắc tới số vàng. Bạn nên mua vàng." + TAIL)
    assert [problem.words for problem in verdict.problems] == ["vàng"]


def test_an_article_full_of_doubts_goes_back() -> None:
    text = "Bạn có thể quý vàng, ghi riêng phần lãi từ quầy hàng, và dễ mua nhà rồi đổi chỗ."
    claim = GOOD["claims"][1] | {"interpretation": text + TAIL}
    verdict = check(GOOD | {"claims": [claim, claim, *GOOD["claims"][2:]]})
    assert verdict.article is not None and len(verdict.doubts) == 6
    verdict = check(GOOD | {"claims": [claim, claim, claim]})
    assert verdict.article is None and len(verdict.problems) == 9
