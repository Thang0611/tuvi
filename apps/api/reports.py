"""S10 routes of PDF reports. The API freezes, shows and hands over. Workers write and build."""

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text

from apps.api.profiles import PROFILES, Owner, ProfileRoute, chart_of, json_body, object_id
from apps.api.readings import consent, counted, evidence
from apps.api.settings import Settings
from src.adapters import releases
from src.adapters.knowledge import Shelf
from src.adapters.profiles import Profiles
from src.adapters.readings import Readings
from src.adapters.reports import Reports
from src.adapters.sepay import VIETNAM
from src.adapters.shop import Shop
from src.adapters.writers import available
from src.application.chart_map import chart_map
from src.application.profiles import invalid
from src.application.reading import LOCK, ReadingError, reading_key
from src.application.report import (
    TEMPLATE,
    ReportError,
    content,
    contents,
    filename,
    mail_key,
    report_key,
    year_asked,
)
from src.application.report_bat_tu import four_pillars
from src.application.report_templates import OFFERED, TEMPLATES, input_schema
from src.application.shop import shop_key
from src.domain.lunar import MAX_YEAR, MIN_YEAR
from src.domain.periods import for_year
from src.domain.rulesets import BUILTIN
from src.domain.tuvi_engine import MAX_AGE

REPORTS = "/v1/reports"
CATALOGUE = "/v1/report-templates"
# Everything a whole chart rests on is put together for one request.
SECONDS = 10


def span(chart: Mapping[str, Any]) -> tuple[int, int]:
    """The years a chart can be looked at for."""
    born = chart["basis"]["lunar_year"]
    return max(born, MIN_YEAR), min(born + MAX_AGE - 1, MAX_YEAR)


def router(settings: Settings, profile_key: str, shelf: Shelf) -> APIRouter:
    owner = Owner(settings, profile_key)
    routes, store = owner.routes(), owner.store
    key, readings_key, sold = (make(profile_key) for make in (report_key, reading_key, shop_key))
    mail = mail_key(profile_key) if settings.mail_enabled else None
    models = available(settings.environment, settings.writer_enabled)

    def reports(profiles: Profiles) -> Reports:
        return Reports(profiles.session, profiles.owner, key, mail)

    async def packs(
        profiles: Profiles, chart: Mapping[str, Any], sections: Iterable[str], profile: UUID
    ) -> dict[str, dict[str, Any]]:
        """What has to be written still, each with what it will rest on."""
        there = await Readings(profiles.session, readings_key, models).latest(profile)
        return {
            one: await evidence(profiles.session, shelf, chart, one)
            for one in sections
            if one not in there
        }

    async def written(
        profiles: Profiles,
        report: UUID,
        profile: UUID,
        sections: Iterable[str],
        asked: Mapping[str, Mapping[str, Any]],
    ) -> None:
        """Names an article for every section: the one that is there, the one on its way, or a new
        one. Needs the lock of readings."""
        readings = Readings(profiles.session, readings_key, models)
        there, parts = await readings.latest(profile), {}
        # A chart bought whole stays so while nothing is sold.
        shop = Shop(profiles.session, sold)
        for one in sections:
            if one in there:
                parts[one] = there[one][0]
            elif one in asked:
                parts[one] = await readings.ask(
                    profiles.owner, profile, uuid4(), asked[one], shop, batch=True
                )
            else:
                # It was there a moment ago. Whoever asks again gets it right.
                raise ReportError("REPORT_NOT_READY")
        await reports(profiles).link(report, parts)

    @routes.get(PROFILES + "/{id}/reports", operation_id="listProfileReports")
    async def listed(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            chart, db = chart_of(request, await profiles.read(ident)), profiles.session
            readings, agreed = Readings(db, readings_key, models), await consent(profiles)
            there = {one for one, (_, ready) in (await readings.latest(ident)).items() if ready}
            opened = await Shop(db, sold).opened(ident)
            sections = contents(await counted(db, shelf, chart), opened, there)
            first, last = span(chart)
            return JSONResponse(
                {
                    "available": await reports(profiles).whole(ident, sections),
                    "consent": agreed,
                    "state": await readings.state(await readings.settings()),
                    "years": {
                        "first": first,
                        "last": last,
                        "default": min(max(datetime.now(VIETNAM).year, first), last),
                    },
                    "sections": [{**one, "written": one["id"] in there} for one in sections],
                    "items": await reports(profiles).listed(ident) if agreed else [],
                }
            )

    @routes.post(REPORTS, operation_id="createReport")
    async def create(request: Request) -> JSONResponse:
        data = await json_body(request, {"profile_id", "year"}, ("template",))
        profile, year = object_id(data["profile_id"]), year_asked(data["year"])
        template = data.get("template", TEMPLATE)
        if year is None or not isinstance(template, str) or template not in OFFERED:
            raise invalid()
        async with store(request, SECONDS) as profiles:
            values, db = await profiles.read(profile), profiles.session
            chart = chart_of(request, values)
            if not await consent(profiles):
                raise ReportError("CONSENT_REQUIRED")
            readings = Readings(db, readings_key, models)
            there = {one for one, (_, ready) in (await readings.latest(profile)).items() if ready}
            sections = contents(
                await counted(db, shelf, chart), await Shop(db, sold).opened(profile), there
            )
            if not await reports(profiles).whole(profile, sections):
                raise ReportError("PAYMENT_REQUIRED")
            first, last = span(chart)
            if not first <= year <= last:
                raise ReportError("YEAR_OUT_OF_RANGE")
            ruleset = await releases.load(db, chart["rules_version"]) or BUILTIN
            # The engine knows its snapshots without the ID they were stored under.
            facts = {name: value for name, value in chart.items() if name != "chart_version_id"}
            period = for_year(facts, year, ruleset)
            # Before anything is asked of the AI: a birth too rough for its pillars is refused.
            systems = TEMPLATES[template].systems
            bat_tu = four_pillars(chart["birth"]["input"], year) if "bat_tu" in systems else None
            served = await shelf.serving(db)
            whole = content(
                values.values,
                period,
                # The words of the books are not printed, so they are not kept either.
                {"knowledge_version": served and served.version, "sources": [], "sections": []},
                sections,
                datetime.now(VIETNAM).date(),
                template,
                bat_tu,
                chart_map(chart),
            )
            if not whole.articles():
                raise ReadingError(409, "NOT_ENOUGH_EVIDENCE")
            asked, mark = await packs(profiles, chart, whole.articles(), profile), whole.mark(key)
            await db.execute(text(LOCK))
            desk = reports(profiles)
            ident = await desk.same(profile, mark)
            new = ident is None
            if ident is None:
                ident = await desk.begin(profile, year, whole, mark)
                await written(profiles, ident, profile, whole.articles(), asked)
            elif await desk.stopped(ident):
                await written(profiles, ident, profile, whole.articles(), asked)
                await desk.go_on(ident)
            # Something may have gone back since it was looked up. From here on that has to wait.
            if refused := await desk.refused(ident):
                raise ReportError(refused)
            return JSONResponse(await desk.read(ident), 202 if new else 200)

    @routes.get(REPORTS + "/{id}", operation_id="readReport")
    async def read(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            return JSONResponse(await reports(profiles).read(ident))

    @routes.post(REPORTS + "/{id}/resume", operation_id="resumeReport")
    async def resume(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        await json_body(request, set())
        async with store(request, SECONDS) as profiles:
            desk = reports(profiles)
            if found := await desk.stopped(ident):
                profile, whole = found
                try:
                    asked = await packs(profiles, whole.chart, whole.articles(), profile)
                except ReadingError:
                    # The books in use no longer say enough for a section that was frozen.
                    raise ReportError("REPORT_GONE") from None
                await profiles.session.execute(text(LOCK))
                # Another window may have been faster, or a part went back.
                if await desk.stopped(ident):
                    await written(profiles, ident, profile, whole.articles(), asked)
                    await desk.go_on(ident)
            return JSONResponse(await desk.read(ident))

    @routes.post(REPORTS + "/{id}/mail", operation_id="resendReportMail")
    async def resend(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        await json_body(request, set())
        async with store(request) as profiles:
            await profiles.session.execute(text(LOCK))
            await reports(profiles).resend(ident)
            return JSONResponse(await reports(profiles).read(ident))

    @routes.get(REPORTS + "/{id}/download", operation_id="downloadReport")
    async def download(request: Request, id: str) -> Response:
        ident = object_id(id)
        async with store(request, SECONDS) as profiles:
            file = await reports(profiles).file(ident)
        # Only now: a file that was found broken is noted, and an error would undo that.
        if file is None:
            raise ReportError("REPORT_NOT_READY")
        return Response(
            file.data,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename(file.code)}"',
                "X-Content-Type-Options": "nosniff",
                # It is somebody's life in print. Nothing on the way keeps it.
                "Cache-Control": "no-store",
            },
        )

    # --- Without an account

    async def bare(request: Request) -> None:
        if request.query_params:
            raise invalid()

    public = APIRouter(route_class=ProfileRoute, dependencies=[Depends(bare)])

    @public.get(CATALOGUE, operation_id="listReportTemplates")
    async def templates() -> JSONResponse:
        return JSONResponse(
            {
                "templates": [
                    {
                        "id": one.id,
                        "version": one.version,
                        "name": one.name,
                        "summary": one.summary,
                        "contents": list(one.contents),
                        "charts": one.charts,
                        "systems": list(one.systems),
                        "conditions": one.conditions,
                        "input": input_schema(one),
                    }
                    for one in map(TEMPLATES.__getitem__, OFFERED)
                ]
            }
        )

    whole = APIRouter()
    whole.include_router(routes)
    whole.include_router(public)
    return whole
