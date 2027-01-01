"""Signing in with Google: the code flow of OpenID Connect with a secret, PKCE, state and nonce.

The ID token is read only from the answer to our own request for it, over TLS and with our secret,
so nobody else can have written it. Its claims are checked all the same. Nobody is known by an
address here: `sub` names the person, and an address may pass to somebody else.
"""

import json
import os
import re
import time
from base64 import urlsafe_b64decode, urlsafe_b64encode
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from typing import Any, NamedTuple, Self
from urllib.parse import urlencode, urlsplit
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

REAL = "https://accounts.google.com/o/oauth2/v2/auth"
RETURN = "/dang-nhap/google"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")
_LONGEST = 65_536
# How far the clock of this server may be off.
_LEEWAY = 60


class Refused(Exception):
    """This attempt is over. A new one may go well."""


class Down(Exception):
    """Google did not answer, or not in a way anybody can use."""


class Person(NamedTuple):
    sub: str
    email: str
    verified: bool


def part(purpose: str, ticket: str) -> str:
    """state, nonce and verifier all follow from the one secret the browser keeps in a cookie."""
    return sha256(f"tuvi google {purpose} {ticket}".encode()).hexdigest()


def _bare(raw: bytes) -> str:
    return urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


@dataclass(frozen=True)
class Google:
    client: str
    secret: str
    page: str
    # The way out is a service of its own that knows one address. The API has no other.
    exchange: str
    back: str

    @classmethod
    def load(cls, environment: str) -> Self:
        folder = Path(os.getenv("SECRETS_DIR", "/run/secrets"))
        try:
            secret = (folder / "google_secret").read_text(encoding="ascii").strip()
        except OSError, UnicodeError:
            raise ValueError("Missing or invalid secret: google_secret") from None
        given = {
            "GOOGLE_CLIENT_ID": (os.getenv("GOOGLE_CLIENT_ID", ""), r"[A-Za-z0-9._-]{8,200}"),
            "GOOGLE_PAGE": (os.getenv("GOOGLE_PAGE") or REAL, r"https://[a-z0-9.-]+(/[\w.-]+)+"),
            "GOOGLE_EXCHANGE": (
                os.getenv("GOOGLE_EXCHANGE") or "http://google:8090/token",
                r"http://[a-z][a-z0-9-]*(:[0-9]{1,5})?(/[\w-]+)+",
            ),
            "SITE_URL": (os.getenv("SITE_URL", ""), r"https://[a-z0-9.-]+(:[0-9]{1,5})?"),
        }
        for name, (value, pattern) in given.items():
            if not re.fullmatch(pattern, value):
                raise ValueError(f"Invalid {name}")
        page = given["GOOGLE_PAGE"][0]
        if not re.fullmatch("[!-~]{8,200}", secret):
            raise ValueError("Missing or invalid secret: google_secret")
        if environment == "production" and page != REAL:
            raise ValueError("Only the real Google signs people in on the public site")
        return cls(
            given["GOOGLE_CLIENT_ID"][0],
            secret,
            page,
            given["GOOGLE_EXCHANGE"][0],
            given["SITE_URL"][0] + RETURN,
        )

    def address(self, ticket: str) -> str:
        """Where the browser goes to sign in."""
        verifier = part("verifier", ticket)
        return f"{self.page}?" + urlencode(
            {
                "response_type": "code",
                "client_id": self.client,
                "redirect_uri": self.back,
                "scope": "openid email",
                "state": part("state", ticket),
                "nonce": part("nonce", ticket),
                "code_challenge": _bare(sha256(verifier.encode("ascii")).digest()),
                "code_challenge_method": "S256",
                "prompt": "select_account",
            }
        )

    def person(self, code: str, ticket: str) -> Person:
        """Blocks for some seconds. A code is good for one try."""
        status, raw = self._ask(
            {
                "grant_type": "authorization_code",
                "code": code,
                "client_id": self.client,
                "client_secret": self.secret,
                "redirect_uri": self.back,
                "code_verifier": part("verifier", ticket),
            }
        )
        # 400 is a code that is spent, late or made up. 401 is our own secret, which is our fault.
        if status == 400:
            raise Refused
        if status != 200:
            raise Down(f"http_{status}")
        try:
            claims = _claims(json.loads(raw)["id_token"])
        except KeyError, TypeError, ValueError:
            raise Down("unreadable") from None
        return self._checked(claims, part("nonce", ticket))

    def _checked(self, claims: dict[str, Any], nonce: str) -> Person:
        now, until, given = time.time(), claims.get("exp"), claims.get("nonce")
        sub, email = claims.get("sub"), claims.get("email")
        if (
            claims.get("iss") not in ISSUERS
            or claims.get("aud") != self.client
            or claims.get("azp", self.client) != self.client
            or not isinstance(until, int | float)
            or until + _LEEWAY < now
            or not isinstance(given, str)
            or not compare_digest(given.encode(), nonce.encode())
            or not isinstance(sub, str)
            or not re.fullmatch("[!-~]{1,255}", sub)
        ):
            raise Refused
        # Google shows the flag as a word in its own example.
        sure = claims.get("email_verified") in (True, "true")
        return Person(sub, email if isinstance(email, str) else "", sure)

    def _ask(self, fields: dict[str, str]) -> tuple[int, bytes]:
        at = urlsplit(self.exchange)
        line = HTTPConnection(at.hostname or "", at.port, timeout=5)
        try:
            line.request(
                "POST",
                at.path,
                urlencode(fields),
                {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            )
            answer = line.getresponse()
            raw = answer.read(_LONGEST + 1)
        except OSError, HTTPException:
            raise Down("no_answer") from None
        finally:
            line.close()
        if len(raw) > _LONGEST:
            raise Down("too_long")
        return answer.status, raw


def _claims(token: str) -> dict[str, Any]:
    _, body, _ = token.split(".")
    claims = json.loads(urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    if not isinstance(claims, dict):
        raise ValueError("No claims")
    return claims


# --- Who a Google account is here


async def owner_of(db: AsyncSession, sub: str) -> UUID | None:
    found: UUID | None = await db.scalar(
        text("SELECT account_id FROM tuvi.google_identities WHERE sub=:sub"), {"sub": sub}
    )
    return found


async def linked(db: AsyncSession, owner: UUID) -> bool:
    return bool(
        await db.scalar(
            text("SELECT count(*) FROM tuvi.google_identities WHERE account_id=:owner"),
            {"owner": owner},
        )
    )


async def link(db: AsyncSession, owner: UUID, sub: str) -> bool:
    """One Google account for one account here, both ways. False when either is taken."""
    made = await db.scalar(
        text("""
            INSERT INTO tuvi.google_identities(sub,account_id) VALUES (:sub,:owner)
            ON CONFLICT DO NOTHING RETURNING account_id
        """),
        {"sub": sub, "owner": owner},
    )
    return made is not None or await owner_of(db, sub) == owner


async def unlink(db: AsyncSession, owner: UUID) -> None:
    await db.execute(
        text("DELETE FROM tuvi.google_identities WHERE account_id=:owner"), {"owner": owner}
    )
