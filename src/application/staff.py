"""Staff roles, least-privilege permissions and time-based one-time codes (RFC 6238)."""

import base64
import hmac
import re
import secrets
from hashlib import sha256
from struct import pack
from urllib.parse import quote

ROLES = ("editor", "support", "finance", "admin")
# A permission is granted only when a listed role needs it for its own work. Nobody gets the
# content of a profile, a birth date or a chat from any of these, unless its owner sent it along
# with a ticket.
PERMISSIONS: dict[str, frozenset[str]] = {
    "releases:read": frozenset({"editor", "admin"}),
    # The owner decided on 2026-12-31 that nobody signs a rule change: the worker's check is the
    # gate. One admin can therefore draft and publish alone.
    "releases:draft": frozenset({"editor", "admin"}),
    "releases:publish": frozenset({"admin"}),
    "knowledge:read": frozenset({"editor", "admin"}),
    "knowledge:publish": frozenset({"admin"}),
    # Finance follows the money. Changing a limit or making a paid trial is for admins.
    "ai:read": frozenset({"editor", "finance", "admin"}),
    "ai:manage": frozenset({"admin"}),
    # An editor corrects what a report is about. Answering, and birth data that somebody chose to
    # send along, are for support.
    "tickets:read": frozenset({"editor", "support", "admin"}),
    "tickets:manage": frozenset({"support", "admin"}),
    "deletions:read": frozenset({"support", "admin"}),
    "metrics:read": frozenset({"finance", "admin"}),
    "audit:read": frozenset({"admin"}),
    "staff:manage": frozenset({"admin"}),
    # Whoever sets a price or opens the shop moves no money, and whoever moves money sets no price.
    "sales:manage": frozenset({"admin"}),
    "orders:read": frozenset({"support", "finance", "admin"}),
    "orders:refund": frozenset({"finance"}),
}
STEP_SECONDS = 30
MFA_SECONDS = 3600


def granted(roles: frozenset[str]) -> list[str]:
    return [name for name, allowed in PERMISSIONS.items() if roles & allowed]


def role_set(value: object) -> frozenset[str]:
    if (
        not isinstance(value, list)
        or not all(isinstance(item, str) and item in ROLES for item in value)
        or len(set(value)) != len(value)
    ):
        raise ValueError("Invalid roles")
    return frozenset(value)


def reason(value: object) -> str:
    if not isinstance(value, str) or not value.isprintable() or not 1 <= len(value.strip()) <= 500:
        raise ValueError("Invalid reason")
    return value.strip()


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii")


def secret_key(profile_key: str) -> str:
    """Separate encryption key for one-time-code secrets, derived from the profile key."""
    return hmac.new(bytes.fromhex(profile_key), b"tuvi staff totp v1", sha256).hexdigest()


def enrol_uri(secret: str, email: str) -> str:
    return f"otpauth://totp/{quote('Tử Vi AI:' + email)}?secret={secret}&issuer={quote('Tử Vi AI')}"


def totp(secret: str, step: int) -> str:
    mac = hmac.digest(base64.b32decode(secret), pack(">Q", step), "sha1")
    offset = mac[-1] & 15
    return f"{(int.from_bytes(mac[offset : offset + 4]) & 0x7FFFFFFF) % 1_000_000:06d}"


def accepted_step(secret: str, code: object, now: float, last_step: int) -> int | None:
    """The step a code belongs to, one step of clock drift either way, never twice."""
    if not isinstance(code, str) or not re.fullmatch("[0-9]{6}", code):
        return None
    current = int(now) // STEP_SECONDS
    found = None
    for step in (current - 1, current, current + 1):
        if hmac.compare_digest(totp(secret, step), code) and step > last_step:
            found = step
    return found
