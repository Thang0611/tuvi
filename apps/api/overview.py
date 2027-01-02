"""The free overview and the free map of a chart, for the guest who made it and for the owner of a
saved one.

They are read apart from the chart, so whatever goes wrong here the chart stays on the page.
"""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from apps.api.charts import refused
from apps.api.preview import allowed, canonical_id, error, guest
from apps.api.settings import Settings
from src.adapters.database import Database
from src.adapters.knowledge import Shelf
from src.application.chart_map import chart_map
from src.application.charts import ChartError
from src.application.overview import overview


async def compose(db: Database, shelf: Shelf, chart: Mapping[str, Any]) -> dict[str, Any]:
    """The rules the chart was cast with decide which statements stay open."""
    ruleset = await db.rules(chart["rules_version"])
    async with db.sessions() as session:
        served = await shelf.serving(session)
    if served is None:
        return overview(chart, None, None, ruleset=ruleset)
    return overview(chart, served.version, served.library, served.reviews, ruleset)


async def read_overview(
    request: Request, db: Database, shelf: Shelf, settings: Settings, id: str
) -> JSONResponse:
    async def made(chart: Mapping[str, Any]) -> dict[str, Any]:
        return await compose(db, shelf, chart)

    return await _handle(
        request,
        db,
        settings,
        id,
        made,
        "OVERVIEW_UNAVAILABLE",
        "Chưa thể đọc phần tổng quan. Lá số không bị ảnh hưởng.",
    )


async def read_map(request: Request, db: Database, settings: Settings, id: str) -> JSONResponse:
    async def made(chart: Mapping[str, Any]) -> dict[str, Any]:
        return chart_map(chart)

    return await _handle(
        request,
        db,
        settings,
        id,
        made,
        "MAP_UNAVAILABLE",
        "Chưa thể đọc bản đồ lá số. Lá số không bị ảnh hưởng.",
    )


async def _handle(
    request: Request,
    db: Database,
    settings: Settings,
    id: str,
    made: Callable[[Mapping[str, Any]], Awaitable[dict[str, Any]]],
    code: str,
    message: str,
) -> JSONResponse:
    if not allowed(request, settings):
        return error(request, 403, "FORBIDDEN", "Yêu cầu không được phép.")
    try:
        ident = canonical_id(id)
        if request.query_params:
            raise ValueError("Unexpected query")
    except ValueError:
        return error(request, 422, "VALIDATION_ERROR", "Hãy kiểm tra nội dung đã gửi.")
    try:
        secret = guest(request)
        if not secret:
            raise ChartError("NOT_FOUND")
        async with asyncio.timeout(settings.timeout):
            chart = {"chart_version_id": str(ident), **await db.read_chart(secret, ident)}
            request.state.rules_version = chart["rules_version"]
            return JSONResponse(await made(chart))
    except ChartError as exc:
        return refused(request, exc)
    except SQLAlchemyError, OSError, ValueError, TypeError, KeyError, RecursionError:
        return error(request, 503, code, message)
