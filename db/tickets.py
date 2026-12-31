"""Works on tickets from the server, for a site without the staff area. Every use is audited.

    python -m db.tickets list --state open
    python -m db.tickets show ABCD
    python -m db.tickets answer ABCD
    python -m db.tickets answer ABCD --state closed
    python -m db.tickets erase ABCD

ABCD is the start of the code, or the long number of the ticket when two codes start alike.
The answer is read from standard input. Nothing there changes the state alone, which the state
"answered" does not allow. What was erased does not come back.
"""

import argparse
import asyncio
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from src.adapters.tickets import Tickets
from src.application.tickets import STATES, TicketError, answered

_KINDS = {
    "useful": "Hữu ích",
    "wrong_fact": "Sai dữ kiện",
    "unclear": "Khó hiểu",
    "worrying": "Nội dung gây lo lắng",
    "chart_wrong": "Lá số sai",
    "site": "Lỗi của trang",
    "privacy": "Dữ liệu riêng tư",
    "other": "Việc khác",
}
_PARTS = {
    "message": "lời nhắn",
    "answer": "câu trả lời",
    "excerpt": "trích đoạn đính kèm",
    "birth": "ngày giờ sinh đính kèm",
}


async def _find(tickets: Tickets, name: str) -> UUID:
    try:
        return UUID(name)
    except ValueError:
        found = (await tickets.listed(None, name.upper()))["items"]
    if len(found) == 1:
        return UUID(found[0]["id"])
    if not found:
        raise SystemExit("Không có phiếu nào có mã bắt đầu như vậy.")
    numbers = "\n  ".join(item["id"] for item in found)
    raise SystemExit(
        f"Có {len(found)} phiếu trùng bốn ký tự đầu. Dùng một trong các số:\n  {numbers}"
    )


def _line(item: dict[str, Any]) -> str:
    kind = _KINDS[item["kind"]]
    return f"{item['code_start']}  {item['state']:<11}  {item['created_at'][:16]}  {kind}  {item['id']}"


def _whole(ticket: dict[str, Any]) -> str:
    made_with = " ".join(f"{name}={value}" for name, value in ticket["made_with"].items() if value)
    parts = [
        _line(ticket),
        made_with and f"Làm bằng: {made_with}",
        f"Lời nhắn:\n{ticket['message'] or '(không có hoặc đã xóa)'}",
        ticket["excerpt"] and f"Trích đoạn người gửi đính kèm:\n{ticket['excerpt']}",
        ticket["birth"] and f"Ngày giờ sinh người gửi đính kèm:\n{ticket['birth']}",
        ticket["answer"] and f"Đã trả lời:\n{ticket['answer']}",
    ]
    return "\n\n".join(filter(None, parts))


async def _list(tickets: Tickets, args: argparse.Namespace) -> tuple[str, str, str]:
    found = await tickets.listed(args.state, None)
    lines = [_line(item) for item in found["items"]]
    return "", "", "\n".join([*lines, f"Tổng số: {found['total']}"])


async def _show(tickets: Tickets, args: argparse.Namespace) -> tuple[str, str, str]:
    ident = await _find(tickets, args.code)
    ticket = await tickets.read(ident, birth=True)
    return "ticket.read", f"{ident}{' birth' if ticket['birth'] else ''}", _whole(ticket)


async def _answer(tickets: Tickets, args: argparse.Namespace) -> tuple[str, str, str]:
    words = answered(args.state, args.text)
    ident = await _find(tickets, args.code)
    ticket = await tickets.read(ident, birth=False)
    await tickets.change(ident, args.state, words, ticket["revision"])
    done = _whole(await tickets.read(ident, birth=False))
    return "ticket.change", f"{ident} {args.state}{' answer' if words else ''}", done


async def _erase(tickets: Tickets, args: argparse.Namespace) -> tuple[str, str, str]:
    ident = await _find(tickets, args.code)
    gone = await tickets.erase(ident)
    line = _line(await tickets.read(ident, birth=False))
    if gone:
        done = (
            f"Đã xóa hẳn: {', '.join(_PARTS[name] for name in gone)}.\n"
            "Còn giữ: loại, trạng thái, thời điểm và các phiên bản đã dùng.\n"
            "Bản sao lưu tạo trước lúc này vẫn còn các phần đó, ở dạng mã hóa."
        )
    else:
        done = "Phiếu này không còn gì để xóa."
    return "ticket.erase", " ".join([str(ident), *gone]), f"{line}\n\n{done}"


def _typed(state: str) -> str | None:
    """An argument would stay in the history of the shell and show in the list of processes."""
    if sys.stdin.isatty():
        empty = "" if state == "answered" else " Bỏ trống nếu chỉ đổi trạng thái."
        print(f"Gõ câu trả lời, xuống dòng rồi bấm Ctrl+D.{empty}", file=sys.stderr)
    try:
        words = sys.stdin.read()
    except UnicodeDecodeError:
        raise SystemExit(_ERRORS["VALIDATION_ERROR"]) from None
    return words if words.strip() or state == "answered" else None


def _options(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m db.tickets",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(required=True)
    item = commands.add_parser("list")
    item.add_argument("--state", choices=STATES)
    item.set_defaults(run=_list)
    item = commands.add_parser("show")
    item.add_argument("code")
    item.set_defaults(run=_show)
    item = commands.add_parser("answer")
    item.add_argument("code")
    item.add_argument("--state", choices=STATES, default="answered")
    item.set_defaults(run=_answer)
    item = commands.add_parser("erase")
    item.add_argument("code")
    item.set_defaults(run=_erase)
    return parser.parse_args(argv)


async def _run(args: argparse.Namespace, host: str, password: str, key: str) -> str:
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
        async with AsyncSession(engine) as db, db.begin():
            action, target, done = await args.run(Tickets(db, key), args)
            if action:
                await db.execute(
                    text("""
                        INSERT INTO tuvi.audit_log(action,object,reason)
                        VALUES (:action,:target,'Lệnh trên máy chủ')
                    """),
                    {"action": action, "target": target},
                )
            return str(done)
    except TicketError as exc:
        raise SystemExit(_ERRORS[exc.code]) from None
    finally:
        await engine.dispose()


_ERRORS = {
    "NOT_FOUND": "Không tìm thấy phiếu này.",
    "TICKET_CHANGED": "Phiếu vừa được người khác sửa. Hãy xem lại rồi làm lại.",
    "ANSWER_REQUIRED": "Phiếu chưa có câu trả lời. Hãy ghi câu trả lời.",
    "VALIDATION_ERROR": "Câu trả lời trống, dài quá 1.000 ký tự hoặc có ký tự điều khiển.",
}


def main(
    argv: Sequence[str] | None = None, *, host: str | None = None, secrets: Path | None = None
) -> None:
    args = _options(sys.argv[1:] if argv is None else argv)
    folder = secrets or Path("/run/secrets")
    password, key = (
        (folder / name).read_text(encoding="ascii").strip() for name in ("migrator", "ticket_key")
    )
    if args.run is _answer:
        args.text = _typed(args.state)
    print(asyncio.run(_run(args, host or os.environ.get("DB_HOST", "postgres"), password, key)))


if __name__ == "__main__":
    main()
