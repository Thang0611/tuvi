"""PostgreSQL transactions for S05 profiles. Call with an authenticated DB session."""

import json
from collections.abc import Collection
from dataclasses import replace
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.adapters import releases
from src.application import charts
from src.application.profiles import NOTICES, Profile, ProfileError
from src.domain.calendar import CALENDAR_VERSION

PROFILE_COLUMNS = """id, created_at, pinned_at IS NOT NULL AS pinned,
    tuvi.profile_decrypt(encrypted_data,:key) AS data"""


def _profile(row: Row[Any]) -> Profile:
    return Profile(row.id, row.created_at, json.loads(row.data), row.pinned)


class Profiles:
    def __init__(self, session: AsyncSession, owner: UUID, key: str) -> None:
        self.session = session
        self.owner = owner
        self.params = {"owner": owner, "key": key}

    async def _lock_choices(self) -> None:
        # Order a consent change and a claim even when they arrive from different login sessions.
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(cast(:owner AS text), 71005))"),
            {"owner": self.params["owner"]},
        )

    async def choices(self) -> dict[str, Any]:
        changes = await self.session.execute(
            text("""
                SELECT DISTINCT ON (purpose) purpose, granted FROM tuvi.profile_consents
                JOIN unnest(cast(:purposes AS text[]), cast(:versions AS text[]))
                    AS notice(purpose,notice_version) USING (purpose,notice_version)
                WHERE owner_id=:owner ORDER BY purpose, id DESC
            """),
            {"owner": self.owner, "purposes": [*NOTICES], "versions": [*NOTICES.values()]},
        )
        current = dict.fromkeys(NOTICES, False)
        current.update({row.purpose: row.granted for row in changes})
        return {"notice_versions": dict(NOTICES), "choices": current}

    async def set_choice(self, purpose: str, granted: bool) -> dict[str, Any]:
        await self._lock_choices()
        await self.session.execute(
            text("""
                INSERT INTO tuvi.profile_consents(owner_id,purpose,notice_version,granted)
                VALUES (:owner,:purpose,:version,:granted)
            """),
            {
                "owner": self.params["owner"],
                "purpose": purpose,
                "version": NOTICES[purpose],
                "granted": granted,
            },
        )
        return await self.choices()

    async def claim(self, draft: UUID, guest_token: str, name: str, enabled: bool) -> Profile:
        await self._lock_choices()
        source = (
            await self.session.execute(
                text("SELECT * FROM tuvi.profile_claim_source(:guest,:draft)"),
                {"guest": guest_token, "draft": draft},
            )
        ).one_or_none()
        if source is None:
            raise ProfileError(404, "NOT_FOUND")

        previous = (
            await self.session.execute(
                text("SELECT profile_id FROM tuvi.profile_claims WHERE preview_id=:draft"),
                {"draft": draft},
            )
        ).one_or_none()
        if previous is not None:
            if previous.profile_id is None:
                raise ProfileError(404, "NOT_FOUND")
            return await self.read(previous.profile_id)

        choices = await self.choices()
        if not choices["choices"]["profile_storage"]:
            raise ProfileError(403, "CONSENT_REQUIRED")
        payload = json.loads(source.draft)
        version = payload["result"]["rules_version"]
        # A chart already cast may be kept after its version is withdrawn. A bare draft may not.
        served = source.facts is not None or await releases.is_served(self.session, version)
        try:
            birth = charts.confirmed_birth(payload, version, enabled, served)
        except charts.ChartError:
            raise ProfileError(422, "RULE_PENDING") from None
        facts = None
        if source.facts is not None:
            facts = {
                "chart_version_id": str(source.chart_id),
                **charts.validate_snapshot(json.loads(source.facts), version, CALENDAR_VERSION),
            }
        values = {
            "name": name,
            "birth": birth,
            "birth_date": payload["result"]["solar"],
            "chart": facts,
        }
        row = (
            await self.session.execute(
                text("""
                    INSERT INTO tuvi.profiles(owner_id,encrypted_data)
                    VALUES (:owner,tuvi.profile_encrypt(:data,:key)) RETURNING id,created_at
                """),
                {**self.params, "data": json.dumps(values, ensure_ascii=False)},
            )
        ).one()
        await self.session.execute(
            text("INSERT INTO tuvi.profile_claims(preview_id,profile_id) VALUES (:draft,:id)"),
            {"draft": draft, "id": row.id},
        )
        return Profile(row.id, row.created_at, values)

    async def list_active(self) -> list[Profile]:
        rows = await self.session.execute(
            text(
                f"SELECT {PROFILE_COLUMNS} FROM tuvi.profiles WHERE owner_id=:owner AND deleted_at IS NULL"
            ),
            self.params,
        )
        return [_profile(row) for row in rows]

    async def names(self, idents: Collection[UUID]) -> dict[UUID, str]:
        """Of those that are still there. Opening every chart of somebody takes a while."""
        rows = await self.session.execute(
            text(f"""
                SELECT {PROFILE_COLUMNS} FROM tuvi.profiles
                WHERE id=ANY(:ids) AND owner_id=:owner AND deleted_at IS NULL
            """),
            {**self.params, "ids": [*idents]},
        )
        return {one.id: one.values["name"] for one in map(_profile, rows)}

    async def read(self, ident: UUID, *, for_update: bool = False) -> Profile:
        lock = "FOR UPDATE" if for_update else "FOR SHARE"
        row = (
            await self.session.execute(
                text(f"""
                    SELECT {PROFILE_COLUMNS} FROM tuvi.profiles
                    WHERE id=:id AND owner_id=:owner AND deleted_at IS NULL {lock}
                """),
                {**self.params, "id": ident},
            )
        ).one_or_none()
        if row is None:
            raise ProfileError(404, "NOT_FOUND")
        return _profile(row)

    async def active(self, ident: UUID) -> bool:
        return (
            await self.session.scalar(
                text("""
                SELECT id FROM tuvi.profiles
                WHERE id=:id AND owner_id=:owner AND deleted_at IS NULL
            """),
                {"id": ident, "owner": self.params["owner"]},
            )
            is not None
        )

    async def exists(self, ident: UUID) -> bool:
        found = await self.session.scalar(
            text("""
                SELECT EXISTS (SELECT FROM tuvi.profiles WHERE id=:id AND owner_id=:owner)
                    OR EXISTS (SELECT FROM tuvi.profile_deletions WHERE id=:id AND owner_id=:owner)
            """),
            {"id": ident, "owner": self.owner},
        )
        return found is True

    async def receipt(self, ident: UUID) -> dict[str, str]:
        row = (
            await self.session.execute(
                text(
                    "SELECT completed_at FROM tuvi.profile_deletions WHERE id=:id AND owner_id=:owner"
                ),
                {"id": ident, "owner": self.params["owner"]},
            )
        ).one_or_none()
        if row is None:
            raise ProfileError(404, "NOT_FOUND")
        return {"id": str(ident), "status": "pending" if row.completed_at is None else "completed"}

    async def rename(self, ident: UUID, name: str) -> Profile:
        return await self._change(ident, {"name": name})

    async def _change(self, ident: UUID, new: dict[str, str]) -> Profile:
        profile = await self.read(ident, for_update=True)
        values = {**profile.values, **new}
        await self.session.execute(
            text("""
                UPDATE tuvi.profiles SET encrypted_data=tuvi.profile_encrypt(:data,:key)
                WHERE id=:id AND owner_id=:owner
            """),
            {**self.params, "id": ident, "data": json.dumps(values, ensure_ascii=False)},
        )
        return replace(profile, values=values)

    async def place(self, ident: UUID, pinned: bool, group: str) -> Profile:
        """A new pin takes the place of the old one. Nothing ever pins another chart by itself."""
        # One at a time for each owner, or two tabs would meet at the unique index.
        await self._lock_choices()
        profile = await self._change(ident, {"group": group})
        if pinned != profile.pinned:
            await self.session.execute(
                text("""
                    UPDATE tuvi.profiles SET pinned_at=NULL
                    WHERE owner_id=:owner AND pinned_at IS NOT NULL
                """),
                {"owner": self.owner},
            )
            if pinned:
                await self.session.execute(
                    text("UPDATE tuvi.profiles SET pinned_at=clock_timestamp() WHERE id=:id"),
                    {"id": ident},
                )
        return replace(profile, pinned=pinned)

    async def request_delete(self, ident: UUID) -> dict[str, str]:
        params = {"id": ident, "owner": self.params["owner"]}
        updated = await self.session.scalar(
            text("""
                UPDATE tuvi.profiles SET deleted_at=clock_timestamp()
                WHERE id=:id AND owner_id=:owner AND deleted_at IS NULL
                RETURNING id
            """),
            params,
        )
        if updated is not None:
            await self.session.execute(
                text("INSERT INTO tuvi.profile_deletions(id,owner_id) VALUES (:id,:owner)"),
                params,
            )
        return await self.receipt(ident)
