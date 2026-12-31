"""S07 staff routes of the knowledge library: read what was imported, publish, roll back, revoke."""

import re
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from apps.api.admin import ADMIN, Area, fields, whole, words
from apps.api.profiles import object_id
from apps.api.settings import Settings
from src.adapters import knowledge
from src.application.staff import reason
from src.domain.knowledge.pack import KINDS, PALACES

KNOWLEDGE = ADMIN + "/knowledge"
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{2,59}")
_REVISIONS = 1, 2**31 - 1


def _version(value: object) -> str:
    if not _VERSION.fullmatch(words(value)):
        raise ValueError("Invalid version")
    return str(value)


def _packs(value: object) -> list[UUID]:
    if type(value) is not list or not 1 <= len(value) <= 20:
        raise ValueError("Expected packs")
    packs = [object_id(words(item)) for item in value]
    if len(set(packs)) != len(packs):
        raise ValueError("Repeated pack")
    return packs


def _filters(request: Request) -> tuple[str | None, str | None, int]:
    query = dict(request.query_params)
    if len(query) != len(request.query_params.multi_items()) or not query.keys() <= {
        "scope",
        "kind",
        "after",
    }:
        raise ValueError("Unexpected query")
    scope, kind, after = query.get("scope"), query.get("kind"), query.get("after")
    if scope not in (None, *PALACES) or kind not in (None, *KINDS, "cach_ly"):
        raise ValueError("Unknown filter")
    if after is not None and not re.fullmatch("[0-9]{1,6}", after):
        raise ValueError("Invalid page")
    return scope, kind, -1 if after is None else int(after)


def router(settings: Settings) -> APIRouter:
    area = Area(settings)
    routes, member, record = area.routes(), area.member, area.record

    @routes.get(KNOWLEDGE, operation_id="readKnowledge")
    async def read(request: Request) -> JSONResponse:
        async with member(request, "knowledge:read") as (db, _):
            return JSONResponse(await knowledge.board(db))

    @routes.get(KNOWLEDGE + "/packs/{id}", operation_id="readKnowledgePack")
    async def read_pack(request: Request, id: str) -> JSONResponse:
        ident, (scope, kind, after) = object_id(id), _filters(request)
        async with member(request, "knowledge:read") as (db, _):
            return JSONResponse(await knowledge.pack(db, ident, scope, kind, after))

    @routes.post(KNOWLEDGE + "/releases", operation_id="publishKnowledge")
    async def publish(request: Request) -> JSONResponse:
        data = await fields(request, {"version", "packs", "revision", "reason"})
        version, packs = _version(data["version"]), _packs(data["packs"])
        revision, why = whole(data["revision"], *_REVISIONS), reason(data["reason"])
        async with member(request, "knowledge:publish") as (db, person):
            await knowledge.publish(db, version, packs, why, author=person.id, revision=revision)
            target = f"{version} {len(packs)} gói"
            await record(db, request, person, "knowledge.publish", target, why)
            return JSONResponse(await knowledge.board(db), 201)

    @routes.post(KNOWLEDGE + "/rollback", operation_id="rollbackKnowledge")
    async def rollback(request: Request) -> JSONResponse:
        data = await fields(request, {"version", "revision", "reason"})
        version = None if data["version"] is None else _version(data["version"])
        revision, why = whole(data["revision"], *_REVISIONS), reason(data["reason"])
        async with member(request, "knowledge:publish") as (db, person):
            await knowledge.roll_back(db, version, revision=revision)
            await record(db, request, person, "knowledge.rollback", version or "none", why)
            return JSONResponse(await knowledge.board(db))

    @routes.put(KNOWLEDGE + "/sources/{id}", operation_id="setKnowledgeSource")
    async def set_source(request: Request, id: str) -> JSONResponse:
        data = await fields(request, {"revoked", "revision", "reason"})
        if not re.fullmatch("[a-z0-9-]{2,40}", id) or type(data["revoked"]) is not bool:
            raise ValueError("Invalid source")
        revision, why = whole(data["revision"], *_REVISIONS), reason(data["reason"])
        async with member(request, "knowledge:publish") as (db, person):
            await knowledge.revoke(db, id, data["revoked"], why, revision=revision)
            action = "knowledge.revoke" if data["revoked"] else "knowledge.restore"
            await record(db, request, person, action, id, why)
            return JSONResponse(await knowledge.board(db))

    return routes
