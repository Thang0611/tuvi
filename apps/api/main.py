import asyncio
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import yaml
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from apps.api import (
    accounts,
    admin,
    ai,
    charts,
    circles,
    google,
    knowledge,
    overview,
    preview,
    profiles,
    readings,
    reports,
    sales,
    shares,
    shop,
    threads,
    tickets,
    tools,
)
from apps.api.auth import require_admin
from apps.api.content import PAGE_SLUGS, published_content
from apps.api.observability import RequestLog, failure
from apps.api.settings import Settings
from src.adapters.google import Google
from src.adapters.knowledge import Shelf
from src.adapters.usage import Usage
from src.application.accounts import invited
from src.application.report import mail_key
from src.application.shop import Bank, shop_key
from src.application.system_health import Health


class ContractAPI(FastAPI):
    """Use the versioned contract rather than inferring it from JSONResponse."""

    def openapi(self) -> dict[str, Any]:
        if self.openapi_schema is None:
            spec: dict[str, Any] = yaml.safe_load(
                (Path(__file__).resolve().parents[2] / "contracts/openapi.yaml").read_text()
            )
            self.openapi_schema = spec
        return self.openapi_schema


async def get_health(request: Request) -> Health:
    health: Health = request.app.state.health
    return health


Probe = Annotated[Health, Depends(get_health)]


def connect(config: Settings) -> Health:
    return Health(
        config.db_host,
        config.api.get_secret_value(),
        config.redis_host,
        config.redis.get_secret_value(),
        config.pool_size,
        config.max_overflow,
        config.timeout,
        worker_enabled=config.worker_enabled,
        environment=config.environment,
    )


def own_key(settings: Settings, name: str) -> str:
    """A key of a layer that is not always there. It opens nothing else."""
    try:
        path = Path(os.getenv("SECRETS_DIR", "/run/secrets")) / name
        value = path.read_text(encoding="ascii").rstrip("\n")
    except OSError, UnicodeError:
        raise ValueError(f"Missing or invalid secret: {name}") from None
    others = (settings.api, settings.redis, settings.status_admin, settings.status_viewer)
    # SePay draws its own, like whsec_ and 32 letters and digits. Ours may be pasted there instead.
    form = "[a-f0-9]{64}|whsec_[A-Za-z0-9]{32,128}" if name == "sepay_webhook" else "[a-f0-9]{64}"
    if not re.fullmatch(form, value) or value in {other.get_secret_value() for other in others}:
        raise ValueError(f"Invalid secret: {name}")
    return value


def create_app(config: Settings | None = None) -> FastAPI:
    settings = config or Settings.load()
    periods_flag = os.getenv("CHART_PERIODS_ENABLED", "1")
    if periods_flag not in {"0", "1"}:
        raise ValueError("Invalid CHART_PERIODS_ENABLED")

    accounts_flag = os.getenv("ACCOUNTS_ENABLED", "0")
    if accounts_flag not in {"0", "1"}:
        raise ValueError("Invalid ACCOUNTS_ENABLED")
    accounts_enabled = accounts_flag == "1"
    if accounts_enabled and settings.dev_http_enabled:
        raise ValueError("Accounts need HTTPS")
    if accounts_enabled:
        people = invited()
        if settings.environment == "production" and not (
            people and all("@" in one for one in people)
        ):
            raise ValueError("Production takes whole addresses in ACCOUNT_EMAILS only")
        if settings.environment == "production" and not settings.mail_enabled:
            raise ValueError("Without mail the codes would be kept in clear")
    google_flag = os.getenv("GOOGLE_ENABLED", "0")
    if google_flag not in {"0", "1"} or (google_flag == "1" and not accounts_enabled):
        raise ValueError("Invalid GOOGLE_ENABLED")
    if settings.shop_enabled and not accounts_enabled:
        raise ValueError("The shop needs accounts")
    if settings.shop_pretend and not settings.shop_enabled:
        raise ValueError("Invalid SHOP_PRETEND")
    if settings.environment == "production" and settings.shop_enabled != settings.shop_pretend:
        raise ValueError("No real money in production yet")
    # A report comes along with a chart that was bought, and prints the facts of a year.
    if settings.reports_enabled and not (settings.shop_enabled and periods_flag == "1"):
        raise ValueError("Reports need the shop and the layer of periods")
    if settings.mail_enabled and not accounts_enabled:
        raise ValueError("There is no mail without accounts")
    admin_flag = os.getenv("ADMIN_ENABLED", "0")
    if admin_flag not in {"0", "1"} or (admin_flag == "1" and not accounts_enabled):
        raise ValueError("Invalid ADMIN_ENABLED")
    usage = Usage(settings.build) if admin_flag == "1" else None
    # Needs none of the above and runs in production too.
    tickets_flag = os.getenv("TICKETS_ENABLED", "0")
    if tickets_flag not in {"0", "1"}:
        raise ValueError("Invalid TICKETS_ENABLED")
    tickets_enabled = tickets_flag == "1"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        health = connect(settings)
        app.state.health = health
        sweepers = [
            asyncio.create_task(preview.cleanup(health.db, settings.timeout)),
            # Also where tickets are off: what was taken in before has to go in time. Needs no key.
            asyncio.create_task(tickets.cleanup(health.db, settings.timeout)),
            asyncio.create_task(app.state.shelf.warm(health.db)),
        ]
        if accounts_enabled:
            sweepers.append(asyncio.create_task(accounts.cleanup(health.db, settings.timeout)))
        if usage:
            sweepers.append(asyncio.create_task(usage.run(health.db.sessions, settings.timeout)))
        try:
            yield
        finally:
            for sweeper in sweepers:
                sweeper.cancel()
            await asyncio.gather(*sweepers, return_exceptions=True)
            if usage:
                with suppress(TimeoutError, SQLAlchemyError, OSError):
                    async with asyncio.timeout(settings.timeout):
                        await usage.flush(health.db.sessions)
            await health.close()

    app = ContractAPI(lifespan=lifespan, openapi_url=None, redirect_slashes=False)
    app.add_middleware(RequestLog, config=settings, usage=usage)
    # Where the browser sends the token of a guest. Claiming a chart and reporting one need it too.
    app.state.guest_path = "/v1" if accounts_enabled or tickets_enabled else preview.CHARTS
    app.state.shelf = shelf = Shelf()
    profile_key = None
    if accounts_enabled:
        profile_key = own_key(settings, "profile_key")
        letters = mail_key(profile_key) if settings.mail_enabled else None
        app.include_router(accounts.router(settings, letters))
        if google_flag == "1":
            app.include_router(google.router(settings, Google.load(settings.environment)))
        app.include_router(profiles.router(settings, profile_key, shelf))
        app.include_router(shares.reader(settings, profile_key))
        app.include_router(shares.router(settings, profile_key))
        app.include_router(circles.router(settings, profile_key))
        app.include_router(tools.saved(settings, profile_key))
        app.include_router(readings.router(settings, profile_key, shelf))
        app.include_router(threads.router(settings, profile_key, shelf))
        if usage:
            app.include_router(admin.router(settings, profile_key))
            app.include_router(knowledge.router(settings))
            app.include_router(ai.router(settings, profile_key, shelf))
        if settings.shop_enabled:
            bank, webhook_key = Bank.load(), own_key(settings, "sepay_webhook")
            if webhook_key == profile_key:
                raise ValueError("Secrets must be distinct")
            app.include_router(shop.router(settings, profile_key, webhook_key, shelf, bank))
            if usage:
                app.include_router(sales.router(settings, shop_key(profile_key), bank))
            if settings.reports_enabled:
                app.include_router(reports.router(settings, profile_key, shelf))
    app.include_router(tools.router(settings))
    if tickets_enabled:
        ticket_key = own_key(settings, "ticket_key")
        if ticket_key == profile_key:
            raise ValueError("Secrets must be distinct")
        app.include_router(tickets.router(settings, ticket_key, profile_key))
        if usage:
            app.include_router(tickets.desk(settings, ticket_key))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        if exc.status_code == 401:
            return JSONResponse(
                {"code": "UNAUTHENTICATED"},
                401,
                headers={"WWW-Authenticate": 'Basic realm="tuvi-internal"'},
            )
        if exc.status_code == 403:
            return JSONResponse({"code": "FORBIDDEN"}, 403)
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        response = failure(request, exc.status_code, code)
        if exc.status_code == 405 and exc.headers:
            response.headers["Allow"] = exc.headers.get("Allow", "GET")
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return failure(request, 422, "VALIDATION_ERROR")

    @app.get("/health/live", operation_id="live")
    async def live() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready", operation_id="ready")
    async def ready(health: Probe) -> JSONResponse:
        code = await health.readiness()
        if code:
            return JSONResponse(
                {"status": "not_ready", "code": code}, 503, headers={"Retry-After": "5"}
            )
        return JSONResponse({"status": "ready"})

    @app.get("/v1/examples/default", operation_id="defaultExample")
    async def example(request: Request, health: Probe) -> JSONResponse:
        return await published_content(request, health.db, "default", settings.timeout)

    @app.get("/v1/pages/{slug}", operation_id="publicPage")
    async def page(request: Request, slug: str, health: Probe) -> JSONResponse:
        if slug not in PAGE_SLUGS:
            return failure(request, 404, "NOT_FOUND")
        return await published_content(request, health.db, slug, settings.timeout)

    @app.post(preview.PATH, operation_id="previewChart")
    async def preview_chart(request: Request, health: Probe) -> JSONResponse:
        return await preview.handle(request, health.db, settings, delete=False)

    @app.post(preview.PATH + "/delete", operation_id="deletePreview")
    async def delete_preview(request: Request, health: Probe) -> JSONResponse:
        return await preview.handle(request, health.db, settings, delete=True)

    @app.post(preview.CHARTS, operation_id="createChart")
    async def create_chart(request: Request, health: Probe) -> JSONResponse:
        return await charts.handle(request, health.db, settings)

    @app.get(preview.CHARTS + "/{id}", operation_id="readChart")
    async def read_chart(request: Request, health: Probe, id: str) -> JSONResponse:
        if id == "preview":
            raise HTTPException(405, headers={"Allow": "POST"})
        return await charts.handle(request, health.db, settings, id)

    @app.get(preview.CHARTS + "/{id}/periods", operation_id="readChartPeriods")
    async def read_chart_periods(request: Request, health: Probe, id: str) -> JSONResponse:
        if periods_flag == "0":
            return preview.error(request, 403, "FORBIDDEN", "Lớp vận đang tắt.")
        return await charts.handle(request, health.db, settings, id, periods=True)

    @app.get(preview.CHARTS + "/{id}/overview", operation_id="readChartOverview")
    async def read_chart_overview(request: Request, health: Probe, id: str) -> JSONResponse:
        return await overview.read_overview(request, health.db, shelf, settings, id)

    @app.get(preview.CHARTS + "/{id}/map", operation_id="readChartMap")
    async def read_chart_map(request: Request, health: Probe, id: str) -> JSONResponse:
        return await overview.read_map(request, health.db, settings, id)

    @app.get("/v1/internal/status", operation_id="internalStatus")
    async def status(request: Request, health: Probe) -> JSONResponse:
        require_admin(request, settings)
        services = await health.services()
        healthy = all(service["status"] == "healthy" for service in services.values())
        return JSONResponse(
            {
                "status": "healthy" if healthy else "degraded",
                "build": {"commit": settings.build, "environment": settings.environment},
                "checked_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                "services": services,
            }
        )

    return app
