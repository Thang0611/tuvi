"""FR-65, FR-68. The PDF itself: what is in it, what cannot get into it and what is refused."""

import json
import os
import random
import re
import socket
import subprocess
import sys
import time
import zlib
from pathlib import Path
from threading import Thread
from typing import Any
from unittest.mock import patch

import pytest
import typst

from src.adapters import typeset as adapter
from src.adapters.typeset import CONTENTS, END, MOST_BYTES, Unfit, checked, typeset
from src.application.report import FIRST as TEMPLATE
from src.application.report import Content
from src.application.report_pages import Pages, Written, pages
from src.application.shop import SECTIONS
from src.domain.rule_samples import GENERATED
from tests.unit.test_report_pages import CODE, FULLEST, frozen, made, written

ROOT = Path(__file__).parents[2]
SOURCE = (ROOT / "apps/worker" / f"{TEMPLATE}.typ").read_bytes()
HEAD = b'#set document(title: "x", date: none)\n#set text(font: "Libertinus Serif", lang: "vi")\n'
WORDS = (
    "người này thường làm việc thong thả mà chắc chắn biết nhường nhịn bạn bè nên được quý mến khi "
    "gặp chuyện khó vẫn giữ lời hứa tuy hay lo xa nhưng càng về sau càng vững vàng tiền bạc đến "
    "chậm song giữ được lâu trong nhà có kẻ trên người dưới giúp đỡ ra ngoài dễ gặp quý nhân"
).split()


def text_of(made: bytes) -> str:
    """The letters of a file through its own tables, the way a reader copies them."""
    streams = [
        zlib.decompress(found[1])
        for found in re.finditer(
            rb"/FlateDecode[^>]*>>\s*stream\r?\n(.*?)\r?\nendstream", made, re.S
        )
    ]
    letters = {
        char
        for stream in streams
        if b"begincmap" in stream
        for codes in re.findall(rb"beginbfchar(.*?)endbfchar", stream, re.S)
        for _, code in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", codes)
        for char in bytes.fromhex(code.decode()).decode("utf-16-be", "ignore")
    }
    return "".join(sorted(letters))


def words(rnd: random.Random, length: int, end: str = ".") -> str:
    said = ""
    while len(said) < length - 12:
        said += rnd.choice(WORDS) + " "
    return said.strip().capitalize() + end


def longest(whole: Content, seed: int = 1) -> tuple[Content, list[Written]]:
    """Fifteen articles of five claims, each as long as a writer is asked for at most, and each
    with three long quotations of its own."""
    rnd = random.Random(seed)
    whole = whole._replace(
        sections=[
            {"id": ident, "name": name, "kind": "article"} for ident, name in SECTIONS.items()
        ]
    )
    some = written(whole.chart, "menh")
    row = some.pack["evidence"]["statements"][0]
    found = []
    for ident, name in SECTIONS.items():
        rows = [
            row | {"id": f"{ident}-{at}", "quote": words(rnd, 260), "opposed": []}
            for at in range(15)
        ]
        pack = dict(some.pack) | {
            "palace": {"id": ident, "name": name},
            "statements": [{"id": f"S{at}", "unit": one["id"]} for at, one in enumerate(rows)],
            "evidence": dict(some.pack["evidence"]) | {"statements": rows, "related": []},
        }
        facts = list(pack["facts"])[:3]
        claims = [
            {
                "title": words(rnd, 50, ""),
                "interpretation": words(rnd, 350),
                "insight": words(rnd, 450),
                "advice": words(rnd, 250),
                "source_ids": [f"S{at * 3 + step}" for step in range(3)],
                "fact_ids": facts,
            }
            for at in range(5)
        ]
        article = {
            "claims": claims,
            "summary": {"text": words(rnd, 450), "source_ids": ["S0", "S1"], "fact_ids": facts},
            "limitations": [words(rnd, 160)],
            "next_question": words(rnd, 90, "?"),
        }
        found.append(some._replace(section=ident, pack=pack, article=article))
    return whole, found


def file(result: Pages, source: bytes = SOURCE) -> adapter.File:
    return typeset(source, result.data, result.chapters)


def marks(*pages_: int, chapters: tuple[str, ...] = ("a", "b")) -> list[dict[str, Any]]:
    return [
        {"id": ident, "page": page}
        for ident, page in zip((CONTENTS, *chapters, END), pages_, strict=True)
    ]


def test_a_whole_report() -> None:
    result = made()
    done = file(result)
    assert done.data.startswith(b"%PDF-1.7") and done.data.rstrip().endswith(b"%%EOF")
    assert 20 < done.pages < 60 and len(done.data) < MOST_BYTES
    # Fonts go along, and every one of them is a part of the two families that were meant.
    fonts = set(re.findall(rb"/FontName\s*/([\w+-]+)", done.data))
    assert fonts and all(b"Libertinus" in name for name in fonts)
    assert b"/FontFile" in done.data
    # Tags, a language and a title for screen readers. The title names nobody.
    assert b"/StructTreeRoot" in done.data and b"/Lang" in done.data
    assert b"pdfuaid" in done.data and b"/Outlines" in done.data
    assert CODE.encode() in done.data


def test_every_letter_can_be_copied_out_again() -> None:
    result = made(*longest(frozen(FULLEST)))
    letters = text_of(file(result).data)
    given = {char for char in json.dumps(result.data, ensure_ascii=False) if ord(char) > 127}
    assert len(given) > 60
    assert given - set(letters) == set()
    assert "\ufffd" not in letters


def test_the_same_content_makes_the_same_file() -> None:
    result = made()
    assert file(result) == file(result)


@pytest.mark.parametrize(
    "name",
    [
        '#eval("1+1") #read("/etc/passwd")',
        "$x^2$ *đậm* _nghiêng_ `mã` <nhãn> @nhãn",
        "<script>alert(1)</script> \\u{41} // hết",
        "= Tiêu đề - mục + số / từ: nghĩa",
        '") #import "@preview/cetz:0.3.2"',
        "M" * 60,
        "Ngườithửtênrấtdài" * 3,
        "👩‍👩‍👧🌸 王小明",
        "مرحبا שלום",
        "e\u0301\u0323" * 20,
    ],
)
def test_a_name_is_only_ever_printed(name: str) -> None:
    result = made(frozen(name=name), None)
    # As many pages as with any other name: nothing of it was carried out.
    assert file(result).pages == file(made()).pages


def test_a_long_word_stays_on_the_page() -> None:
    """Typst lets one run over the margin and says nothing. This one is three lines wide."""
    result = made(frozen(name="W" * 60))
    probe = (
        SOURCE
        + b"""
#context [#metadata((measure(text(20pt, data.name)).width / measure(text(20pt)[W]).width,
  measure(width: 160mm, text(20pt, data.name)).height / measure(text(20pt)[W]).height)) <do>]
"""
    )
    given: dict[str, Any] = {
        "sys_inputs": {"data": json.dumps(result.data, ensure_ascii=False)},
        "font_paths": typst.Fonts(include_system_fonts=False),
    }
    letters, lines = json.loads(typst.query(probe, "<do>", field="value", one=True, **given))
    assert letters == pytest.approx(60, abs=1) and lines > 3


def test_no_name_makes_the_file_much_bigger() -> None:
    """A glyph that stands for two characters has to be explained each time it is used."""
    whole, found = longest(frozen(FULLEST))
    plain = len(file(pages(whole, CODE, found, ())).data)
    for name in ("Nguyễnhoàngphươngthảovâykhôngcódấucáchnàotrongtêndài", "An\u2010Bình ’ “ – …"):
        size = len(file(pages(whole._replace(name=name), CODE, found, ())).data)
        assert size < plain * 1.1


@pytest.mark.parametrize("seed", range(4))
def test_no_palace_of_any_made_up_chart_is_cut_off(seed: int) -> None:
    """The template refuses a board on which a palace holds more than its square."""
    picked = random.Random(seed).sample(range(len(GENERATED)), 8)
    for sample in {FULLEST, *picked}:
        whole = frozen(sample, opened=())
        assert file(pages(whole, CODE, [], ())).pages >= 6


def test_a_palace_with_too_many_stars_is_refused() -> None:
    result = made(frozen(opened=()))
    cell = result.data["chart"]["palaces"][0]
    cell["good"] = cell["good"] * 6
    with pytest.raises(Unfit, match="typst"):
        file(result)


def test_the_longest_report() -> None:
    whole, found = longest(frozen(FULLEST))
    began = time.perf_counter()
    result = pages(whole, CODE, found, ())
    done = file(result)
    took = time.perf_counter() - began
    print(f"{done.pages} pages, {len(done.data)} bytes, {took:.2f} s")
    assert len(done.data) < MOST_BYTES * 0.75
    assert took < 10


def test_missing_or_misplaced_chapters_are_refused() -> None:
    result = made()
    for wrong in (
        result.chapters[:-1],
        [*result.chapters, "them"],
        [result.chapters[1], result.chapters[0], *result.chapters[2:]],
    ):
        with pytest.raises(Unfit, match="chapters"):
            typeset(SOURCE, result.data, wrong)
    # A chapter whose text never came.
    result.data["articles"].pop(3)
    with pytest.raises(Unfit, match="chapters"):
        file(result)


def test_a_file_that_is_not_what_it_should_be_is_refused() -> None:
    whole = b"%PDF-1.7\n/Type /Pages /Type /Page /Type/Page /Type /Page\n%%EOF"
    good = marks(1, 2, 2, 3)
    assert checked(whole, good, ["a", "b"]).pages == 3
    for made_, found, why in (
        (whole[1:], good, "broken"),
        (whole[:-3], good, "broken"),
        (b"", good, "broken"),
        (whole[:9] + b" " * MOST_BYTES + whole[9:], good, "size"),
        (whole, good[:-1], "chapters"),
        # The end is not on the last page, or a page came before its turn.
        (whole, marks(1, 2, 2, 2), "pages"),
        (whole, marks(1, 3, 2, 3), "pages"),
    ):
        with pytest.raises(Unfit, match=f"^{why}$"):
            checked(made_, found, ["a", "b"])


@pytest.mark.parametrize("text", ["🌸", "王", "\x07"])
def test_a_letter_without_a_glyph_is_no_file(text: str) -> None:
    result = made(frozen(opened=()))
    result.data["versions"][0]["text"] = text
    with pytest.raises(Unfit) as caught:
        file(result)
    # And what it was is not told.
    assert str(caught.value) == "typst" and caught.value.__suppress_context__


def test_a_warning_is_no_file() -> None:
    with pytest.raises(Unfit, match="warnings|typst"):
        typeset(HEAD + b'#set text(font: "No Such Font")\nA', {}, [])


def test_a_template_reaches_neither_files_nor_the_network(tmp_path: Path) -> None:
    (tmp_path / "secret").write_text("x")
    listener = socket.create_server(("127.0.0.1", 0))
    listener.settimeout(20)
    heard: list[bytes] = []

    def listen() -> None:
        try:
            while True:
                line, _ = listener.accept()
                heard.append(line.recv(100))
                line.close()
        except OSError:
            pass

    thread = Thread(target=listen, daemon=True)
    thread.start()
    way = f"http://127.0.0.1:{listener.getsockname()[1]}"
    package = HEAD + b'#import "@preview/cetz:0.3.2"\nA'
    with patch.dict(os.environ, {"HTTPS_PROXY": way, "https_proxy": way, "NO_PROXY": "*"}):
        before = dict(os.environ)
        for source in (
            package,
            HEAD + b'#import ("@" + "preview/cetz:0.3.2"): canvas\nA',
            HEAD + b'#read("/etc/passwd")',
            HEAD + b'#read("../../../../../../etc/passwd")',
            HEAD + f'#read("{tmp_path}/secret")'.encode(),
            HEAD + f'#include "{Path(__file__).resolve()}"'.encode(),
        ):
            with pytest.raises(Unfit, match="typst"):
                typeset(source, {}, [])
        assert dict(os.environ) == before
        assert heard == []
        # The listener would have noticed: left alone, Typst does ask for it.
        del os.environ["NO_PROXY"]
        given: dict[str, Any] = {"root": str(tmp_path), "package_cache_path": str(tmp_path)}
        with pytest.raises(typst.TypstError):
            typst.compile(package, **given)
    assert b"packages.typst.org" in heard[0]
    listener.close()


def test_building_again_and_again_does_not_fill_the_memory() -> None:
    """In a process of its own: the other tests have left their traces in this one.

    Linux gives a child the ru_maxrss of its parent, so the peak is read from /proc instead."""
    script = """
import random
import re
from pathlib import Path
from tests.unit.test_report_typeset import *
whole, found = longest(frozen(FULLEST))
for turn in range(8):
    whole, found = longest(whole._replace(name=f"Tên {turn}"), seed=turn)
    file(pages(whole, CODE, found, ()))
    print(int(re.search(r"VmHWM:\\s+(\\d+)", Path("/proc/self/status").read_text())[1]) // 1024)
"""
    done = subprocess.run(
        [sys.executable, "-c", script], cwd=ROOT, text=True, capture_output=True, timeout=120
    )
    assert done.returncode == 0, done.stderr
    peaks = [int(line) for line in done.stdout.split()]
    print(peaks, "MB")
    assert peaks[-1] < 400 and peaks[-1] - peaks[2] < 60
