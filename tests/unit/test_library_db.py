"""FR-21 and FR-24. One pin, the customer's own groups, and links that close at once."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient

from apps.api.main import create_app
from src.domain.chart import RULES_VERSION
from src.domain.tools import TOOLS
from tests.unit.test_profiles_db import AUTH, GUEST, HISTORY, PROFILES, SOLAR, AccountCase

SHARES = "/v1/shares"


class LibraryTest(AccountCase):
    def saved(self, client: TestClient, name: str) -> str:
        draft = self.draft(client)
        made = client.post(
            "/v1/charts",
            headers={**GUEST, "Idempotency-Key": str(uuid4())},
            json={
                "preview_id": draft,
                "expected_rules_version": RULES_VERSION,
                "confirmed": True,
            },
        )
        self.assertEqual(made.status_code, 201, made.text)
        return str(self.claim(client, draft, name).json()["id"])

    def place(self, client: TestClient, ident: str, pinned: bool, group: str = "") -> Any:
        reply = client.put(
            f"{PROFILES}/{ident}/place", headers=AUTH, json={"pinned": pinned, "group": group}
        )
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def pins(self, client: TestClient) -> list[str]:
        return [one["id"] for one in client.get(HISTORY).json()["items"] if one["pinned"]]

    def test_one_pin_and_own_groups(self) -> None:
        owner, other = self.account(), self.account()
        self.consent(owner, True)
        first, second = self.saved(owner, "Tôi"), self.saved(owner, "Mẹ")
        self.place(owner, first, True)
        self.place(owner, second, True, "Gia đình")
        self.assertEqual(self.pins(owner), [second])
        with ThreadPoolExecutor(2) as two:
            list(two.map(lambda ident: self.place(owner, ident, True), (first, second)))
        self.assertEqual(len(self.pins(owner)), 1)
        self.place(owner, second, True, "Gia đình")
        body = {"search": "", "sort": "newest", "page": 1, "group": "Gia đình"}
        found = owner.post(HISTORY + "/search", headers=AUTH, json=body).json()
        self.assertEqual([one["id"] for one in found["items"]], [second])
        self.assertEqual(found["groups"], ["Gia đình"])
        for wrong in ({"pinned": 1, "group": ""}, {"pinned": True, "group": "x" * 31}):
            reply = owner.put(f"{PROFILES}/{first}/place", headers=AUTH, json=wrong)
            self.assertEqual(reply.status_code, 422)
        reply = other.put(
            f"{PROFILES}/{first}/place", headers=AUTH, json={"pinned": True, "group": ""}
        )
        self.assertEqual(reply.status_code, 404)
        # Deleting the pinned one pins nobody else.
        gone = owner.request(
            "DELETE",
            f"{PROFILES}/{second}",
            headers=AUTH,
            json={"password": "Mat khau tong hop - 05"},
        )
        self.assertEqual(gone.status_code, 202)
        self.assertEqual(self.pins(owner), [])

    def test_link(self) -> None:
        owner, other = self.account(), self.account()
        stranger = self.enterContext(TestClient(create_app(), base_url="https://testserver"))
        self.consent(owner, True)
        ident = self.saved(owner, "Nguyễn Ánh")

        def make(**change: object) -> dict[str, str]:
            body = {"profile_id": ident, "name": False, "birth": False, "days": 7} | change
            reply = owner.post(SHARES, headers=AUTH, json=body)
            self.assertEqual(reply.status_code, 201, reply.text)
            return dict(reply.json())

        def read(token: str) -> Any:
            return stranger.post(SHARES + "/open", headers=GUEST, json={"token": token})

        made = make()
        text = read(made["token"]).text
        self.assertNotIn("Nguyễn Ánh", text)
        self.assertNotIn(SOLAR["date"], text)
        seen = read(made["token"]).json()
        self.assertEqual(
            seen.keys(),
            {"name", "birth_date", "status", "rules_version", "palaces", "expires_at"},
        )
        self.assertEqual(len(seen["palaces"]), 12)
        named = make(name=True, birth=True)
        look = owner.post(
            SHARES + "/preview",
            headers=AUTH,
            json={"profile_id": ident, "name": True, "birth": True},
        ).json()
        self.assertEqual(look["name"], "Nguyễn Ánh")
        self.assertEqual(read(named["token"]).json(), look | {"expires_at": named["expires_at"]})
        # The link keeps what its owner saw when making it.
        owner.patch(f"{PROFILES}/{ident}", headers=AUTH, json={"name": "Tên mới"})
        self.assertEqual(read(named["token"]).json()["name"], "Nguyễn Ánh")

        self.assertEqual(len(owner.get(SHARES).json()["items"]), 2)
        self.assertNotIn(made["token"], owner.get(SHARES).text)
        self.assertEqual(other.get(SHARES).json()["items"], [])
        path = f"{SHARES}/{made['id']}"
        self.assertEqual(other.request("DELETE", path, headers=AUTH, json={}).status_code, 404)
        self.assertEqual(owner.request("DELETE", path, headers=AUTH, json={}).status_code, 200)
        self.assertEqual(read(made["token"]).status_code, 404)

        self.admin.execute(
            "UPDATE tuvi.shares SET created_at=created_at-interval '8 days',"
            " expires_at=clock_timestamp()-interval '1 second'"
        )
        self.assertEqual(read(named["token"]).status_code, 404)
        last = make()
        self.admin.execute(
            "UPDATE tuvi.profiles SET deleted_at=clock_timestamp() WHERE id=%s", (ident,)
        )
        self.assertEqual(read(last["token"]).status_code, 404)

    def test_limits_of_a_link(self) -> None:
        owner, other = self.account(), self.account()
        self.consent(owner, True)
        ident = self.saved(owner, "Tôi")
        good = {"profile_id": ident, "name": False, "birth": False, "days": 1}
        for change in ({"days": 2}, {"days": True}, {"name": "x"}, {"profile_id": "x"}):
            self.assertEqual(
                owner.post(SHARES, headers=AUTH, json=good | change).status_code, 422, change
            )
        self.assertEqual(other.post(SHARES, headers=AUTH, json=good).status_code, 404)
        self.assertEqual(
            owner.post(SHARES, headers=AUTH, json=good | {"profile_id": str(uuid4())}).status_code,
            404,
        )
        with ThreadPoolExecutor(4) as some:
            codes = list(
                some.map(
                    lambda _: owner.post(SHARES, headers=AUTH, json=good).status_code, range(24)
                )
            )
        self.assertEqual((codes.count(201), codes.count(409)), (20, 4))
        self.assertEqual(owner.post(SHARES + "/open", json={"token": "a" * 64}).status_code, 403)
        self.assertEqual(
            owner.post(SHARES + "/open", headers=GUEST, json={"token": "a"}).status_code, 422
        )

    def test_tools_read_the_saved_birth(self) -> None:
        owner, other = self.account(), self.account()
        self.consent(owner, True)
        ident = self.saved(owner, "Tôi")
        birth = {key: value for key, value in SOLAR.items() if key not in {"system", "target_year"}}

        def call(client: TestClient, tool: str, body: dict[str, Any], of: str = ident) -> Any:
            return client.post(f"{PROFILES}/{of}/tools/{tool}", headers=AUTH, json=body)

        for tool, body in (
            ("van-han", {"year": 2027, "month": {"month": 1, "leap": False}}),
            ("ngay-ca-nhan", {"on": "2027-02-06"}),
            ("bat-tu", {"target_year": 2027}),
        ):
            reply = call(owner, tool, body)
            self.assertEqual(reply.status_code, 200, reply.text)
            self.assertEqual(reply.json(), TOOLS[tool]({**birth, **body}))
            self.assertEqual(call(other, tool, body).status_code, 404)
            self.assertEqual(call(owner, tool, body, str(uuid4())).status_code, 404)
        # Nobody slips in another birth, another hour or another tool.
        for tool, body, field in (
            ("van-han", {"year": 2027, "date": "1990-01-01"}, "body"),
            ("van-han", {"year": 1800}, "year"),
            ("bat-tu", {"local": "03:00"}, "local"),
            ("bat-tu", {"local": "3h"}, "local"),
        ):
            reply = call(owner, tool, body)
            self.assertEqual((reply.status_code, reply.json()["field"]), (422, field))
        self.assertEqual(call(owner, "tim-ngay", {}).status_code, 404)
        bare = owner.post(f"{PROFILES}/{ident}/tools/bat-tu", json={})
        self.assertEqual(bare.status_code, 403)
        self.assertEqual(
            TestClient(owner.app)
            .post(f"https://testserver{PROFILES}/{ident}/tools/bat-tu", headers=AUTH, json={})
            .status_code,
            401,
        )
