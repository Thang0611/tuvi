"""Computed solar terms against published moments, brought to Vietnam time (UTC+7)."""

from datetime import datetime, timedelta
from itertools import pairwise

import pytest

from src.domain.solar_terms import JIE, jie_of_year, term_moment

# Hong Kong Observatory, times in UTC+8:
# https://www.hko.gov.hk/en/gts/astron2015/Solar_Term_2015.htm
HKO_2015 = {
    285: "01-06 00:21", 315: "02-04 11:58", 345: "03-06 05:56", 15: "04-05 10:39",
    45: "05-06 03:53", 75: "06-06 07:58", 105: "07-07 18:12", 135: "08-08 04:01",
    165: "09-08 07:00", 195: "10-08 22:43", 225: "11-08 01:59", 255: "12-07 18:53",
}  # fmt: skip
# https://en.wikipedia.org/wiki/Lichun and https://en.wikipedia.org/wiki/Jingzhe, as UTC.
WIKIPEDIA = [
    (315, "2017-02-03 15:34"), (315, "2024-02-04 08:26"), (315, "2036-02-04 06:19"),
    (345, "2019-03-05 21:09"), (345, "2024-03-05 02:22"), (345, "2036-03-05 00:11"),
]  # fmt: skip


def near(found: datetime, published: datetime) -> bool:
    return abs(found - published) <= timedelta(minutes=1)


@pytest.mark.parametrize("longitude, text", HKO_2015.items())
def test_matches_hong_kong_observatory(longitude: int, text: str) -> None:
    published = datetime.fromisoformat(f"2015-{text}") - timedelta(hours=1)
    assert near(term_moment(2015, longitude), published)


@pytest.mark.parametrize("longitude, text", WIKIPEDIA)
def test_matches_wikipedia(longitude: int, text: str) -> None:
    published = datetime.fromisoformat(text) + timedelta(hours=7)
    assert near(term_moment(published.year, longitude), published)


def test_every_year_has_twelve_terms_about_a_month_apart() -> None:
    moments = [moment for year in range(1899, 2102) for moment, _ in jie_of_year(year)]
    assert len(moments) == 203 * len(JIE)
    assert all(29 <= (b - a).total_seconds() / 86400 <= 32 for a, b in pairwise(moments))
