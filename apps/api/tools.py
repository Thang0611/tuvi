"""Tools that need no account: calendar, choice of days, Bát Tự. Nothing is stored or logged.

What a visitor sends travels in the body, never in the address, because it may hold a birth date.
"""

import asyncio
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from apps.api.observability import failure
from apps.api.preview import allowed, body, error
from apps.api.profiles import PROFILES, Owner, chart_of, object_id
from apps.api.settings import Settings
from src.application.saved_tools import ASKS
from src.application.saved_tools import run as run_saved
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
        return await answer(request, settings, work, payload)

    return routes


async def answer(
    request: Request, settings: Settings, work: Callable[..., dict[str, Any]], *given: Any
) -> JSONResponse:
    try:
        async with asyncio.timeout(settings.timeout):
            return JSONResponse(await asyncio.to_thread(work, *given))
    except (ToolError, CalendarError) as exc:
        return error(request, 422, exc.code, exc.message, exc.field)
    except TimeoutError:
        return error(request, 503, "TOOL_UNAVAILABLE", "Máy chủ đang bận. Bạn hãy thử lại.")


def saved(settings: Settings, profile_key: str) -> APIRouter:
    """The same tools on a saved chart. The birth is read here and never travels."""
    shared = Owner(settings, profile_key)
    routes = shared.routes()

    @routes.post(PROFILES + "/{id}/tools/{tool}", operation_id="runSavedTool")
    async def run(request: Request, id: str, tool: str) -> JSONResponse:
        ident = object_id(id)
        if tool not in ASKS:
            return failure(request, 404, "NOT_FOUND")
        try:
            asked = await body(request)
        except ValueError, RecursionError:
            return error(request, 422, "VALIDATION_ERROR", "Dữ liệu gửi lên không hợp lệ.")
        async with shared.store(request) as profiles:
            profile = await profiles.read(ident)
            chart_of(request, profile)
        return await answer(request, settings, run_saved, profile.values["birth"], tool, asked)

    return routes
