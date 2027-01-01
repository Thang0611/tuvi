"""S06 staff routes. Session, live role and a fresh one-time code on every request."""

import asyncio
import os
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api import accounts, preview
from apps.api.observability import failure
from apps.api.profiles import object_id
from apps.api.settings import Settings
from src.adapters import accounts as account_store
from src.adapters import staff, usage
from src.adapters.releases import ReleaseError, Releases
from src.application import staff as policy
from src.application.accounts import AccountError
from src.application.accounts import email as valid_email
from src.application.profiles import ProfileError
from src.application.reading import ReadingError
from src.application.shop import ShopError
from src.application.tickets import TicketError
from src.domain import rulesets
from src.domain.rulesets import BUILTIN, RuleError

ADMIN = "/v1/admin"
RELEASES = ADMIN + "/releases"


class AdminError(Exception):
    def __init__(self, status: int, code: str, field: str | None = None) -> None:
        super().__init__(code)
        self.status, self.code, self.field = status, code, field


class AdminRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def checked(request: Request) -> Response:
            try:
                return await handle(request)
            except AccountError as exc:
                return accounts.reply_error(request, exc)
            except (AdminError, ReadingError, ReleaseError, ShopError, TicketError) as exc:
                response = failure(request, exc.status, exc.code)
                if isinstance(exc, AdminError) and exc.field:
                    return JSONResponse(
                        {
                            "code": exc.code,
                            "field": exc.field,
                            "request_id": request.state.request_id,
                        },
                        exc.status,
                    )
                return response
            except RuleError as exc:
                return JSONResponse(
                    {
                        "code": "RULE_INVALID",
                        "field": exc.field,
                        "request_id": request.state.request_id,
                    },
                    422,
                )
            except ProfileError, ValueError, RecursionError:
                return failure(request, 422, "VALIDATION_ERROR")
            except SQLAlchemyError, TimeoutError, OSError:
                response = failure(request, 503, "DEPENDENCY_UNAVAILABLE")
                response.headers["Retry-After"] = "5"
                return response

        return checked


async def fields(request: Request, keys: set[str]) -> dict[str, Any]:
    data = await preview.body(request)
    if data.keys() != keys:
        raise ValueError("Unexpected body")
    return data


def whole(value: object, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Expected a whole number")
    return value


def words(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Expected text")
    return value


def _query(request: Request, name: str, high: int) -> int | None:
    items = request.query_params.multi_items()
    if not items:
        return None
    if len(items) != 1 or items[0][0] != name or not items[0][1].isdecimal():
        raise ValueError("Unexpected query")
    return whole(int(items[0][1][:19]), 1, high)


class Area:
    """What every staff route shares: the boundary, the signed-in member and the audit trail."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def routes(self) -> APIRouter:
        async def boundary(request: Request) -> None:
            if not accounts.allowed(request, self.settings):
                raise AdminError(403, "FORBIDDEN")

        return APIRouter(route_class=AdminRoute, dependencies=[Depends(boundary)])

    @asynccontextmanager
    async def member(
        self, request: Request, permission: str | None = None
    ) -> AsyncIterator[tuple[AsyncSession, staff.Staff]]:
        """Open a transaction for a staff member. permission None skips the code check only."""
        async with (
            asyncio.timeout(self.settings.timeout),
            request.app.state.health.db.sessions.begin() as db,
        ):
            ident = await accounts.require_account(db, request)
            token = accounts.cookie(request)
            assert token is not None
            person = await staff.find(db, ident, token)
            if not person.roles:
                raise AdminError(403, "FORBIDDEN")
            if permission is not None:
                if person.mfa != "ok":
                    raise AdminError(403, "MFA_REQUIRED")
                if not person.roles & policy.PERMISSIONS[permission]:
                    raise AdminError(403, "FORBIDDEN")
            yield db, person

    @staticmethod
    async def record(
        db: AsyncSession, request: Request, person: staff.Staff, action: str, target: str, why: str
    ) -> None:
        await staff.record(db, person.id, action, target, why, request.state.request_id)


def router(settings: Settings, profile_key: str) -> APIRouter:
    offsite_flag = os.getenv("OFFSITE_ENABLED", "0")
    if offsite_flag not in {"0", "1"}:
        raise ValueError("Invalid OFFSITE_ENABLED")
    offsite = offsite_flag == "1"
    key = policy.secret_key(profile_key)
    area = Area(settings)
    routes, member, record = area.routes(), area.member, area.record

    @routes.get(ADMIN + "/me", operation_id="readStaff")
    async def me(request: Request) -> JSONResponse:
        async with member(request) as (db, person):
            account = await account_store.find(db, ident=person.id)
            assert account is not None
            return JSONResponse(
                {
                    "email": account.email,
                    "roles": [role for role in policy.ROLES if role in person.roles],
                    "mfa": person.mfa,
                    "permissions": policy.granted(person.roles) if person.mfa == "ok" else [],
                }
            )

    @routes.post(ADMIN + "/mfa/enrolment", operation_id="enrolStaffDevice")
    async def enrol(request: Request) -> JSONResponse:
        password = words((await fields(request, {"password"}))["password"])
        async with member(request) as (db, person):
            if person.mfa != "enrol":
                raise AdminError(409, "ALREADY_ENROLLED")
            if await accounts.verify_account_password(db, person.id, password):
                secret = policy.new_secret()
                if not await staff.start_enrolment(db, person.id, secret, key):
                    raise AdminError(409, "ALREADY_ENROLLED")
                account = await account_store.find(db, ident=person.id)
                assert account is not None
                await record(db, request, person, "mfa.enrol", str(person.id), "")
                return JSONResponse(
                    {"secret": secret, "uri": policy.enrol_uri(secret, account.email)}
                )
        # Outside the transaction on purpose: the counted attempt must be committed.
        raise AdminError(403, "REAUTH_FAILED")

    @routes.post(ADMIN + "/mfa", operation_id="passStaffCode")
    async def pass_code(request: Request) -> JSONResponse:
        code = (await fields(request, {"code"}))["code"]
        limited = False
        async with member(request) as (db, person):
            if not await account_store.attempt(db, "mfa", str(person.id), 7):
                limited = True
            else:
                token = accounts.cookie(request)
                assert token is not None
                if await staff.pass_mfa(db, person.id, token, code, key):
                    await record(db, request, person, "mfa.pass", str(person.id), "")
                    return JSONResponse({"ok": True})
        if limited:
            raise AccountError(429, "RATE_LIMITED")
        raise AdminError(403, "INVALID_CODE")

    @routes.get(ADMIN + "/staff", operation_id="listStaff")
    async def list_staff(request: Request) -> JSONResponse:
        async with member(request, "staff:manage") as (db, _):
            return JSONResponse({"items": await staff.members(db)})

    @routes.put(ADMIN + "/staff", operation_id="setStaffRoles")
    async def set_staff(request: Request) -> JSONResponse:
        data = await fields(request, {"email", "roles", "reason"})
        address, roles = valid_email(data["email"]), policy.role_set(data["roles"])
        why = policy.reason(data["reason"])
        async with member(request, "staff:manage") as (db, person):
            target = await account_store.find(db, email=address)
            if target is None or not target.verified:
                raise AdminError(404, "NOT_FOUND")
            if target.id == person.id:
                # Also guarantees that at least one admin always remains.
                raise AdminError(403, "OWN_ROLES")
            await staff.set_roles(db, target.id, roles, person.id)
            names = ",".join(sorted(roles)) or "none"
            await record(db, request, person, "staff.roles", f"{target.id} {names}", why)
            return JSONResponse({"items": await staff.members(db)})

    @routes.get(RELEASES, operation_id="listReleases")
    async def list_releases(request: Request) -> JSONResponse:
        async with member(request, "releases:read") as (db, _):
            return JSONResponse(await Releases(db, settings.build).overview())

    @routes.get(RELEASES + "/tables", operation_id="readRuleTables")
    async def tables(request: Request) -> JSONResponse:
        async with member(request, "releases:read"):
            return JSONResponse({"version": BUILTIN.version, "tables": rulesets.effective(BUILTIN)})

    @routes.post(RELEASES, operation_id="createRelease")
    async def create_release(request: Request) -> JSONResponse:
        data = await fields(request, {"version", "document", "source"})
        version, source = words(data["version"]), policy.reason(data["source"])
        async with member(request, "releases:draft") as (db, person):
            store = Releases(db, settings.build)
            ident = await store.create(person.id, version, data["document"], source)
            await record(db, request, person, "release.create", version, source)
            return JSONResponse(await store.detail(ident), 201)

    @routes.post(RELEASES + "/rollback", operation_id="rollbackRelease")
    async def rollback(request: Request) -> JSONResponse:
        data = await fields(request, {"version", "revision", "reason"})
        version, revision = words(data["version"]), whole(data["revision"], 1, 2**31 - 1)
        why = policy.reason(data["reason"])
        async with member(request, "releases:publish") as (db, person):
            store = Releases(db, settings.build)
            await store.rollback(version, revision)
            await record(db, request, person, "release.rollback", version, why)
            return JSONResponse(await store.overview())

    @routes.get(RELEASES + "/{id}", operation_id="readRelease")
    async def read_release(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with member(request, "releases:read") as (db, _):
            return JSONResponse(await Releases(db, settings.build).detail(ident))

    @routes.post(RELEASES + "/{id}/check", operation_id="recheckRelease")
    async def recheck(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        await fields(request, set())
        async with member(request, "releases:draft") as (db, person):
            store = Releases(db, settings.build)
            await store.recheck(ident)
            result = await store.detail(ident)
            await record(db, request, person, "release.check", result["version"], "")
            return JSONResponse(result, 202)

    @routes.post(RELEASES + "/{id}/publish", operation_id="publishRelease")
    async def publish(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        data = await fields(request, {"percent", "revision", "reason"})
        percent = whole(data["percent"], 1, 100)
        revision, why = whole(data["revision"], 1, 2**31 - 1), policy.reason(data["reason"])
        async with member(request, "releases:publish") as (db, person):
            store = Releases(db, settings.build)
            await store.publish(ident, percent, revision)
            result = await store.detail(ident)
            check = result["check"]
            target = (
                f"{result['version']} {percent}% checked={check['done']}/{check['total']} "
                f"book_answers={check['approved']}"
            )
            await record(db, request, person, "release.publish", target, why)
            return JSONResponse(result)

    @routes.get(ADMIN + "/metrics", operation_id="readMetrics")
    async def metrics(request: Request) -> JSONResponse:
        days = _query(request, "days", 90) or 7
        services = await request.app.state.health.services()
        async with member(request, "metrics:read") as (db, _):
            return JSONResponse(await usage.metrics(db, days, services, offsite))

    @routes.get(ADMIN + "/audit", operation_id="readAudit")
    async def audit(request: Request) -> JSONResponse:
        before = _query(request, "before", 2**62)
        async with member(request, "audit:read") as (db, person):
            items = await staff.trail(db, before)
            await record(db, request, person, "audit.read", f"before {before or 'latest'}", "")
            return JSONResponse({"items": items})

    @routes.get(ADMIN + "/deletions/{id}", operation_id="readDeletionStatus")
    async def deletion(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with member(request, "deletions:read") as (db, person):
            result = await staff.deletion(db, ident)
            await record(db, request, person, "deletion.read", str(ident), "")
        if result is None:
            raise AdminError(404, "NOT_FOUND")
        return JSONResponse(result)

    return routes
