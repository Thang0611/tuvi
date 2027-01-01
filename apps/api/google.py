"""FR-18. Signing in with Google. Two accounts are never joined because their addresses agree."""

import asyncio
import re
import secrets
from hmac import compare_digest

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from apps.api import accounts
from apps.api.profiles import ProfileRoute, json_body, password_body
from apps.api.settings import Settings
from src.adapters import accounts as store
from src.adapters.database import Database
from src.adapters.google import Down, Google, Person, Refused, link, linked, owner_of, part, unlink
from src.application import accounts as auth
from src.application.accounts import AccountError
from src.application.profiles import ProfileError, invalid

PATH = "/v1/auth/google"
MINE = "/v1/me/google"
COOKIE = "tuvi_google"
# In a quarter of an hour, from everybody.
TOGETHER = 600
SECONDS = 600
# The answer of Google comes through two hops. The edge waits longer than this.
PATIENCE = 8


def router(settings: Settings, google: Google) -> APIRouter:
    routes = APIRouter(route_class=ProfileRoute)

    def database(request: Request) -> Database:
        if not accounts.allowed(request, settings) or request.query_params:
            raise ProfileError(403, "FORBIDDEN")
        db: Database = request.app.state.health.db
        return db

    @routes.get(PATH, operation_id="googleReady")
    async def ready(request: Request) -> JSONResponse:
        """Where there is no Google this is 404, and the page shows no button."""
        database(request)
        return JSONResponse({"ready": True})

    @routes.post(PATH, operation_id="startGoogle")
    async def start(request: Request) -> JSONResponse:
        database(request)
        await json_body(request, set())
        ticket = secrets.token_hex(32)
        response = JSONResponse({"url": google.address(ticket)})
        response.set_cookie(
            COOKIE,
            ticket,
            max_age=SECONDS,
            path=PATH,
            secure=True,
            httponly=True,
            samesite="strict",
        )
        return response

    @routes.post(PATH + "/finish", operation_id="finishGoogle")
    async def finish(request: Request) -> JSONResponse:
        """With a password it links Google to the account that is signed in. Without one it signs in."""
        db = database(request)
        data = await json_body(request, {"code", "state"}, {"password"})
        code, state, password = data["code"], data["state"], data.get("password")
        if not isinstance(code, str) or not re.fullmatch("[!-~]{1,1000}", code):
            raise invalid()
        if password is not None and not isinstance(password, str):
            raise invalid()
        ticket = request.cookies.get(COOKIE, "")
        # Only the browser that began may finish, or a stranger could sign somebody in as himself.
        if (
            not re.fullmatch("[a-f0-9]{64}", ticket)
            or not isinstance(state, str)
            or not compare_digest(part("state", ticket).encode(), state.encode())
        ):
            raise AccountError(422, "GOOGLE_EXPIRED")
        prior = accounts.cookie(request)
        async with asyncio.timeout(settings.timeout), db.sessions.begin() as session:
            # Each of these asks Google something. The edge holds one address to a small part of this.
            if not await store.attempt(session, "google", "", TOGETHER):
                raise AccountError(429, "RATE_LIMITED")
            owner = await store.session_account(session, prior) if prior else None
            if password is not None:
                if owner is None:
                    raise AccountError(401, "UNAUTHENTICATED")
                right = await accounts.verify_account_password(session, owner, password)
            elif owner is not None:
                raise AccountError(409, "GOOGLE_SIGNED_IN")
        # The attempt is counted first, and the code of Google is still unused.
        if password is not None and not right:
            raise AccountError(403, "REAUTH_FAILED")
        try:
            async with asyncio.timeout(PATIENCE):
                person = await asyncio.to_thread(google.person, code, ticket)
        except Refused:
            raise AccountError(422, "GOOGLE_EXPIRED") from None
        except Down, TimeoutError:
            raise AccountError(503, "GOOGLE_UNAVAILABLE") from None
        if owner is None:
            response = await _enter(db, settings, person)
        else:
            async with asyncio.timeout(settings.timeout), db.sessions.begin() as session:
                # The session may have ended while Google was asked.
                if await accounts.require_account(session, request) != owner:
                    raise AccountError(401, "UNAUTHENTICATED")
                if not await link(session, owner, person.sub):
                    raise AccountError(409, "GOOGLE_TAKEN")
                account = await store.find(session, ident=owner)
                assert account is not None
            response = JSONResponse(account.public())
        response.delete_cookie(COOKIE, path=PATH, secure=True, httponly=True, samesite="strict")
        return response

    @routes.get(MINE, operation_id="readGoogleLink")
    async def mine(request: Request) -> JSONResponse:
        db = database(request)
        async with asyncio.timeout(settings.timeout), db.sessions.begin() as session:
            owner = await accounts.require_account(session, request)
            return JSONResponse({"linked": await linked(session, owner)})

    @routes.delete(MINE, operation_id="removeGoogleLink")
    async def remove(request: Request) -> JSONResponse:
        """Needs the password, so whoever does this can still come in afterwards."""
        db = database(request)
        password = await password_body(request)
        async with asyncio.timeout(settings.timeout), db.sessions.begin() as session:
            owner = await accounts.require_account(session, request)
            right = await accounts.verify_account_password(session, owner, password)
            if right:
                await unlink(session, owner)
        if not right:
            raise AccountError(403, "REAUTH_FAILED")
        return JSONResponse({"linked": False})

    return routes


async def _enter(db: Database, settings: Settings, person: Person) -> JSONResponse:
    # Nobody knows this password. The way to one of their own is the letter for a forgotten one.
    record = await auth.new_password(secrets.token_hex(32))
    async with asyncio.timeout(settings.timeout), db.sessions.begin() as session:
        ident = await owner_of(session, person.sub)
        if ident is None:
            try:
                address = auth.email(person.email)
            except ValueError:
                raise AccountError(422, "GOOGLE_EMAIL") from None
            if not person.verified:
                raise AccountError(422, "GOOGLE_EMAIL")
            there = await store.find(session, email=address, lock=True)
            if there is None:
                await store.create(session, address, record)
            elif there.verified:
                raise AccountError(409, "GOOGLE_EMAIL_KNOWN")
            else:
                # Nobody has shown that this address is theirs, and Google now has. Nothing is kept there.
                await store.reset(session, there.id, record)
            made = await store.find(session, email=address, lock=True)
            # Two at once: the other one made it, and only its password tells whose it is.
            if made is None or made.password != record:
                raise AccountError(409, "GOOGLE_EMAIL_KNOWN")
            ident = made.id
            await store.verify(session, ident)
            if not await link(session, ident, person.sub):
                raise AccountError(409, "GOOGLE_TAKEN")
        account = await store.find(session, ident=ident, lock=True)
        if account is None or not account.verified:
            raise AccountError(401, "INVALID_CREDENTIALS")
        try:
            auth.email(account.email)
        except ValueError:
            # Linked before, and not on the list of those who may come in any more.
            raise AccountError(422, "GOOGLE_EMAIL") from None
        token = await store.issue_session(session, account.id)
    return accounts.signed_in(account, token)
