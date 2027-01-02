"""The switches of a site whose staff area is shut."""

import asyncio
import os
from typing import Any
from unittest.mock import patch

import pytest

from apps.api.desk import asked, work
from apps.api.settings import Settings
from src.adapters.writers import MODELS
from tests.unit.test_shop_api import SaleCase


class DeskTest(SaleCase):
    def run_it(self, *given: str) -> dict[str, Any]:
        return asyncio.run(work(Settings.load(), asked([*given])))

    def test_the_shop(self) -> None:
        for mode in ("paused", "off", "open"):
            self.assertEqual(self.run_it("shop", mode)["shop"], mode)
        self.assertEqual(self.run_it("show")["shop"], "open")
        with patch.dict(os.environ, {"SHOP_ENABLED": "0"}), self.assertRaises(SystemExit):
            self.run_it("shop", "off")

    def test_the_ai(self) -> None:
        before = self.run_it("show")["ai"]
        seen = self.run_it("ai", "gia-lap", "gia-lap-soat", "--cents", "70")["ai"]
        self.assertEqual(
            seen,
            before
            | {
                "articles": True,
                "chat": True,
                "model": "gia-lap",
                "reader": "gia-lap-soat",
                "monthly_budget_cents": 70,
            },
        )
        more = ("--prompt", "luan-1", "--tokens", "4000", "--seconds", "120")
        seen = self.run_it("ai", "gia-lap", "gia-lap-soat", *more)["ai"]
        self.assertEqual(
            (seen["prompt"], seen["max_tokens"], seen["timeout_seconds"]), ("luan-1", 4000, 120)
        )
        self.assertEqual(seen["monthly_budget_cents"], 70)
        off = self.run_it("ai", "off")["ai"]
        self.assertEqual(off, seen | {"articles": False, "chat": False})

    def test_production_gets_real_models_only_and_only_where_they_are_on(self) -> None:
        one, two = (name for name, model in MODELS.items() if "sol" in name or "terra" in name)
        with patch.dict(os.environ, {"APP_ENV": "production"}):
            for pair in (("gia-lap", "gia-lap"), (one, two)):
                with self.subTest(pair), self.assertRaises(SystemExit):
                    self.run_it("ai", *pair)
            with patch.dict(os.environ, {"WRITER_ENABLED": "1"}):
                self.assertEqual(self.run_it("ai", one, two)["ai"]["model"], one)
                for pair in (("gia-lap", "gia-lap"), (one, one), (one, "gia-lap")):
                    with self.subTest(pair), self.assertRaises(SystemExit):
                        self.run_it("ai", *pair)


@pytest.mark.parametrize(
    "given", [[], ["shop"], ["shop", "x"], ["ai"], ["ai", "a"], ["ai", "off", "b"],
              ["ai", "a", "b", "--cents", "-1"], ["ai", "a", "b", "--prompt", "x"],
              ["ai", "a", "b", "--tokens", "1"], ["ai", "a", "b", "--seconds", "500"]],
)  # fmt: skip
def test_what_it_does_not_take(given: list[str]) -> None:
    with pytest.raises(SystemExit):
        asked(given)
