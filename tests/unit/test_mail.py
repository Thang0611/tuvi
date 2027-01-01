"""FR-69. The letter that says a report is there, and the line to a mail server. Nothing here leaves
this machine: the server is tests/integration/fake_mail.py."""

import asyncio
import os
import re
import ssl
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from pathlib import Path
from threading import Thread
from typing import Any
from unittest.mock import patch
from uuid import UUID

import pytest

from src.adapters.mail import Down, Line, Rejected, letter, recipient, sender
from tests.integration.fake_mail import HANG_UP, Box

SITE = "https://tuvi.example.test"
MAIL, REPORT = UUID(int=7), UUID("65318b4c-9354-43ab-9b32-93c196c39a25")
FROM = Address("Trang thử", addr_spec="bao@thu.example.test")
TO = "nguoi.thu@example.test"
LOGIN = "may-thu", "mat-khau-thu-1"


@contextmanager
def served(**what: Any) -> Iterator[Box]:
    box, loop = Box(**what), asyncio.new_event_loop()
    thread = Thread(target=loop.run_forever, daemon=True)
    thread.start()
    asyncio.run_coroutine_threadsafe(box.open(), loop).result(5)
    try:
        yield box
    finally:
        asyncio.run_coroutine_threadsafe(box.close(), loop).result(5)
        loop.call_soon_threadsafe(loop.stop)
        thread.join(5)
        loop.close()


def written() -> EmailMessage:
    to = recipient(TO)
    assert to
    return letter(SITE, REPORT, MAIL, FROM, to)


def send(box: Box, **other: Any) -> None:
    given: dict[str, Any] = {"host": "localhost", "port": box.port, "tls": "none"}
    Line(**given | other).send(written())


# --- The letter


def test_the_letter_as_it_arrives() -> None:
    with served() as box:
        send(box)
    (mail,) = box.mails
    assert (mail["from"], mail["to"]) == ("bao@thu.example.test", TO)
    headers = dict(mail["headers"])
    # Each once, and not one more: nothing that follows who opens it.
    assert sorted(name for name, _ in mail["headers"]) == [
        "Auto-Submitted", "Content-Type", "Date", "From", "MIME-Version", "Message-ID", "Subject",
        "To",
    ]  # fmt: skip
    assert headers["Subject"] == "Báo cáo của bạn đã sẵn sàng"
    assert headers["From"] == "Trang thử <bao@thu.example.test>"
    assert headers["To"] == TO
    assert headers["Auto-Submitted"] == "auto-generated"
    assert headers["Message-ID"] == f"<{MAIL}@thu.example.test>"
    sent = parsedate_to_datetime(headers["Date"])
    assert abs(datetime.now(UTC) - sent) < timedelta(minutes=1)
    # Any server on the way can carry it.
    assert mail["raw"].isascii() and max(map(len, mail["raw"].splitlines())) < 998
    link = f"{SITE}/bao-cao/{REPORT}"
    for part in (mail["text"], mail["html"]):
        for words in ("Báo cáo bạn yêu cầu đã sẵn sàng", link, "đăng nhập", "30 ngày", "miễn phí",
                      "không cần trả lời"):  # fmt: skip
            assert words in part, words
    assert mail["text"].count("http") == 1
    # The one link, twice: where it goes and what it says. Nothing is fetched to show it.
    assert re.findall(r"https?://[^\s\"<]+", mail["html"]) == [link, link]
    assert not re.search(r"<(img|link|script|style|iframe)|url\(|src=", mail["html"])


def test_the_letter_says_nothing_about_anybody() -> None:
    with served() as box:
        send(box)
    (mail,) = box.mails
    shown = mail["text"] + mail["html"] + dict(mail["headers"])["Subject"]
    shown = shown.replace(SITE, "").replace(str(REPORT), "").lower()
    for private in ("nguoi.thu", "tử vi", "lá số", "cung", "sinh", "tuổi", "mệnh", "xu", "đơn",
                    "tvp", "tva", "năm"):  # fmt: skip
        assert not re.search(rf"\b{private}\b", shown), private
    # The only number is how long the file stays.
    numbers = re.sub(r"<[^>]*>", "", shown)
    assert set(re.findall(r"\d+", numbers)) == {"30"}


@pytest.mark.parametrize(
    "address",
    [
        "a@example.com",
        "a@example.test.example.com",
        "a@sub.example.test",
        "a@exampleXtest",
        "a@example.test\n",
        "a@example.test\r\nBcc: b@example.test",
        "a\r\nBcc: b@example.test",
        "a@example.test, b@example.test",
        "a@example.test> <b@example.com",
        "<a@example.test>",
        "a b@example.test",
        '"a"@example.test',
        "á@example.test",
        "@example.test",
        "",
    ],
)
def test_an_address_that_gets_nothing(address: str) -> None:
    assert recipient(address) is None


def test_only_invited_real_addresses_get_mail(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACCOUNT_EMAILS", "lan.tran@mail.example.com, example.test")
    for address in ("lan.tran@mail.example.com", "a@example.test"):
        to = recipient(address)
        assert to and to.addr_spec == address
    for address in ("b@mail.example.com", "lan.tran@mail.example.com\r\nBcc: b@example.test"):
        assert recipient(address) is None


def test_odd_but_allowed_addresses_stay_one_address() -> None:
    for address in (
        "a@example.test",
        "a.@example.test",
        "a+b_c-d.e@example.test",
        "9@example.test",
    ):
        to = recipient(address)
        assert to
        with served() as box:
            line = Line("localhost", box.port, "none")
            line.send(letter(SITE, REPORT, MAIL, FROM, to))
        assert box.mails[0]["to"].replace('"', "") == address


def test_who_it_comes_from() -> None:
    assert sender("bao@thu.example.test") == Address(addr_spec="bao@thu.example.test")
    assert sender("Trang thử <bao@thu.example.test>") == FROM
    for wrong in (
        "",
        "bao",
        "bao@localhost",
        "bao@thu.example.test\r\nBcc: a@example.test",
        "Trang\r\nBcc: a@example.test <bao@thu.example.test>",
        "Trang\u2028thử <bao@thu.example.test>",
        "Trang <bao@thu.example.test",
        "a@example.test <bao@thu.example.test>",
        "bao@thu.example.test, a@example.test",
        "bao@-thu.example.test",
        "x" * 61 + " <bao@thu.example.test>",
    ):
        with pytest.raises(ValueError, match="^Invalid MAIL_FROM$"):
            sender(wrong)


# --- What the server says


def failed(box: Box, **other: Any) -> str:
    """Why, in one of our own words."""
    with pytest.raises((Down, Rejected)) as no:
        send(box, **other)
    # And nothing of the answer behind it.
    assert no.value.__context__ is None or no.value.__suppress_context__
    return f"{type(no.value).__name__} {no.value}"


QUOTING = f"5.1.1 <{TO}> {REPORT}"


@pytest.mark.parametrize(
    ("stage", "line", "said"),
    [
        # About this mail.
        ("rcpt", f"550 {QUOTING}", "Rejected 550"),
        ("data", f"554 {QUOTING}", "Rejected 554"),
        ("end", f"552 {QUOTING}", "Rejected 552"),
        # Not now.
        ("rcpt", f"450 {QUOTING}", "Down said_450"),
        ("data", f"451 {QUOTING}", "Down said_451"),
        ("end", f"452 {QUOTING}", "Down said_452"),
        # About us: the next mail would hear the same.
        ("connect", "554 go away", "Down said_554"),
        ("connect", "421 busy", "Down said_421"),
        ("ehlo", "550 who", "Down said_550"),
        ("mail", f"550 {QUOTING}", "Down said_550"),
        ("rcpt", "530 5.7.0 log in first", "Down said_530"),
        ("end", "535 5.7.8 log in", "Down said_535"),
        # No SMTP at all.
        ("rcpt", "hello", "Down unreadable"),
        ("end", "354 go on", "Down unreadable"),
        ("connect", HANG_UP, "Down no_connection"),
        *((stage, HANG_UP, "Down broken_off") for stage in ("ehlo", "mail", "rcpt", "data", "end")),
    ],
)
def test_an_answer_that_is_no(stage: str, line: str, said: str) -> None:
    with served() as box:
        box.answers = {stage: line}
        assert failed(box) == said
        # It is the answer and not the letter.
        box.answers = {}
        send(box)
        assert len(box.mails) == 1 + (stage == "end" and line == HANG_UP)


def test_nobody_there() -> None:
    with served() as box:
        port = box.port
    with pytest.raises(Down, match="^no_connection$"):
        Line("localhost", port, "none").send(written())


def test_a_server_that_takes_its_time() -> None:
    with served() as box:
        box.slow = {"rcpt": 2}
        # One answer, and then all of them together.
        assert failed(box, answer=0.2) == "Down broken_off"
        box.slow = dict.fromkeys(("connect", "ehlo", "mail", "rcpt", "data"), 0.15)
        assert failed(box, patience=0.4) == "Down broken_off"
        assert box.mails == []


def test_an_answer_to_goodbye_is_not_waited_for() -> None:
    with served() as box:
        box.slow = {"quit": 5}
        began = datetime.now(UTC)
        send(box)
        assert datetime.now(UTC) - began < timedelta(seconds=2)
        assert len(box.mails) == 1


# --- TLS and the login


@pytest.fixture(scope="module")
def own_ca(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Certificates for this machine and for another one, each its own authority."""
    folder = tmp_path_factory.mktemp("tls")
    for name in ("localhost", "other.example.test"):
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
             "-nodes", "-days", "1", "-subj", f"/CN={name}", "-addext", f"subjectAltName=DNS:{name}",
             "-keyout", folder / f"{name}.key", "-out", folder / f"{name}.crt"],
            check=True, capture_output=True,
        )  # fmt: skip
    return folder


def context(folder: Path, name: str = "localhost") -> ssl.SSLContext:
    made = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    made.load_cert_chain(folder / f"{name}.crt", folder / f"{name}.key")
    return made


@pytest.mark.parametrize("tls", ["starttls", "tls"])
def test_only_a_server_that_proves_its_name_gets_anything(own_ca: Path, tls: str) -> None:
    given: dict[str, Any] = {"tls": tls, "user": LOGIN[0], "password": LOGIN[1]}
    wrapped = tls == "tls"
    for name, trusted, good in (
        ("localhost", "localhost", True),
        ("localhost", "other.example.test", False),
        ("other.example.test", "other.example.test", False),
    ):
        with (
            served(login=LOGIN, tls=context(own_ca, name), wrapped=wrapped) as box,
            patch.dict(os.environ, {"SSL_CERT_FILE": str(own_ca / f"{trusted}.crt")}),
        ):
            if good:
                send(box, **given)
                assert len(box.mails) == 1
            else:
                assert failed(box, **given) == "Down tls"
                assert box.mails == [] and not {"AUTH", "MAIL"} & {*box.heard}


def test_a_server_without_tls_hears_no_password() -> None:
    given: dict[str, Any] = {"user": LOGIN[0], "password": LOGIN[1]}
    with served(login=LOGIN) as box:
        assert failed(box, tls="starttls", **given) == "Down unsupported"
        assert failed(box, tls="tls", **given) in ("Down tls", "Down broken_off")
        assert not {"AUTH", "MAIL"} & {*box.heard}


def test_the_login() -> None:
    with served(login=LOGIN) as box:
        send(box, user=LOGIN[0], password=LOGIN[1])
        assert failed(box, user=LOGIN[0], password="wrong-password") == "Down login"
        # Nobody logged in: about us and not about the mail.
        assert failed(box) == "Down said_530"
        box.answers = {"auth": "454 4.7.0 not now"}
        assert failed(box, user=LOGIN[0], password=LOGIN[1]) == "Down login"
        assert len(box.mails) == 1
    with served() as box:
        assert failed(box, user=LOGIN[0], password=LOGIN[1]) == "Down unsupported"


# --- The settings


def test_where_mail_may_go_and_how(tmp_path: Path) -> None:
    secret = tmp_path / "mail_password"
    good = {
        "APP_ENV": "test",
        "SECRETS_DIR": str(tmp_path),
        "MAIL_HOST": "smtp.example.test",
        "MAIL_PORT": "587",
        "MAIL_TLS": "starttls",
    }

    def load(**changes: str) -> Line:
        with patch.dict(os.environ, good | changes, clear=True):
            return Line.load()

    assert load() == Line("smtp.example.test", 587, "starttls")
    assert load(MAIL_TLS="tls", MAIL_PORT="465").tls == "tls"
    for environment in ("test", "local"):
        assert load(APP_ENV=environment, MAIL_TLS="none", MAIL_HOST="mail-box").tls == "none"
    for changes in (
        # In clear only to a container next door.
        {"MAIL_TLS": "none"},
        {"MAIL_TLS": "none", "MAIL_HOST": "127.0.0.1"},
        {"MAIL_TLS": "none", "MAIL_HOST": "2130706433"},
        {"MAIL_TLS": "none", "MAIL_HOST": "mail-box."},
        {"MAIL_TLS": "none", "MAIL_HOST": "mail-box", "APP_ENV": "production"},
        {"MAIL_TLS": "none", "MAIL_HOST": "mail-box", "APP_ENV": "staging"},
        {"MAIL_TLS": ""},
        {"MAIL_TLS": "STARTTLS"},
        {"MAIL_TLS": "ssl"},
        {"MAIL_HOST": ""},
        {"MAIL_HOST": "smtp.example.test:25"},
        {"MAIL_HOST": "smtp.example.test\n"},
        {"MAIL_HOST": "::1"},
        {"MAIL_PORT": "0"},
        {"MAIL_PORT": "65536"},
        {"MAIL_PORT": ""},
        {"MAIL_USER": "a b"},
        {"MAIL_USER": "a\r\nRSET"},
    ):
        with pytest.raises(ValueError, match="^Invalid MAIL_"):
            load(**changes)
    # Only who logs in needs a password, and it is never shown.
    with pytest.raises(ValueError, match="^Missing secret: mail_password$"):
        load(MAIL_USER=LOGIN[0])
    for wrong in ("", "short", "mật-khẩu-dài", "two words here", "12345678\n\n"):
        secret.write_text(wrong)
        with pytest.raises(ValueError, match="^Invalid secret: mail_password$"):
            load(MAIL_USER=LOGIN[0])
    secret.write_text(LOGIN[1] + "\n")
    line = load(MAIL_USER=LOGIN[0])
    assert (line.user, line.password) == LOGIN
    assert LOGIN[1] not in repr(line)
    assert load().password == ""
