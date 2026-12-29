"""Log only trusted metadata, never the raw URL, body, headers or error text."""

import json
import logging
import time
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from apps.api.settings import Settings

logger = logging.getLogger("tuvi.request")
logger.setLevel(logging.INFO)
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())


def failure(request: Request, status: int, code: str) -> JSONResponse:
    return JSONResponse({"code": code, "request_id": request.state.request_id}, status_code=status)


class RequestLog:
    def __init__(self, app: ASGIApp, config: Settings) -> None:
        self.app = app
        self.config = config

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.monotonic()
        try:
            rid = str(UUID(Headers(scope=scope).get("x-request-id", "")))
        except ValueError:
            rid = str(uuid4())
        scope.setdefault("state", {})["request_id"] = rid
        status = 0

        async def respond(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = rid
                headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self.app(scope, receive, respond)
        except Exception:
            if status:
                raise RuntimeError("Response interrupted") from None
            await failure(Request(scope), 500, "INTERNAL_ERROR")(scope, receive, respond)
        finally:
            method = scope["method"]
            logger.info(
                json.dumps(
                    {
                        "timestamp": datetime.now(UTC).isoformat(),
                        "service": "tuvi-api",
                        "environment": self.config.environment,
                        "build": self.config.build,
                        "request_id": rid,
                        "method": method
                        if method in {"GET", "HEAD", "OPTIONS", "POST", "PUT", "DELETE", "PATCH"}
                        else "OTHER",
                        "route": getattr(scope.get("route"), "path", "unmatched"),
                        "status_code": status,
                        "duration_ms": round((time.monotonic() - started) * 1000, 2),
                    }
                )
            )
