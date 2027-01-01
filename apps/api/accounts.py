"""S05 authentication. Never send mail codes in HTTP responses."""

import asyncio
import logging
import re
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api import preview
from apps.api.observability import failure
from apps.api.settings import Settings
from src.adapters import accounts as store
from src.adapters import shares
from src.adapters.database import Database
from src.application import accounts as auth
from src.application.accounts import AccountError

COOKIE = "tuvi_session"
SESSION_PATH = "/v1/sessions"
AUTH_PATH = "/v1/auth/"
ME_PATH = "/v1/me"
COOKIE_PATH = "/v1"
WINDOW = "900"
LIMITS = {
    "register": 4,
    "verify": 7,
    "recovery": 4,
    "reset": 7,
    "login": 7,
}
FIELDS = {
    "register": {"email", "password"},
    "verify": {"email", "code", "password"},
    "recovery": {"email"},
    "reset": {"email", "code", "password"},
    "login": {"email", "password"},
    "logout": set(),
}


def allowed(request: Request, settings: Settings) -> bool:
    if not preview.via_https(request):
        return False
    if request.method == "GET":
        return True
    media = request.headers.getlist("content-type")
    return (
        request.headers.getlist("x-tuvi-account") == ["1"]
        and len(media) == 1
        and media[0].split(";", 1)[0].strip().lower() == "application/json"
    )


def cookie(request: Request) -> str | None:
    token = request.cookies.get(COOKIE, "")
    return token if re.fullmatch("[a-f0-9]{64}", token) else None


def reply_error(request: Request, error: AccountError) -> JSONResponse:
    response = failure(request, error.status, error.code)
    if error.status in {429, 503}:
        response.headers["Retry-After"] = WINDOW if error.status == 429 else "5"
    return response


async def require_account(db: AsyncSession, request: Request) -> UUID:
    token = cookie(request)
    ident = await store.session_account(db, token) if token else None
    if ident is None:
        raise AccountError(401, "UNAUTHENTICATED")
    return ident


async def verify_account_password(db: AsyncSession, user_id: UUID, password: str) -> bool:
    if not await store.attempt(db, "reauth", str(user_id), 7):
        raise AccountError(429, "RATE_LIMITED")
    try:
        value = auth.password(password)
    except ValueError:
        return False
    account = await store.find(db, ident=user_id)
    return await auth.matches(value, account.password if account else None)


async def cleanup(db: Database, timeout: float) -> None:
    logger = logging.getLogger("tuvi.accounts")
    while True:
        try:
            async with asyncio.timeout(timeout), db.sessions.begin() as session:
                await session.execute(text("SELECT tuvi.purge_account_state()"))
                await shares.sweep(session)
        except TimeoutError, SQLAlchemyError, OSError:
            logger.warning("Account cleanup deferred")
        await asyncio.sleep(60)


async def _throttle(db: Database, action: str, address: str) -> None:
    async with db.sessions.begin() as session:
        # The budget of everybody bounds computation. One address that is out of tries takes nothing
        # from it, or whoever knows one could shut out all.
        enough = await store.attempt(session, action, address, LIMITS[action])
        enough = enough and await store.attempt(session, action, "", 120)
    if not enough:
        raise AccountError(429, "RATE_LIMITED")


async def _login(db: Database, address: str, value: str, prior: str | None) -> JSONResponse:
    async with db.sessions() as session:
        candidate = await store.find(session, email=address)
    matches = await auth.matches(value, candidate.password if candidate else None)
    if candidate is None or not matches or not candidate.verified:
        raise AccountError(401, "INVALID_CREDENTIALS")
    async with db.sessions.begin() as session:
        account = await store.find(session, ident=candidate.id, lock=True)
        if not account or not account.verified or candidate.password != account.password:
            raise AccountError(401, "INVALID_CREDENTIALS")
        if prior:
            await store.revoke(session, prior)
        token = await store.issue_session(session, account.id)
    return signed_in(account, token)


def signed_in(account: store.Account, token: str) -> JSONResponse:
    response = JSONResponse(account.public())
    response.set_cookie(
        COOKIE,
        token,
        max_age=store.SESSION_SECONDS,
        path=COOKIE_PATH,
        secure=True,
        httponly=True,
        samesite="strict",
    )
    return response


async def _challenge(
    db: Database,
    action: str,
    address: str,
    value: str | None,
    code: str | None,
    mail_key: str | None,
) -> JSONResponse:
    record = await auth.new_password(value) if value and action != "verify" else None
    async with db.sessions.begin() as session:
        if action == "register":
            assert record is not None
            await store.create(session, address, record)
        account = await store.find(session, email=address, lock=True)
        if action == "register":
            if account and not account.verified:
                # Nobody has shown yet that it is theirs, so the last one to ask counts.
                assert record is not None
                await store.reset(session, account.id, record)
                await store.send_code(session, account.id, "verify", mail_key)
            return JSONResponse({"accepted": True}, 202)
        if action == "recovery":
            if account and account.verified:
                await store.send_code(session, account.id, "reset", mail_key)
            return JSONResponse({"accepted": True}, 202)
        assert code is not None
        purpose = "verify" if action == "verify" else "reset"
        # Somebody else may have asked for this address with a password of their own, and the letter
        # still goes to its owner. Whoever holds the code has to know the password too.
        if (
            account is None
            or account.verified != (purpose == "reset")
            or (purpose == "verify" and not await auth.matches(value or "", account.password))
            or not await store.redeem(session, account.id, purpose, code)
        ):
            raise AccountError(422, "INVALID_CODE")
        if purpose == "verify":
            await store.verify(session, account.id)
        else:
            assert record is not None
            await store.reset(session, account.id, record)
    return JSONResponse({"ok": True})


async def _command(
    request: Request, db: Database, action: str, mail_key: str | None
) -> JSONResponse:
    data = await preview.body(request)
    if data.keys() != FIELDS[action]:
        raise ValueError("Unexpected body")
    prior = cookie(request)
    if action == "logout":
        if prior:
            async with db.sessions.begin() as session:
                await store.revoke(session, prior)
        response = JSONResponse({"ok": True})
        response.delete_cookie(
            COOKIE, path=COOKIE_PATH, secure=True, httponly=True, samesite="strict"
        )
        return response
    address = auth.address(data["email"])
    value = auth.password(data["password"]) if "password" in data else None
    code = auth.code(data["code"]) if "code" in data else None
    if not auth.welcome(address):
        # As for an address without an account, so that nobody learns who is on the list.
        if action in {"register", "recovery"}:
            return JSONResponse({"accepted": True}, 202)
        if action == "login":
            raise AccountError(401, "INVALID_CREDENTIALS")
        raise AccountError(422, "INVALID_CODE")
    await _throttle(db, action, address)
    if action == "login":
        assert value is not None
        return await _login(db, address, value, prior)
    return await _challenge(db, action, address, value, code, mail_key)


def router(settings: Settings, mail_key: str | None = None) -> APIRouter:
    routes = APIRouter()

    async def dispatch(request: Request, action: str) -> JSONResponse:
        if not allowed(request, settings):
            return reply_error(request, AccountError(403, "FORBIDDEN"))
        db: Database = request.app.state.health.db
        try:
            if request.query_params:
                raise ValueError("Unexpected query")
            async with asyncio.timeout(settings.timeout):
                if action != "me":
                    return await _command(request, db, action, mail_key)
                async with db.sessions.begin() as session:
                    ident = await require_account(session, request)
                    account = await store.find(session, ident=ident)
                    assert account is not None
                    return JSONResponse(account.public())
        except AccountError as error:
            return reply_error(request, error)
        except ValueError:
            return reply_error(request, AccountError(422, "VALIDATION_ERROR"))
        except TimeoutError, SQLAlchemyError, OSError:
            return reply_error(request, AccountError(503, "ACCOUNT_UNAVAILABLE"))

    @routes.post(AUTH_PATH + "register", operation_id="registerAccount")
    async def register(request: Request) -> JSONResponse:
        return await dispatch(request, "register")

    @routes.post(AUTH_PATH + "verify", operation_id="verifyAccount")
    async def verify(request: Request) -> JSONResponse:
        return await dispatch(request, "verify")

    @routes.post(AUTH_PATH + "recovery", operation_id="requestAccountRecovery")
    async def recovery(request: Request) -> JSONResponse:
        return await dispatch(request, "recovery")

    @routes.post(AUTH_PATH + "reset", operation_id="resetAccountPassword")
    async def reset(request: Request) -> JSONResponse:
        return await dispatch(request, "reset")

    @routes.post(SESSION_PATH, operation_id="createSession")
    async def login(request: Request) -> JSONResponse:
        return await dispatch(request, "login")

    @routes.delete(SESSION_PATH, operation_id="deleteSession")
    async def logout(request: Request) -> JSONResponse:
        return await dispatch(request, "logout")

    @routes.get(ME_PATH, operation_id="readAccount")
    async def me(request: Request) -> JSONResponse:
        return await dispatch(request, "me")

    return routes
