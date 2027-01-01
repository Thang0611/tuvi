"""FR-41 to FR-48. Circles of 2 to 5 seats: consent of every seat, asked again on every read."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

from src.domain.chart import RULES_VERSION
from tests.unit.test_db_foundation import ROOT
from tests.unit.test_profiles_db import AUTH, GUEST, PASSWORD, PROFILES, AccountCase

CIRCLES = "/v1/circles"
INVITATIONS = "/v1/invitations"
NOTICE = "circle-v1"
SPEC = yaml.safe_load((ROOT / "contracts/openapi.yaml").read_text())


def fits(name: str, data: object) -> None:
    schema = {"$ref": "#/components/schemas/" + name, "components": SPEC["components"]}
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(data)


class CircleTest(AccountCase):
    def member(self, name: str, **changes: Any) -> tuple[TestClient, str]:
        client = self.account()
        self.consent(client, True)
        return client, self.saved(client, name, **changes)

    def saved(self, client: TestClient, name: str, **changes: Any) -> str:
        draft = self.draft(client, **changes)
        made = client.post(
            "/v1/charts",
            headers={**GUEST, "Idempotency-Key": str(uuid4())},
            json={"preview_id": draft, "expected_rules_version": RULES_VERSION, "confirmed": True},
        )
        self.assertEqual(made.status_code, 201, made.text)
        return str(self.claim(client, draft, name).json()["id"])

    def make(self, client: TestClient, seats: list[dict[str, str]], context: str = "ban_be") -> Any:
        return client.post(
            CIRCLES, headers=AUTH, json={"context": context, "seats": seats, "permitted": True}
        )

    def pair(self, owner: TestClient, mine: str, context: str = "ban_be") -> tuple[str, str]:
        """A circle with the owner's chart and one open seat."""
        role = "cha_me" if context == "gia_dinh" else "ban"
        reply = self.make(
            owner,
            [{"role": role, "profile_id": mine}, {"role": role, "label": "Em Lan"}],
            context,
        )
        self.assertEqual(reply.status_code, 201, reply.text)
        (invitation,) = reply.json()["invitations"]
        return reply.json()["id"], invitation["token"]

    def answer(self, client: TestClient, what: str, body: dict[str, Any]) -> Any:
        return client.post(f"{INVITATIONS}/{what}", headers=AUTH, json=body)

    def accept(self, client: TestClient, token: str, profile: str) -> Any:
        body = {"token": token, "profile_id": profile, "notice_version": NOTICE}
        return self.answer(client, "accept", body)

    def read(self, client: TestClient, ident: str) -> Any:
        reply = client.get(f"{CIRCLES}/{ident}")
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def post(self, client: TestClient, path: str) -> int:
        return client.post(f"{CIRCLES}/{path}", headers=AUTH, json={}).status_code

    def test_consent_of_both_before_anything_is_compared(self) -> None:
        owner, mine = self.member("Chủ Vòng")
        guest, theirs = self.member("Người Được Mời", sex="male", date="1988-03-09")
        stranger = self.account()
        ident, token = self.pair(owner, mine)

        waiting = self.read(owner, ident)
        fits("Circle", waiting)
        self.assertEqual(waiting["status"], "waiting")
        self.assertEqual((waiting["charts"], waiting["pairs"], waiting["score"]), ([], [], None))
        self.assertEqual([seat["label"] for seat in waiting["seats"]], [None, "Em Lan"])
        self.assertEqual(guest.get(f"{CIRCLES}/{ident}").status_code, 404)
        self.assertEqual(stranger.get(f"{CIRCLES}/{ident}").status_code, 404)
        self.assertEqual(stranger.get(f"{CIRCLES}/{uuid4()}").status_code, 404)

        seen = self.answer(guest, "look", {"token": token})
        self.assertEqual(
            seen.json().keys(), {"context", "role", "label", "expires_at", "notice_version"}
        )
        self.assertNotIn("Chủ Vòng", seen.text)
        fits("Invitation", seen.json())
        # Nobody joins with a profile of somebody else, or without agreeing to the words shown.
        self.assertEqual(self.accept(guest, token, mine).status_code, 404)
        old = {"token": token, "profile_id": theirs, "notice_version": "circle-v0"}
        self.assertEqual(self.answer(guest, "accept", old).status_code, 422)
        self.assertEqual(self.accept(guest, token, theirs).status_code, 200)
        self.assertEqual(self.accept(stranger, token, theirs).status_code, 404)
        self.assertEqual(self.answer(guest, "look", {"token": token}).status_code, 404)

        for client in (owner, guest):
            ready = self.read(client, ident)
            fits("Circle", ready)
            fits("CircleList", client.get(CIRCLES).json())
            self.assertEqual(ready["status"], "ready")
            self.assertEqual([one["seat"] for one in ready["charts"]], [1, 2])
            self.assertEqual(
                [one["name"] for one in ready["charts"]], ["Chủ Vòng", "Người Được Mời"]
            )
            self.assertEqual({one["birth_date"] for one in ready["charts"]}, {None})
            self.assertEqual((len(ready["pairs"]), ready["score"]), (1, None))
            self.assertIn("trọng số", ready["score_note"])
            self.assertEqual([item["id"] for item in client.get(CIRCLES).json()["items"]], [ident])
        self.assertNotIn("1988-03-09", owner.get(f"{CIRCLES}/{ident}").text)
        # Being compared opens no private profile.
        self.assertEqual(owner.get(f"{PROFILES}/{theirs}").status_code, 404)
        self.assertEqual(guest.get(f"{PROFILES}/{mine}").status_code, 404)
        self.assertEqual(stranger.get(CIRCLES).json()["items"], [])
        self.assertEqual(owner.get(f"{PROFILES}/{mine}/impact").json()["pairs"], 1)

        # Only the creator swaps roles and deletes.
        self.assertEqual(self.post(guest, ident + "/swap"), 404)
        self.assertEqual(
            guest.request("DELETE", f"{CIRCLES}/{ident}", headers=AUTH, json={}).status_code, 404
        )
        self.assertEqual(self.post(stranger, ident + "/withdraw"), 404)

        self.assertEqual(self.post(guest, ident + "/withdraw"), 200)
        for client in (owner, guest):
            gone = self.read(client, ident)
            self.assertEqual((gone["status"], gone["charts"], gone["pairs"]), ("withdrawn", [], []))
        self.assertNotIn("Người Được Mời", owner.get(f"{CIRCLES}/{ident}").text)
        self.assertEqual(
            owner.request("DELETE", f"{CIRCLES}/{ident}", headers=AUTH, json={}).status_code, 200
        )
        for client in (owner, guest):
            self.assertEqual(client.get(f"{CIRCLES}/{ident}").status_code, 404)
            self.assertEqual(client.get(CIRCLES).json()["items"], [])
        self.assertEqual(owner.get(f"{PROFILES}/{mine}/impact").json()["pairs"], 0)

    def test_one_token_lets_one_person_in(self) -> None:
        owner, mine = self.member("Chủ")
        first, one = self.member("Một")
        second, two = self.member("Hai")
        ident, token = self.pair(owner, mine)
        with ThreadPoolExecutor(2) as pool:
            codes = list(
                pool.map(
                    lambda who: self.accept(who[0], token, who[1]).status_code,
                    ((first, one), (second, two)),
                )
            )
        self.assertEqual(sorted(codes), [200, 404])
        self.assertEqual(self.read(owner, ident)["status"], "ready")
        stored = self.admin.execute(
            "SELECT count(*) FROM tuvi.circle_members WHERE circle_id=%s AND invite_hash IS NOT NULL",
            (ident,),
        ).fetchone()
        self.assertEqual(stored, (0,))

    def test_expired_declined_and_deleted(self) -> None:
        owner, mine = self.member("Chủ")
        guest, theirs = self.member("Khách")
        ident, token = self.pair(owner, mine)
        self.admin.execute(
            "UPDATE tuvi.circle_members SET invite_expires_at=clock_timestamp()-interval '1 second'"
            " WHERE circle_id=%s AND invite_hash IS NOT NULL",
            (ident,),
        )
        self.assertEqual(self.read(owner, ident)["status"], "expired")
        self.assertEqual(self.answer(guest, "look", {"token": token}).status_code, 404)
        self.assertEqual(self.accept(guest, token, theirs).status_code, 404)
        self.assertEqual(self.answer(guest, "decline", {"token": token}).status_code, 404)

        ident, token = self.pair(owner, mine)
        self.assertEqual(self.answer(guest, "decline", {"token": token}).status_code, 200)
        self.assertEqual(self.accept(guest, token, theirs).status_code, 404)
        self.assertEqual(self.read(owner, ident)["status"], "declined")
        self.assertEqual(guest.get(f"{CIRCLES}/{ident}").status_code, 404)

        ident, token = self.pair(owner, mine)
        self.assertEqual(self.accept(guest, token, theirs).status_code, 200)
        gone = guest.request(
            "DELETE", f"{PROFILES}/{theirs}", headers=AUTH, json={"password": PASSWORD}
        )
        self.assertEqual(gone.status_code, 202)
        for client in (owner, guest):
            seen = self.read(client, ident)
            self.assertEqual((seen["status"], seen["charts"]), ("withdrawn", []))
        # The purge takes the row away and the seat stays withdrawn.
        self.admin.execute("DELETE FROM tuvi.profiles WHERE id=%s", (theirs,))
        self.assertEqual(self.read(owner, ident)["status"], "withdrawn")

    def test_the_same_profile_never_sits_twice(self) -> None:
        owner, mine = self.member("Chủ")
        twice = [{"role": "ban", "profile_id": mine}] * 2
        self.assertEqual(self.make(owner, twice).status_code, 409)
        ident, token = self.pair(owner, mine)
        # The creator takes their own invitation with the profile that already sits there.
        reply = self.accept(owner, token, mine)
        self.assertEqual((reply.status_code, reply.json()["code"]), (409, "DUPLICATE_PROFILE"))
        # Refusing it spends nothing.
        self.assertEqual(self.read(owner, ident)["status"], "waiting")

    def test_rules_of_a_new_circle(self) -> None:
        owner, mine = self.member("Chủ")
        other, theirs = self.member("Khác")
        seat = {"role": "ban", "label": "Bạn"}
        own = {"role": "ban", "profile_id": mine}
        good = {"context": "ban_be", "seats": [own, seat], "permitted": True}
        for change in (
            {"context": "tuyen_dung"},
            {"permitted": False},
            {"seats": [own]},
            {"seats": [own] + [seat] * 5},
            {"seats": [own, {"role": "quan_ly", "label": "x"}]},
            {"seats": [own, {"role": "ban", "label": ""}]},
            {"seats": [own, {"role": "ban"}]},
            {"seats": [own, {"role": "ban", "label": "x", "profile_id": mine}]},
            {"context": "tinh_yeu", "seats": [{"role": "nguoi_yeu", "label": "x"}] * 3},
        ):
            reply = owner.post(CIRCLES, headers=AUTH, json=good | change)
            self.assertEqual(reply.status_code, 422, change)
        foreign = self.make(owner, [own, {"role": "ban", "profile_id": theirs}])
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(owner.post(CIRCLES, json=good).status_code, 403)
        self.assertEqual(owner.get(CIRCLES).json()["items"], [])
        label = self.make(owner, [own, {"role": "ban", "label": "Nhãn Riêng"}])
        self.assertEqual(label.status_code, 201)
        stored = self.admin.execute(
            "SELECT label FROM tuvi.circle_members WHERE circle_id=%s AND label IS NOT NULL",
            (label.json()["id"],),
        ).fetchone()
        assert stored is not None
        self.assertNotIn("Nhãn Riêng".encode(), bytes(stored[0]))

    def test_five_people_swap_and_a_member_leaves(self) -> None:
        owner, mine = self.member("Một")
        seats = [{"role": "ban", "profile_id": mine}]
        seats += [
            {"role": "ban", "profile_id": self.saved(owner, name, date=date)}
            for name, date in (("Hai", "1991-02-03"), ("Ba", "1992-03-04"), ("Bốn", "1993-04-05"))
        ]
        guest, theirs = self.member("Năm", date="1994-05-06")
        reply = self.make(owner, [*seats, {"role": "ban", "label": "Năm"}])
        self.assertEqual(reply.status_code, 201, reply.text)
        ident, token = reply.json()["id"], reply.json()["invitations"][0]["token"]
        self.assertEqual(self.accept(guest, token, theirs).status_code, 200)
        five = self.read(guest, ident)
        fits("Circle", five)
        made = five["pairs"]
        self.assertEqual(len({(one["a"], one["b"]) for one in made}), 10)
        self.assertTrue(all(one["a"] < one["b"] for one in made))
        self.assertEqual(self.post(owner, ident + "/swap"), 409)

        ident, token = self.pair_of_roles(owner, mine)
        self.assertEqual(self.accept(guest, token, theirs).status_code, 200)
        before = self.read(owner, ident)
        self.assertEqual(self.post(owner, ident + "/swap"), 200)
        after = self.read(owner, ident)
        self.assertEqual([s["role"] for s in after["seats"]], ["cong_su", "quan_ly"])
        self.assertEqual(before["pairs"], after["pairs"])
        # Creator withdraws their own seat: nothing is compared for anybody.
        self.assertEqual(self.post(owner, ident + "/withdraw"), 200)
        self.assertEqual(self.read(guest, ident)["pairs"], [])

    def pair_of_roles(self, owner: TestClient, mine: str) -> tuple[str, str]:
        reply = self.make(
            owner,
            [{"role": "quan_ly", "profile_id": mine}, {"role": "cong_su", "label": "Cộng sự"}],
            "quan_ly",
        )
        self.assertEqual(reply.status_code, 201, reply.text)
        return reply.json()["id"], reply.json()["invitations"][0]["token"]

    def test_ten_new_circles_a_day(self) -> None:
        owner, mine = self.member("Chủ")
        seats = [{"role": "ban", "profile_id": mine}, {"role": "ban", "label": "Bạn"}]
        with ThreadPoolExecutor(11) as pool:
            replies = list(pool.map(lambda _: self.make(owner, seats), range(11)))
        codes = [reply.status_code for reply in replies]
        self.assertEqual((codes.count(201), codes.count(429)), (10, 1), codes)
        # Deleting gives no turn back.
        made = next(reply for reply in replies if reply.status_code == 201).json()["id"]
        owner.request("DELETE", f"{CIRCLES}/{made}", headers=AUTH, json={})
        self.assertEqual(self.make(owner, seats).json()["code"], "TOO_MANY_CIRCLES")
        # The day turns at midnight in Vietnam.
        self.admin.execute(
            "UPDATE tuvi.circles SET created_at=created_at-interval '1 day' WHERE owner_id="
            "(SELECT owner_id FROM tuvi.circles WHERE id=%s)",
            (made,),
        )
        self.assertEqual(self.make(owner, seats).status_code, 201)

    def test_restore_closes_every_circle(self) -> None:
        owner, mine = self.member("Chủ")
        guest, theirs = self.member("Khách")
        ident, token = self.pair(owner, mine)
        self.assertEqual(self.accept(guest, token, theirs).status_code, 200)
        open_ident, open_token = self.pair(owner, mine)
        script = (ROOT / "ops/backup/backup.sh").read_text()
        closing = script[script.index("-- A backup may be older than these tables.") :]
        self.admin.execute(closing[: closing.index("SELECT 'accounts='")])
        for client in (owner, guest):
            seen = self.read(client, ident)
            self.assertEqual((seen["status"], seen["charts"], seen["pairs"]), ("closed", [], []))
        self.assertEqual(self.read(owner, open_ident)["status"], "closed")
        self.assertEqual(self.accept(guest, open_token, theirs).status_code, 404)
