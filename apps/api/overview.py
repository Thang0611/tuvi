"""The free overview of a chart, for the guest who made it and for the owner of a saved one.

It is read apart from the chart, so whatever goes wrong here the chart stays on the page.
"""

import asyncio
from collections.abc import Mapping
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from apps.api.charts import refused
from apps.api.preview import allowed, canonical_id, error, guest
from apps.api.settings import Settings
from src.adapters.database import Database
from src.adapters.knowledge import Shelf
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


async def handle(
    request: Request, db: Database, shelf: Shelf, settings: Settings, id: str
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
            return JSONResponse(await compose(db, shelf, chart))
    except ChartError as exc:
        return refused(request, exc)
    except SQLAlchemyError, OSError, ValueError, TypeError, KeyError, RecursionError:
        return error(
            request,
            503,
            "OVERVIEW_UNAVAILABLE",
            "Chưa thể đọc phần tổng quan. Lá số không bị ảnh hưởng.",
        )
