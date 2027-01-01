"""FR-73. Permission split and one-time codes, checked against the RFC 6238 vectors."""

import base64

import pytest

from src.adapters.usage import BUCKETS, Usage, alerts, percentile
from src.application import staff

SECRET = base64.b32encode(b"12345678901234567890").decode()


@pytest.mark.parametrize(
    ("clock", "code"),
    [(59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (20000000000, "353130")],
)
def test_codes_match_the_standard(clock: int, code: str) -> None:
    step = clock // 30
    assert staff.totp(SECRET, step) == code
    assert staff.accepted_step(SECRET, code, clock, 0) == step
    assert staff.accepted_step(SECRET, code, clock + 30, 0) == step
    assert staff.accepted_step(SECRET, code, clock + 90, 0) is None
    # A code already used, or older than the last one used, is refused.
    assert staff.accepted_step(SECRET, code, clock, step) is None


@pytest.mark.parametrize("code", ["", "28708", "2870820", "28708a", "２８７０８２", 287082, None])
def test_malformed_codes(code: object) -> None:
    assert staff.accepted_step(SECRET, code, 59, 0) is None


def test_permissions_keep_duties_apart() -> None:
    of = {role: set(staff.granted(frozenset({role}))) for role in staff.ROLES}
    assert of["editor"] == {
        "releases:read",
        "releases:draft",
        "knowledge:read",
        "ai:read",
        "tickets:read",
    }
    assert of["support"] == {"deletions:read", "orders:read", "tickets:read", "tickets:manage"}
    assert of["finance"] == {"metrics:read", "orders:read", "orders:refund", "ai:read"}
    # Spending money on a model is one duty, seeing what was spent is another.
    assert [role for role in staff.ROLES if "ai:manage" in of[role]] == ["admin"]
    # One owner must be able to run a rule change alone. The machine check is the gate.
    assert {"releases:draft", "releases:publish"} <= of["admin"]
    assert "reviewer" not in staff.ROLES and "releases:approve" not in staff.PERMISSIONS
    # Whoever sets the prices cannot send money out, and the other way round.
    assert "orders:refund" not in of["support"] | of["admin"]
    assert [role for role in staff.ROLES if "sales:manage" in of[role]] == ["admin"]
    assert not any("chat" in name or "profile" in name for name in staff.PERMISSIONS)
    assert staff.granted(frozenset()) == []


@pytest.mark.parametrize("roles", ["admin", ["owner"], ["admin", "admin"], [1], None])
def test_role_input(roles: object) -> None:
    with pytest.raises(ValueError):
        staff.role_set(roles)


def test_totp_key_is_not_the_profile_key() -> None:
    derived = staff.secret_key("a" * 64)
    assert len(derived) == 64 and derived != "a" * 64


def test_percentile_never_reports_better_than_reality() -> None:
    assert percentile({}, 0.95) is None
    assert percentile({50: 95, 500: 5}, 0.95) == 50
    assert percentile({50: 94, 500: 6}, 0.95) == 500
    assert percentile({BUCKETS[-1]: 1}, 0.95) == BUCKETS[-1]


def test_counters_hold_routes_and_versions_only() -> None:
    usage = Usage("b" * 40)
    usage.request("GET", "/health/ready", 200, 1, None)
    usage.request("GET", "unmatched", 404, 1, None)
    assert not usage.pending
    usage.request("POST", "/v1/charts", 201, 320, "v1")
    usage.request("POST", "/v1/charts", 409, 10, None)
    keys = [key[1:] for key in usage.pending]
    assert keys == [
        ("request", "POST /v1/charts", "b" * 40, "2xx", 500),
        ("event", "chart", "v1", "ok", 0),
        ("request", "POST /v1/charts", "b" * 40, "4xx", 50),
    ]


def test_alerts() -> None:
    healthy = {name: {"status": "healthy"} for name in ("database", "redis", "worker")}
    good = {"ok": True, "last_success_age_seconds": 60}
    quiet = {
        "backup": good,
        "drill": good,
        "deletion_oldest_seconds": None,
        "check_oldest_seconds": 10,
    }
    assert alerts(quiet, healthy, 0.0) == [] and alerts(quiet, healthy, None) == []
    # A copy away from the server is only missed where one was set up.
    assert alerts(quiet | {"offsite": None}, healthy, None, True) == ["OFFSITE_MISSING"]
    assert alerts(quiet | {"offsite": good}, healthy, None, True) == []
    late = {"ok": False, "last_success_age_seconds": 4000}
    bad = quiet | {"backup": late, "drill": None, "deletion_oldest_seconds": 301}
    assert alerts(bad, healthy | {"redis": {"status": "unavailable"}}, 0.02) == [
        "REDIS_DOWN",
        "BACKUP_STALE",
        "BACKUP_FAILED",
        "DRILL_MISSING",
        "DELETION_QUEUE_SLOW",
        "ERROR_RATE_HIGH",
    ]
