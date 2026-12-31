"""Readings in PostgreSQL as the API sees them: asking for one, reading it, and the AI settings.

The API may queue a reading and show one. Putting an article into it is the worker's right alone.
"""

import json
from collections.abc import Mapping, Sequence
from datetime import timedelta
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.adapters.releases import utc
from src.adapters.writers import Call, Model, pairs, worst_reading
from src.application.reading import (
    ACTIVE,
    LOCK,
    PROMPTS,
    ReadingError,
    evidence_view,
    fingerprint,
    message,
    reader_article,
    sealed,
    units_of,
)
from src.application.rereading import READER, faults
from src.domain.knowledge.verify import SHAPE, Problem, verify

# Checking and waiting for another attempt are the worker's business.
_PUBLIC = {"validating": "running", "retry_wait": "queued"}
_SUMMARY = "id, profile_id, palace, state, reason, created_at, finished_at"
_WHOLE = f"""
    {_SUMMARY}, model, reader, simulated, prompt, knowledge_version,
    tuvi.profile_decrypt(encrypted_pack,:key) AS pack,
    tuvi.profile_decrypt(encrypted_article,:key) AS article,
    tuvi.profile_decrypt(encrypted_draft,:key) AS draft,
    tuvi.profile_decrypt(encrypted_review,:key) AS review
"""
_MONTH = """
    date_trunc('month', now() AT TIME ZONE 'Asia/Ho_Chi_Minh') AT TIME ZONE 'Asia/Ho_Chi_Minh'
"""
_CENT = 10_000


def _summary(row: Row[Any]) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "palace": row.palace,
        "state": _PUBLIC.get(row.state, row.state),
        "reason": row.reason,
        "created_at": utc(row.created_at),
        "finished_at": utc(row.finished_at),
    }


class Readings:
    def __init__(self, db: AsyncSession, key: str, models: Mapping[str, Model]) -> None:
        self.db = db
        self.key = key
        self.models = models

    async def settings(self) -> Row[Any]:
        return (await self.db.execute(text("SELECT * FROM tuvi.ai_settings"))).one()

    # --- Customers

    def _ready(self, config: Row[Any]) -> bool:
        """A setting may name a model or a prompt this build does not have."""
        known = pairs(self.models.get(config.model), self.models.get(config.reader))
        return bool(config.reading_enabled) and known and config.prompt in PROMPTS

    async def state(self, config: Row[Any]) -> str:
        if not self._ready(config):
            return "off"
        smallest = Call(PROMPTS[config.prompt], "", config.max_tokens, 0, SHAPE)
        whole = worst_reading(self.models[config.model], self.models[config.reader], smallest)
        return "on" if await self._fits(config, whole) else "budget"

    async def _fits(self, config: Row[Any], cost: int) -> bool:
        committed = await self.db.scalar(text("SELECT tuvi.ai_committed()"))
        assert committed is not None
        return bool(committed + cost <= config.monthly_budget_cents * _CENT)

    async def turns(self, owner: UUID, per_day: int) -> dict[str, Any]:
        """A turn is a reading of the last day that was delivered or still may be."""
        taken = (
            await self.db.scalars(
                text("""
                    SELECT created_at FROM tuvi.readings
                    WHERE owner_id=:owner AND profile_id IS NOT NULL
                        AND created_at>clock_timestamp()-interval '24 hours'
                        AND state NOT IN ('needs_review','canceled')
                    ORDER BY created_at
                """),
                {"owner": owner},
            )
        ).all()
        left = max(per_day - len(taken), 0)
        # When enough of them are a day old for one to be free again.
        frees = None if left or not per_day else taken[len(taken) - per_day] + timedelta(days=1)
        return {"per_day": per_day, "left": left, "next_at": utc(frees)}

    async def listed(self, profile: UUID) -> list[dict[str, Any]]:
        rows = await self.db.execute(
            text(f"""
                SELECT {_SUMMARY} FROM tuvi.readings WHERE profile_id=:profile
                ORDER BY created_at DESC, id LIMIT 50
            """),
            {"profile": profile},
        )
        return [_summary(row) for row in rows]

    async def count(self, profile: UUID) -> int:
        found = await self.db.scalar(
            text("SELECT count(*) FROM tuvi.readings WHERE profile_id=:profile"),
            {"profile": profile},
        )
        return int(found or 0)

    async def read(self, owner: UUID, ident: UUID) -> dict[str, Any]:
        rows = (
            await self.db.execute(
                text(f"""
                    SELECT {_WHOLE} FROM tuvi.readings r WHERE id=:id AND owner_id=:owner
                        AND EXISTS (SELECT FROM tuvi.profiles p
                            WHERE p.id=r.profile_id AND p.deleted_at IS NULL)
                """),
                {"id": ident, "owner": owner, "key": self.key},
            )
        ).all()
        if not rows:
            raise ReadingError(404, "NOT_FOUND")
        return (await self._shown(rows))[0]

    async def exported(self, profile: UUID) -> list[dict[str, Any]]:
        rows = await self.db.execute(
            text(f"""
                SELECT {_WHOLE} FROM tuvi.readings WHERE profile_id=:profile
                ORDER BY created_at, id
            """),
            {"profile": profile, "key": self.key},
        )
        return await self._shown(rows.all())

    async def _withdrawn(self, packs: Sequence[Mapping[str, Any]]) -> set[str]:
        units = {unit for pack in packs for unit in units_of(pack)}
        found = await self.db.scalars(
            text("SELECT tuvi.kb_withdrawn(cast(:units AS text[]))"), {"units": sorted(units)}
        )
        return set(found.all())

    async def _shown(self, rows: Sequence[Row[Any]]) -> list[dict[str, Any]]:
        """Readings as their owner sees them now, without what was withdrawn since."""
        packs = [json.loads(row.pack) for row in rows]
        gone = await self._withdrawn(packs)
        return [
            _summary(row)
            | {
                "profile_id": str(row.profile_id),
                "palace_name": pack["palace"]["name"],
                "simulated": row.simulated,
                "model": row.model,
                "reader": row.reader,
                "prompt": row.prompt,
                "knowledge_version": row.knowledge_version,
                "rules_version": pack["rules_version"],
                "chart_version_id": pack["chart_version_id"],
                "sources": pack["sources"],
                "evidence": evidence_view(pack, gone),
                "article": _article(row, pack, gone),
            }
            for row, pack in zip(rows, packs, strict=True)
        ]

    async def known(
        self, owner: UUID, request_key: UUID, profile: UUID, palace: str
    ) -> UUID | None:
        """What this key was used for. Another question needs another key."""
        row = (
            await self.db.execute(
                text("""
                    SELECT id, profile_id, palace FROM tuvi.readings
                    WHERE owner_id=:owner AND request_key=:request_key
                """),
                {"owner": owner, "request_key": request_key},
            )
        ).one_or_none()
        if row is None:
            return None
        if (row.profile_id, row.palace) != (profile, palace):
            raise ReadingError(409, "IDEMPOTENCY_CONFLICT")
        found: UUID = row.id
        return found

    async def ask(
        self, owner: UUID, profile: UUID, request_key: UUID, pack: Mapping[str, Any]
    ) -> UUID:
        """The reading that answers this request: one that is there already, or a new job."""
        await self.db.execute(text(LOCK))
        config, palace = await self.settings(), pack["palace"]["id"]
        mark = self._mark(pack, config.model, config.reader, config.prompt)
        existing = await self.known(owner, request_key, profile, palace) or await self.db.scalar(
            text(f"""
                SELECT id FROM tuvi.readings WHERE profile_id=:profile AND palace=:palace
                    AND (state IN {ACTIVE} OR (state='ready' AND fingerprint=:mark))
                ORDER BY created_at DESC LIMIT 1
            """),
            {"profile": profile, "palace": palace, "mark": mark},
        )
        existing = existing or await self._given_up(profile, palace, mark)
        if existing is not None:
            return existing
        if not self._ready(config):
            raise ReadingError(503, "AI_OFF")
        if not (await self.turns(owner, config.daily_turns))["left"]:
            raise ReadingError(429, "NO_TURNS_LEFT")
        chosen = config.model, config.reader, config.prompt
        return await self._queue(owner, profile, request_key, pack, config, *chosen)

    def _mark(self, pack: Mapping[str, Any], model: str, reader: str, prompt: str) -> str:
        return fingerprint(pack, (model, prompt, reader, READER), self.key)

    async def _given_up(self, profile: UUID, palace: str, mark: str) -> UUID | None:
        """The last of two articles that failed today on the same evidence.

        A failed article costs its reader nothing, so asking again and again would spend only our
        money. A silent provider is no fault of the evidence and does not count.
        """
        failed = (
            await self.db.scalars(
                text("""
                    SELECT id FROM tuvi.readings WHERE profile_id=:profile AND palace=:palace
                        AND fingerprint=:mark AND state='needs_review' AND reason<>'unavailable'
                        AND created_at>clock_timestamp()-interval '24 hours'
                    ORDER BY created_at DESC LIMIT 2
                """),
                {"profile": profile, "palace": palace, "mark": mark},
            )
        ).all()
        return failed[0] if len(failed) == 2 else None

    async def _queue(
        self,
        owner: UUID,
        profile: UUID | None,
        request_key: UUID,
        pack: Mapping[str, Any],
        config: Row[Any],
        model: str,
        reader: str,
        prompt: str,
    ) -> UUID:
        asked = Call(PROMPTS[prompt], message(pack), config.max_tokens, 0, SHAPE)
        whole = worst_reading(self.models[model], self.models[reader], asked)
        if not await self._fits(config, whole):
            raise ReadingError(503, "AI_BUDGET_REACHED")
        ident: UUID | None = await self.db.scalar(
            text("""
                INSERT INTO tuvi.readings(owner_id,profile_id,request_key,palace,fingerprint,
                    knowledge_version,model,reader,simulated,prompt,max_tokens,timeout_seconds,
                    encrypted_pack,reserved)
                VALUES (:owner,:profile,:request_key,:palace,:mark,:version,:model,:reader,
                    :simulated,:prompt,:max_tokens,:timeout,tuvi.profile_encrypt(:pack,:key),:reserved)
                RETURNING id
            """),
            {
                "owner": owner,
                "profile": profile,
                "request_key": request_key,
                "palace": pack["palace"]["id"],
                "mark": self._mark(pack, model, reader, prompt),
                "version": pack["knowledge_version"],
                "model": model,
                "reader": reader,
                "simulated": self.models[model].simulated,
                "prompt": prompt,
                "max_tokens": config.max_tokens,
                "timeout": config.timeout_seconds,
                "pack": sealed(pack),
                "key": self.key,
                "reserved": whole,
            },
        )
        assert ident is not None
        return ident

    # --- Staff

    async def change(self, values: Mapping[str, Any], revision: int) -> None:
        await self.db.execute(text(LOCK))
        done = await self.db.scalar(
            text("""
                UPDATE tuvi.ai_settings SET reading_enabled=:enabled, model=:model, reader=:reader,
                    prompt=:prompt, max_tokens=:max_tokens, timeout_seconds=:timeout_seconds,
                    monthly_budget_cents=:monthly_budget_cents, daily_turns=:daily_turns,
                    revision=revision+1, changed_at=clock_timestamp()
                WHERE revision=:revision RETURNING revision
            """),
            {**values, "revision": revision},
        )
        if done is None:
            raise ReadingError(409, "SETTINGS_CHANGED")
        # Off means off now: what waits ends here, whether or not a worker is there to end it.
        await self.db.execute(text("SELECT tuvi.end_waiting_readings()"))

    async def trial(
        self,
        person: UUID,
        request_key: UUID,
        pack: Mapping[str, Any],
        model: str,
        reader: str,
        prompt: str,
    ) -> None:
        """Runs with the switch off as well, on a made-up chart, and counts against the budget."""
        await self.db.execute(text(LOCK))
        busy = await self.db.scalar(
            text(f"""
                SELECT count(*) FROM tuvi.readings
                WHERE owner_id=:person AND profile_id IS NULL AND state IN {ACTIVE}
            """),
            {"person": person},
        )
        if busy:
            raise ReadingError(409, "TRIAL_RUNNING")
        config = await self.settings()
        await self._queue(person, None, request_key, pack, config, model, reader, prompt)

    async def board(self) -> dict[str, Any]:
        config = await self.settings()
        money = (
            await self.db.execute(
                text(f"""
                    SELECT count(*) AS calls, coalesce(sum(cost),0)::bigint AS spent,
                        (SELECT coalesce(sum(reserved),0)::bigint FROM tuvi.readings
                            WHERE state IN {ACTIVE}) AS reserved
                    FROM tuvi.llm_calls WHERE at>={_MONTH}
                """)
            )
        ).one()
        queue = (
            await self.db.execute(
                text(f"""
                    SELECT count(*) FILTER (WHERE state IN ('queued','retry_wait')) AS waiting,
                        count(*) FILTER (WHERE state IN ('running','validating')) AS running,
                        floor(extract(epoch FROM clock_timestamp()-min(created_at)))::integer
                            AS oldest
                    FROM tuvi.readings WHERE state IN {ACTIVE}
                """)
            )
        ).one()
        return {
            "state": await self.state(config),
            "settings": {
                "enabled": config.reading_enabled,
                "model": config.model,
                "reader": config.reader,
                "prompt": config.prompt,
                "max_tokens": config.max_tokens,
                "timeout_seconds": config.timeout_seconds,
                "monthly_budget_cents": config.monthly_budget_cents,
                "daily_turns": config.daily_turns,
                "revision": config.revision,
                "changed_at": utc(config.changed_at),
            },
            "models": [
                {
                    "id": model.id,
                    "name": model.name,
                    "simulated": model.simulated,
                    "input_cents": model.input_cents,
                    "output_cents": model.output_cents,
                }
                for model in self.models.values()
            ],
            "prompts": list(PROMPTS),
            "month": {
                "spent_micro": money.spent,
                "reserved_micro": money.reserved,
                "calls": money.calls,
            },
            "queue": {
                "waiting": queue.waiting,
                "running": queue.running,
                "oldest_seconds": queue.oldest,
            },
            "week": await self._week(),
            "trials": await self._trials(),
        }

    async def _week(self) -> dict[str, Any]:
        recent = """
            FROM tuvi.readings WHERE profile_id IS NOT NULL
                AND finished_at>clock_timestamp()-interval '7 days'
        """
        row = (
            await self.db.execute(
                text(f"""
                    SELECT count(*) FILTER (WHERE state='ready') AS ready,
                        count(*) FILTER (WHERE state='ready' AND answers=2) AS repaired,
                        count(*) FILTER (WHERE state='needs_review') AS needs_review,
                        count(*) FILTER (WHERE state='canceled') AS canceled,
                        round((percentile_cont(0.5) WITHIN GROUP (
                            ORDER BY extract(epoch FROM finished_at-created_at))
                            FILTER (WHERE state='ready'))::numeric, 1)::float AS median
                    {recent}
                """)
            )
        ).one()
        reasons = await self.db.execute(
            text(f"""
                SELECT reason AS code, count(*) AS n {recent} AND reason IS NOT NULL
                GROUP BY reason ORDER BY n DESC, code
            """)
        )
        problems = await self.db.execute(
            text(f"""
                SELECT code, count(*) AS n FROM (SELECT unnest(problems) AS code {recent}) found
                GROUP BY code ORDER BY n DESC, code
            """)
        )
        return {
            "ready": row.ready,
            "repaired": row.repaired,
            "needs_review": row.needs_review,
            "canceled": row.canceled,
            "median_seconds": row.median,
            "reasons": [{"code": item.code, "count": item.n} for item in reasons],
            "problems": [{"code": item.code, "count": item.n} for item in problems],
        }

    async def _trials(self) -> list[dict[str, Any]]:
        rows = (
            await self.db.execute(
                text(f"""
                    SELECT {_WHOLE}, c.* FROM tuvi.readings r CROSS JOIN LATERAL (
                        SELECT count(*) AS calls, coalesce(sum(input_tokens),0) AS input_tokens,
                            coalesce(sum(output_tokens),0) AS output_tokens,
                            coalesce(sum(cost),0)::bigint AS cost, coalesce(sum(ms),0) AS ms
                        FROM tuvi.llm_calls WHERE reading_id=r.id) c
                    WHERE profile_id IS NULL ORDER BY created_at DESC, id LIMIT 5
                """),
                {"key": self.key},
            )
        ).all()
        packs = [json.loads(row.pack) for row in rows]
        gone = await self._withdrawn(packs)
        return [
            _summary(row)
            | {
                "sample": pack["sample"],
                "palace_name": pack["palace"]["name"],
                "model": row.model,
                "reader": row.reader,
                "prompt": row.prompt,
                "calls": row.calls,
                "input_tokens": row.input_tokens,
                "output_tokens": row.output_tokens,
                "cost_micro": row.cost,
                "milliseconds": row.ms,
                "problems": [
                    {"code": item.code, "at": item.at, "detail": item.detail}
                    for item in _found(row)
                ],
                "draft": row.draft,
                "evidence": evidence_view(pack, gone),
                "article": _article(row, pack, gone),
            }
            for row, pack in zip(rows, packs, strict=True)
        ]


def _found(row: Row[Any]) -> tuple[Problem, ...]:
    """Nothing about a draft in the shape of a prompt that is gone: the check knows another one."""
    if row.draft is None or row.prompt not in PROMPTS:
        return ()
    return _problems(row.draft, row.pack, row.review)


@lru_cache(maxsize=16)
def _problems(draft: str, pack: str, review: str | None) -> tuple[Problem, ...]:
    """The check gives the same answer every time, so its findings are not stored. A board that is
    open asks every few seconds, though, and a long draft takes a while."""
    verdict = verify(draft, json.loads(pack))
    if verdict.article is None or review is None:
        return verdict.problems
    return faults(review, len(verdict.article["claims"])) or ()


def _article(row: Row[Any], pack: Mapping[str, Any], gone: set[str]) -> dict[str, Any] | None:
    return None if row.article is None else reader_article(pack, json.loads(row.article), gone)
