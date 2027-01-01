"""Account input validation and password handling for S05."""

import asyncio
import os
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from hashlib import scrypt, sha256
from hmac import compare_digest
from typing import NamedTuple


class AccountError(Exception):
    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


class PasswordRecord(NamedTuple):
    salt: bytes
    digest: bytes


# Bound memory consumption independently of the number of incoming requests.
_password_threads = ThreadPoolExecutor(max_workers=2, thread_name_prefix="tuvi-password")
_dummy = PasswordRecord(b"\0" * 16, b"\0" * 32)


# The same shape as the constraint in the database.
_DOMAIN = r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?[.])+[a-z]{2,63}"
_ADDRESS = re.compile(rf"[a-z0-9][a-z0-9._+-]{{0,63}}@({_DOMAIN})")
_LONGEST = 254


def invited() -> frozenset[str]:
    """Whole addresses and whole domains, with commas between. Only made-up people by default."""
    given = os.getenv("ACCOUNT_EMAILS", "example.test").lower().split(",")
    names = frozenset(name.strip() for name in given if name.strip())
    if not all(_ADDRESS.fullmatch(name) or re.fullmatch(_DOMAIN, name) for name in names):
        raise ValueError("Invalid ACCOUNT_EMAILS")
    return names


def email(value: object) -> str:
    """Of somebody who may have an account."""
    if not isinstance(value, str) or not value.isascii() or len(value) > _LONGEST:
        raise ValueError("Invalid email")
    address = value.strip().lower()
    found = _ADDRESS.fullmatch(address)
    if not found or ".." in address or not {address, found[1]} & invited():
        raise ValueError("Invalid email")
    return address


def password(value: object) -> str:
    if not isinstance(value, str) or not 12 <= len(value) <= 128:
        raise ValueError("Invalid password length")
    value.encode("utf-8")
    return value


def code(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{32}", value):
        raise ValueError("Invalid challenge")
    return value


def digest(value: str) -> bytes:
    return sha256(value.encode("utf-8")).digest()


def _derive(value: str, salt: bytes) -> bytes:
    return scrypt(value.encode("utf-8"), salt=salt, n=2**15, r=8, p=3, dklen=32, maxmem=64 * 2**20)


async def _key(value: str, salt: bytes) -> bytes:
    return await asyncio.get_running_loop().run_in_executor(_password_threads, _derive, value, salt)


async def new_password(value: str) -> PasswordRecord:
    salt = secrets.token_bytes(16)
    return PasswordRecord(salt, await _key(value, salt))


async def matches(value: str, record: PasswordRecord | None) -> bool:
    stored = record or _dummy
    equal = compare_digest(await _key(value, stored.salt), stored.digest)
    return record is not None and equal
