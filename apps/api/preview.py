"""S02 guest endpoints. Parse bounded JSON without reflecting inputs."""

import asyncio
import json
import logging
import re
import secrets
from typing import Any
from uuid import UUID

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from apps.api.settings import Settings
from src.adapters.database import Database
from src.adapters.releases import bucket
from src.application.preview import prepare
from src.domain.calendar import CalendarError

COOKIE = "tuvi_guest"
CHARTS = "/v1/charts"
PATH = CHARTS + "/preview"


def error(
    request: Request, status: int, code: str, message: str, field: str = "body"
) -> JSONResponse:
    return JSONResponse(
        {"code": code, "message": message, "field": field, "request_id": request.state.request_id},
        status,
        headers={"Retry-After": "5"} if status == 503 else None,
    )


def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate key")
    return data


async def body(request: Request) -> dict[str, Any]:
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > 8192:
            raise ValueError("Body too large")
        raw.extend(chunk)
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("Expected object")
    return data


def via_https(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.getlist("x-forwarded-proto") == [
        "https"
    ]


def allowed(request: Request, settings: Settings) -> bool:
    """HTTPS in every environment. Only a developer's own machine may opt out of it."""
    headers = request.headers
    if not via_https(request) and not (
        settings.environment == "local"
        and settings.dev_http_enabled
        and request.url.hostname in {"127.0.0.1", "localhost"}
        and headers.getlist("x-forwarded-proto") == ["http"]
    ):
        return False
    if request.method == "GET":
        return True
    media = headers.getlist("content-type")
    return (
        headers.getlist("x-tuvi-preview") == ["1"]
        and len(media) == 1
        and media[0].split(";", 1)[0].strip().lower() == "application/json"
    )


def guest(request: Request) -> str | None:
    token = request.cookies.get(COOKIE, "")
    return token if re.fullmatch("[0-9a-f]{64}", token) else None


def new_token(previous: str | None) -> str:
    """A fresh token. A returning visitor stays on the same side of a trial release."""
    token = secrets.token_hex(32)
    while previous is not None and bucket(token) != bucket(previous):
        token = secrets.token_hex(32)
    return token


def remember(request: Request, response: JSONResponse, token: str) -> None:
    response.set_cookie(
        COOKIE,
        token,
        max_age=48 * 3600,
        path=request.app.state.guest_path,
        secure=via_https(request),
        httponly=True,
        samesite="strict",
    )


def canonical_id(value: object) -> UUID:
    if not isinstance(value, str):
        raise ValueError("Expected UUID")
    ident = UUID(value)
    if str(ident) != value:
        raise ValueError("Expected canonical UUID")
    return ident


async def handle(
    request: Request, db: Database, settings: Settings, *, delete: bool
) -> JSONResponse:
    if not allowed(request, settings):
        return error(request, 403, "FORBIDDEN", "Yêu cầu không được phép.")
    previous = guest(request)
    try:
        payload = await body(request)
        if delete:
            if payload.keys() != {"preview_id"}:
                raise ValueError("Invalid draft")
            ident = canonical_id(payload["preview_id"])
            async with asyncio.timeout(settings.timeout):
                state = await db.delete_preview(previous, ident) if previous else "missing"
            if state == "expired":
                return error(request, 410, "PREVIEW_EXPIRED", "Bản nháp đã hết hạn.")
            if state != "deleted":
                return error(request, 404, "NOT_FOUND", "Không tìm thấy bản nháp.")
            return JSONResponse({"deleted": True})
        data, nickname, context = prepare(payload, chart_enabled=settings.chart_enabled)
        fresh = new_token(previous)
        async with asyncio.timeout(settings.timeout):
            ident, expiry, rotated = await db.save_preview(previous, fresh, data, nickname, context)
        request.state.rules_version = data["result"]["rules_version"]
        result = JSONResponse(
            {
                "preview_id": str(ident),
                **data["result"],
                "expires_at": expiry.isoformat().replace("+00:00", "Z"),
            }
        )
        secure_cookie = via_https(request)
        # The narrower S02 cookie would otherwise shadow this session on /preview/delete.
        if COOKIE in request.cookies:
            result.delete_cookie(
                COOKIE, path=PATH, secure=secure_cookie, httponly=True, samesite="strict"
            )
        # So would the one from before accounts or tickets were turned on.
        if request.app.state.guest_path != CHARTS:
            result.delete_cookie(
                COOKIE, path=CHARTS, secure=secure_cookie, httponly=True, samesite="strict"
            )
        remember(request, result, fresh if rotated or previous is None else previous)
        return result
    except CalendarError as exc:
        return error(request, 422, exc.code, exc.message, exc.field)
    except ValueError, RecursionError:
        return error(request, 422, "VALIDATION_ERROR", "Hãy kiểm tra nội dung đã gửi.")
    except SQLAlchemyError, OSError:
        return error(request, 503, "PREVIEW_UNAVAILABLE", "Chưa thể xử lý bản nháp. Hãy thử lại.")


async def cleanup(db: Database, timeout: float) -> None:
    while True:
        try:
            async with asyncio.timeout(timeout):
                await db.purge_previews()
        except SQLAlchemyError, OSError:
            logging.getLogger("tuvi.preview").warning("preview_cleanup_unavailable")
        await asyncio.sleep(60)
