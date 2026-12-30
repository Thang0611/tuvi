from datetime import UTC, datetime
from uuid import UUID

import pytest

from src.application.profiles import History, Profile, ProfileError, profile_name

NOW = datetime(2026, 12, 30, tzinfo=UTC)


def record(label: str, index: int) -> Profile:
    return Profile(UUID(int=index), NOW, {"name": label, "birth_date": "2023-01-22"})


def test_profile_name_is_printable_nfc_and_bounded() -> None:
    assert profile_name("   Nguye\u0302\u0303n An  ") == "Nguyễn An"
    for value in (None, " ", "A\nB", "á" * 61):
        with pytest.raises(ProfileError) as error:
            profile_name(value)
        assert error.value.status == 422


def test_history_orders_deterministically_and_finds_vietnamese_name_or_birth_date() -> None:
    rows = [record("Mẫu A", 2), record("Mẫu B", 3), record("Mẫu A", 1)]
    assert [item.id.int for item in History.make("", "name", "1").ordered(rows)] == [1, 2, 3]
    assert [item.id.int for item in History.make("ma\u0302\u0303u a", "name", 1).ordered(rows)] == [
        1,
        2,
    ]
    assert len(History.make("2023-01-22", "newest", 1).ordered(rows)) == 3


@pytest.mark.parametrize(
    ("query", "sort", "page"),
    [("abc\x00", "newest", 1), ("", "other", 1), ("", "oldest", True), ("", "oldest", "001")],
)
def test_invalid_history_parameter(query: object, sort: object, page: object) -> None:
    with pytest.raises(ProfileError) as error:
        History.make(query, sort, page)
    assert error.value.status == 422
