"""Switches the AI and the shop where the staff area is shut, as in production. Run inside the API:

    python -m apps.api.desk show
    python -m apps.api.desk shop open
    python -m apps.api.desk ai MODEL READER --cents 500
    python -m apps.api.desk ai off

It uses the same rules as the staff area. Who may run it is whoever may enter the container.
"""

import argparse
import asyncio
from typing import Any

from apps.api.main import own_key
from apps.api.settings import Settings
from src.adapters.database import Database
from src.adapters.readings import Readings
from src.adapters.shop import Shop
from src.adapters.writers import available, pairs
from src.application.reading import reading_key
from src.application.shop import MODES, shop_key

_KEPT = ("prompt", "max_tokens", "timeout_seconds", "daily_turns", "daily_questions")


def asked(given: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bật, tắt AI và cửa hàng.")
    verbs = parser.add_subparsers(dest="verb", required=True)
    verbs.add_parser("show")
    verbs.add_parser("shop").add_argument("mode", choices=MODES)
    ai = verbs.add_parser("ai")
    ai.add_argument("model", help="tên mô hình viết, hoặc off")
    ai.add_argument("reader", nargs="?", help="tên mô hình đọc lại")
    ai.add_argument("--cents", type=int, help="mức chi mỗi tháng, tính bằng cent")
    wish = parser.parse_args(given)
    if wish.verb == "ai" and (wish.model == "off") != (wish.reader is None):
        parser.error("Cần cả mô hình viết và mô hình đọc lại, hoặc chỉ off.")
    if wish.verb == "ai" and wish.cents is not None and not 0 <= wish.cents <= 1_000_000:
        parser.error("--cents từ 0 đến 1000000.")
    return wish


async def work(settings: Settings, wish: argparse.Namespace) -> dict[str, Any]:
    key = own_key(settings, "profile_key")
    models = available(settings.environment, settings.writer_enabled)
    db = Database(settings.db_host, settings.api.get_secret_value(), 1, 0, settings.timeout)
    try:
        async with db.sessions.begin() as session:
            shop, readings = (
                Shop(session, shop_key(key)),
                Readings(session, reading_key(key), models),
            )
            if wish.verb == "shop":
                if not settings.shop_enabled:
                    raise SystemExit("API này không có cửa hàng.")
                await shop.switch(wish.mode, (await shop.settings()).revision)
            elif wish.verb == "ai":
                now = await readings.settings()
                values = {name: getattr(now, name) for name in _KEPT}
                values["monthly_budget_cents"] = (
                    now.monthly_budget_cents if wish.cents is None else wish.cents
                )
                on = wish.model != "off"
                if on and not pairs(models.get(wish.model), models.get(wish.reader)):
                    raise SystemExit(f"Hai mô hình này không dùng được. Đang có: {[*models]}")
                values |= {"enabled": on, "chat_enabled": on}
                values |= {
                    "model": wish.model if on else now.model,
                    "reader": wish.reader if on else now.reader,
                }
                await readings.change(values, now.revision)
            ai, sale = await readings.settings(), await shop.settings()
            return {
                "ai": {
                    "articles": ai.reading_enabled,
                    "chat": ai.chat_enabled,
                    "model": ai.model,
                    "reader": ai.reader,
                    "monthly_budget_cents": ai.monthly_budget_cents,
                    "daily_turns": ai.daily_turns,
                    "daily_questions": ai.daily_questions,
                },
                "shop": sale.mode,
            }
    finally:
        await db.close()


if __name__ == "__main__":
    for part, state in asyncio.run(work(Settings.load(), asked())).items():
        print(f"{part}: {state}")
