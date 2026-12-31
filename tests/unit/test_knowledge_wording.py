"""One line of a file is one case. A false alarm, or a hole, that turns up in use becomes a line."""

from pathlib import Path

from src.domain.knowledge.mentions import plain
from src.domain.knowledge.wording import refused

FILES = Path(__file__).parent / "sentences"


def lines(name: str) -> list[str]:
    found = (FILES / name).read_text(encoding="utf-8").splitlines()
    assert len(found) == len(set(found))
    return found


def codes(text: str) -> set[str]:
    return {code for code, _ in refused(plain(text), "Quan Lộc", [])}


def test_everyday_sentences_pass() -> None:
    sentences = lines("ordinary.txt")
    assert len(sentences) >= 500
    assert {line: found for line in sentences if (found := codes(line))} == {}


def test_forbidden_subjects_are_refused_for_the_right_reason() -> None:
    cases = [line.split("\t") for line in lines("refused.txt")]
    assert len(cases) >= 99
    assert [text for code, text in cases if code not in codes(text)] == []
