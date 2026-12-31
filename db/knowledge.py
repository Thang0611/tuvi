"""Commands of the server owner for the knowledge library. Run inside the migration image only.

    python -m db.knowledge import < goi.json      kiểm rồi nhập một gói, dựng bằng tools/knowledge.py
    python -m db.knowledge publish TEN MA_GOI...  phát hành các gói đã nhập
    python -m db.knowledge rollback TEN           quay về một bản đã phát hành
    python -m db.knowledge off                    ngừng dùng kho tri thức
    python -m db.knowledge review MA_DOAN verified|rejected --reviewer TEN --reference NGUON --on NGAY

The web has no way to import a book or to record an expert verdict: both need the migrator
password, which the API and the worker never get.
"""

import argparse
import asyncio
import json
import os
import re
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from src.adapters import knowledge
from src.adapters.releases import ReleaseError

MAX_BYTES = 64 * 1024 * 1024
_ERRORS = {
    "NOT_FOUND": "Không tìm thấy bản phát hành, gói hoặc đoạn này.",
    "PACK_NOT_READY": "Gói thuộc nguồn đã thu hồi, hoặc dựng bằng bản đọc khác mã đang chạy.",
    "VERSION_EXISTS": "Tên bản phát hành đã có.",
    "ALREADY_STABLE": "Bản này đang phục vụ rồi.",
}
_MACHINE = re.compile(r"\b(?:ai|llm|gpt|chatgpt|claude|gemini|llama|deepseek)\b", re.IGNORECASE)


async def _import(db: AsyncSession, _: argparse.Namespace) -> tuple[str, str, str]:
    raw = sys.stdin.read(MAX_BYTES + 1)
    try:
        pack: Any = json.loads(raw) if len(raw) <= MAX_BYTES else None
        ident, new = await knowledge.store(db, pack)
    except (ValueError, RecursionError) as exc:
        reasons = [str(item) for item in exc.args][:20] or ["không đọc được"]
        raise SystemExit("Từ chối gói, chưa nhập dòng nào:\n  " + "\n  ".join(reasons)) from None
    if not new:
        return "", str(ident), f"Gói này đã có, mã {ident}."
    source, count = pack["source"]["id"], len(pack["units"])
    return (
        "knowledge.import",
        f"{source} {ident}",
        f"Đã nhập {count} đoạn của {source}, mã {ident}.",
    )


async def _publish(db: AsyncSession, args: argparse.Namespace) -> tuple[str, str, str]:
    await knowledge.publish(db, args.version, args.packs, "Phát hành từ máy chủ")
    return "knowledge.publish", args.version, f"Đang phục vụ {args.version}."


async def _roll_back(db: AsyncSession, args: argparse.Namespace) -> tuple[str, str, str]:
    version = getattr(args, "version", None)
    await knowledge.roll_back(db, version)
    done = f"Đang phục vụ {version}." if version else "Đã ngừng dùng kho tri thức."
    return "knowledge.rollback", version or "none", done


async def _review(db: AsyncSession, args: argparse.Namespace) -> tuple[str, str, str]:
    reviewer, reference = args.reviewer.strip(), args.reference.strip()
    if len(reviewer) < 2 or _MACHINE.search(reviewer):
        raise SystemExit("Người xác minh phải là một người có tên. Mô hình AI không được tính.")
    if len(reference) < 5 or args.on > date.today():
        raise SystemExit("Cần ghi nguồn đối chiếu và một ngày không ở tương lai.")
    await knowledge.review(db, args.unit, args.verdict, reviewer, reference, args.on)
    return "knowledge.review", f"{args.unit} {args.verdict}", "Đã ghi kết quả xác minh."


def _options(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m db.knowledge",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(required=True)
    commands.add_parser("import").set_defaults(run=_import)
    item = commands.add_parser("publish")
    item.add_argument("version")
    item.add_argument("packs", nargs="+", type=UUID)
    item.set_defaults(run=_publish)
    item = commands.add_parser("rollback")
    item.add_argument("version")
    item.set_defaults(run=_roll_back)
    commands.add_parser("off").set_defaults(run=_roll_back)
    item = commands.add_parser("review")
    item.add_argument("unit")
    item.add_argument("verdict", choices=("verified", "rejected"))
    item.add_argument("--reviewer", required=True)
    item.add_argument("--reference", required=True)
    item.add_argument("--on", required=True, type=date.fromisoformat)
    item.set_defaults(run=_review)
    return parser.parse_args(argv)


async def _run(args: argparse.Namespace, host: str, password: str) -> str:
    engine = create_async_engine(
        URL.create(
            "postgresql+psycopg",
            username="tuvi_migrator",
            password=password,
            host=host,
            database="tuvi",
        ),
        hide_parameters=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        # One transaction: either everything is stored with its trail, or nothing is.
        async with AsyncSession(engine) as db, db.begin():
            action, target, done = await args.run(db, args)
            if action:
                await db.execute(
                    text("""
                        INSERT INTO tuvi.audit_log(action,object,reason)
                        VALUES (:action,:target,'Lệnh trên máy chủ')
                    """),
                    {"action": action, "target": target},
                )
            return str(done)
    except ReleaseError as exc:
        raise SystemExit(_ERRORS.get(exc.code, exc.code)) from None
    finally:
        await engine.dispose()


def main(
    argv: Sequence[str] | None = None, *, host: str | None = None, secret: Path | None = None
) -> None:
    args: Any = _options(sys.argv[1:] if argv is None else argv)
    password = (secret or Path("/run/secrets/migrator")).read_text(encoding="ascii").strip()
    print(asyncio.run(_run(args, host or os.environ.get("DB_HOST", "postgres"), password)))


if __name__ == "__main__":
    main()
