"""Tools that need no account: calendar, choice of days, Bát Tự. Nothing is stored or logged.

What a visitor sends travels in the body, never in the address, because it may hold a birth date.
"""

import asyncio

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from apps.api.observability import failure
from apps.api.preview import allowed, body, error
from apps.api.settings import Settings
from src.domain.calendar import CalendarError
from src.domain.tool_error import ToolError
from src.domain.tools import TOOLS


def router(settings: Settings) -> APIRouter:
    routes = APIRouter()

    @routes.post("/v1/tools/{tool}")
    async def run(tool: str, request: Request) -> JSONResponse:
        if not allowed(request, settings):
            return error(request, 403, "FORBIDDEN", "Yêu cầu không hợp lệ.")
        work = TOOLS.get(tool)
        if work is None:
            return failure(request, 404, "NOT_FOUND")
        try:
            payload = await body(request)
        except ValueError, RecursionError:
            return error(request, 422, "VALIDATION_ERROR", "Dữ liệu gửi lên không hợp lệ.")
        try:
            async with asyncio.timeout(settings.timeout):
                return JSONResponse(await asyncio.to_thread(work, payload))
        except (ToolError, CalendarError) as exc:
            return error(request, 422, exc.code, exc.message, exc.field)
        except TimeoutError:
            return error(request, 503, "TOOL_UNAVAILABLE", "Máy chủ đang bận. Bạn hãy thử lại.")

    return routes
