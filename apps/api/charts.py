"""Chart confirmation, reads, and periods within the preview guest boundary."""

import asyncio
import re
from uuid import UUID

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from apps.api.preview import CHARTS, allowed, body, canonical_id, error, guest
from apps.api.settings import Settings
from src.adapters.database import Database
from src.application.charts import ChartError
from src.domain.periods import read_year
from src.domain.rulesets import BUILTIN

_ERRORS = {
    "NOT_FOUND": (404, "Không tìm thấy bản nháp hoặc lá số."),
    "PREVIEW_EXPIRED": (410, "Bản nháp đã hết hạn."),
    "RULES_CHANGED": (409, "Quy tắc đã thay đổi. Hãy đối chiếu lại."),
    "IDEMPOTENCY_CONFLICT": (409, "Khóa yêu cầu đã được dùng cho bản nháp khác."),
    "RULE_PENDING": (422, "Chưa thể tạo lá số với bản nháp này."),
    "YEAR_OUT_OF_RANGE": (422, "Năm xem nằm ngoài phạm vi của lá số này."),
}


def refused(request: Request, exc: ChartError) -> JSONResponse:
    status, message = _ERRORS[exc.code]
    return error(request, status, exc.code, message)


async def command(request: Request) -> tuple[UUID, UUID, str]:
    keys = request.headers.getlist("idempotency-key")
    data = await body(request)
    expected = data.get("expected_rules_version")
    if (
        len(keys) != 1
        or data.keys() != {"preview_id", "expected_rules_version", "confirmed"}
        or data["confirmed"] is not True
        or not isinstance(expected, str)
        or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", expected)
    ):
        raise ValueError("Invalid chart command")
    return canonical_id(data["preview_id"]), canonical_id(keys[0]), expected


async def handle(
    request: Request,
    db: Database,
    settings: Settings,
    chart_id: str | None = None,
    *,
    periods: bool = False,
) -> JSONResponse:
    if not allowed(request, settings):
        return error(request, 403, "FORBIDDEN", "Yêu cầu không được phép.")
    year = None
    try:
        if chart_id is None:
            preview_id, key, expected = await command(request)
        else:
            ident = canonical_id(chart_id)
            if periods:
                query = request.query_params.multi_items()
                if (
                    len(query) != 1
                    or query[0][0] != "year"
                    or not re.fullmatch("(?:19|20)[0-9]{2}|2100", query[0][1])
                ):
                    raise ValueError("Invalid period query")
                year = int(query[0][1])
    except ValueError, RecursionError:
        return error(request, 422, "VALIDATION_ERROR", "Hãy kiểm tra nội dung đã gửi.")

    try:
        secret = guest(request)
        if not secret:
            raise ChartError("NOT_FOUND")
        async with asyncio.timeout(settings.timeout):
            if chart_id is not None:
                facts = await db.read_chart(secret, ident)
                if year is not None:
                    try:
                        ruleset = BUILTIN
                        if facts["rules_version"] != BUILTIN.version:
                            ruleset = await db.rules(facts["rules_version"])
                        request.state.rules_version = facts["rules_version"]
                        facts = read_year(facts, year, ruleset)
                    except ValueError:
                        raise ChartError("YEAR_OUT_OF_RANGE") from None
                else:
                    request.state.rules_version = facts.get("rules_version")
                return JSONResponse({"chart_version_id": str(ident), **facts})
            ident = await db.create_chart(secret, preview_id, key, expected, settings.chart_enabled)
            request.state.rules_version = expected
            return JSONResponse(
                {
                    "chart_version_id": str(ident),
                    "status": "ready",
                    "links": {"self": f"{CHARTS}/{ident}"},
                },
                201,
            )
    except ChartError as exc:
        return refused(request, exc)
    except SQLAlchemyError, OSError, ValueError, TypeError, KeyError, RecursionError:
        return error(request, 503, "CHART_UNAVAILABLE", "Chưa thể xử lý lá số. Hãy thử lại.")
