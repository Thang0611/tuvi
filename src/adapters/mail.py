"""FR-18, FR-69. The letters, and the line to a server that takes them.

The one about a report holds a link to the account and nothing about whoever it is for: a service
that carries mail keeps what it carried. A code is of no use after a quarter of an hour. Another way to send is another module with a Post. What a server says
may quote the address, so no answer gets further than its number.
"""

import os
import re
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.headerregistry import Address
from email.message import EmailMessage
from email.policy import SMTP as WIRE
from html import escape
from pathlib import Path
from smtplib import (
    SMTP,
    SMTP_SSL,
    SMTPAuthenticationError,
    SMTPDataError,
    SMTPNotSupportedError,
    SMTPResponseException,
)
from socket import SHUT_RDWR, socket
from ssl import SSLError, create_default_context
from threading import Event, Timer
from typing import Protocol, Self
from uuid import UUID

from src.application.accounts import email

_LABEL = "[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_BARE = rf"[a-z0-9]+(?:[._+-][a-z0-9]+)*@{_LABEL}(?:\.{_LABEL})+"
_FROM = re.compile(rf'(?P<name>[^<>@",;:\\]{{1,60}}) <(?P<named>{_BARE})>|(?P<bare>{_BARE})')
# As long as tuvi.report_files keeps one.
DAYS = 30

SUBJECT = "Báo cáo của bạn đã sẵn sàng"
_TEXT = """\
Chào bạn,

Báo cáo bạn yêu cầu đã sẵn sàng. Bạn mở tại đây:

{link}

Bạn cần đăng nhập vào tài khoản của mình để xem và tải tệp.
Tệp được giữ {days} ngày kể từ lúc tạo xong. Sau đó bạn có thể tạo lại miễn phí.

Đây là thư tự động, bạn không cần trả lời.
"""
_HTML = """\
<!DOCTYPE html>
<html lang="vi">
<head><meta charset="utf-8"><title>{subject}</title></head>
<body>
<p>Chào bạn,</p>
<p>Báo cáo bạn yêu cầu đã sẵn sàng. Bạn mở tại đây:</p>
<p><a href="{link}">{link}</a></p>
<p>Bạn cần đăng nhập vào tài khoản của mình để xem và tải tệp.<br>
Tệp được giữ {days} ngày kể từ lúc tạo xong. Sau đó bạn có thể tạo lại miễn phí.</p>
<p>Đây là thư tự động, bạn không cần trả lời.</p>
</body>
</html>
"""

# As long as tuvi.account_challenges keeps one.
CODE_MINUTES = 15
_CODES = {
    "verify": (
        "Mã xác minh tài khoản Tử Vi AI",
        "Mã xác minh địa chỉ thư của bạn",
        "Đã có mã xác minh",
    ),
    "reset": (
        "Mã đặt lại mật khẩu Tử Vi AI",
        "Mã đặt lại mật khẩu của bạn",
        "Quên mật khẩu, rồi Đã có mã khôi phục",
    ),
}
_CODE_TEXT = """\
Chào bạn,

{what}:

{code}

Mở {link}, chọn {button} và dán mã vào. Mã dùng được một lần, trong {minutes} phút.

Nếu bạn không yêu cầu mã này, hãy bỏ qua thư. Đừng gửi mã cho ai, kể cả người tự nhận là nhân viên.

Đây là thư tự động, bạn không cần trả lời.
"""
_CODE_HTML = """\
<!DOCTYPE html>
<html lang="vi">
<head><meta charset="utf-8"><title>{subject}</title></head>
<body>
<p>Chào bạn,</p>
<p>{what}:</p>
<p><code style="font-size:1.2em">{code}</code></p>
<p>Mở <a href="{link}">{link}</a>, chọn <b>{button}</b> và dán mã vào. Mã dùng được một lần, trong
{minutes} phút.</p>
<p>Nếu bạn không yêu cầu mã này, hãy bỏ qua thư. Đừng gửi mã cho ai, kể cả người tự nhận là nhân
viên.</p>
<p>Đây là thư tự động, bạn không cần trả lời.</p>
</body>
</html>
"""


# --- The letter


def recipient(text: str) -> Address | None:
    """None for an address that gets no mail: only those who may have an account do. Nothing that ends
    a line or starts another address fits."""
    try:
        if email(text) != text:
            return None
    except ValueError:
        return None
    name, _, domain = text.partition("@")
    return Address(username=name, domain=domain)


def sender(text: str) -> Address:
    """An address, or a name and an address: Trang thử <bao@thu.example.test>."""
    found = _FROM.fullmatch(text)
    if not found or not text.isprintable():
        raise ValueError("Invalid MAIL_FROM")
    return Address(found["name"] or "", addr_spec=found["named"] or found["bare"])


def letter(site: str, report: UUID, mail: UUID, by: Address, to: Address) -> EmailMessage:
    """site: where the pages are, without a path. mail: the row it is sent for. The same one gives
    the same Message-ID, so a second copy can be told from a second letter."""
    told = {"link": f"{site}/bao-cao/{report}", "days": DAYS}
    return _made(mail, by, to, SUBJECT, _TEXT, _HTML, told)


def code_letter(
    site: str, purpose: str, code: str, mail: UUID, by: Address, to: Address
) -> EmailMessage:
    subject, what, button = _CODES[purpose]
    told = {"link": f"{site}/ho-so", "what": what, "code": code, "button": button}
    return _made(mail, by, to, subject, _CODE_TEXT, _CODE_HTML, told | {"minutes": CODE_MINUTES})


def _made(
    mail: UUID,
    by: Address,
    to: Address,
    subject: str,
    plain: str,
    page: str,
    told: dict[str, object],
) -> EmailMessage:
    made = EmailMessage(policy=WIRE)
    made["From"], made["To"], made["Subject"] = by, to, subject
    made["Date"] = datetime.now(UTC)
    made["Message-ID"] = f"<{mail}@{by.domain}>"
    # No mailbox answers it with a note about a holiday.
    made["Auto-Submitted"] = "auto-generated"
    # Seven bits, so that it does not depend on what a server offers.
    made.set_content(plain.format(**told), cte="quoted-printable")
    safe = {name: escape(str(value)) for name, value in told.items()}
    made.add_alternative(
        page.format(subject=escape(subject), **safe), subtype="html", cte="quoted-printable"
    )
    return made


# --- The line


class Down(Exception):
    """Not sent, or nobody knows. Worth another attempt. why goes into the log, so it is one of our
    own words."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


class Rejected(Exception):
    """The server will never take this mail."""

    def __init__(self, code: int) -> None:
        super().__init__(str(code))
        self.code = code


class Post(Protocol):
    def send(self, message: EmailMessage) -> None:
        """Handed over when it returns. Else Down or Rejected."""


# Seconds for one answer, and for the whole talk. The lease of a mail is longer.
_ANSWER = 20.0
PATIENCE = 60.0
# Answers about who we are, whatever they are an answer to.
_LOGIN = {530, 534, 535, 538}


@dataclass(frozen=True)
class Line:
    """One mail server. One talk for each mail."""

    host: str
    port: int
    # starttls, tls or none.
    tls: str
    user: str = ""
    password: str = field(default="", repr=False)
    answer: float = _ANSWER
    patience: float = PATIENCE

    @classmethod
    def load(cls) -> Self:
        host, port = os.getenv("MAIL_HOST", ""), os.getenv("MAIL_PORT", "")
        tls, user = os.getenv("MAIL_TLS", ""), os.getenv("MAIL_USER", "")
        if not re.fullmatch(rf"{_LABEL}(?:\.{_LABEL})*", host):
            raise ValueError("Invalid MAIL_HOST")
        if not re.fullmatch("[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
            raise ValueError("Invalid MAIL_PORT")
        # In clear only to a container next door, which has a name without a dot. A name of digits
        # alone would be an address somewhere on the Internet.
        near = os.getenv("APP_ENV", "local") in {"local", "test"} and re.fullmatch(
            "[a-z][a-z0-9-]*", host
        )
        if tls not in {"starttls", "tls"} and not (tls == "none" and near):
            raise ValueError("Invalid MAIL_TLS")
        if not re.fullmatch("[!-~]{0,200}", user):
            raise ValueError("Invalid MAIL_USER")
        return cls(host, int(port), tls, user, _password() if user else "")

    def send(self, message: EmailMessage) -> None:
        by, to = (message[name].addresses[0].addr_spec for name in ("From", "To"))
        # Our own name would be that of the container.
        names = {"local_hostname": by.rpartition("@")[2], "timeout": self.answer}
        if self.tls == "tls":
            line: SMTP = SMTP_SSL(context=create_default_context(), **names)
        else:
            line = SMTP(**names)
        late = Event()

        def cut() -> None:
            late.set()
            wire = line.sock
            if wire:
                # Past the layer of TLS, whose own way would leave the line open in clear for a
                # moment.
                with suppress(OSError):
                    socket.shutdown(wire, SHUT_RDWR)

        # The limit of a socket is for one wait, and an answer may come in many small pieces.
        clock = Timer(self.patience, cut)
        clock.daemon = True
        clock.start()
        try:
            self._greet(line, late)
            _taken(line.mail(by))
            _taken(line.rcpt(to), personal=True)
            _taken(_data(line, message.as_bytes()), personal=True)
            # It is theirs now. Waiting for an answer to goodbye would only give this worker time to
            # die before it has noted that.
            with suppress(OSError):
                line.putcmd("quit")
        except SSLError:
            raise Down("tls") from None
        except SMTPAuthenticationError:
            raise Down("login") from None
        except SMTPNotSupportedError:
            # It offers no TLS, or no login that we know.
            raise Down("unsupported") from None
        except SMTPResponseException as no:
            raise _down(no.smtp_code) from None
        except OSError, ValueError:
            raise Down("broken_off") from None
        finally:
            clock.cancel()
            line.close()

    def _greet(self, line: SMTP, late: Event) -> None:
        """Up to the point where a mail can be handed over."""
        try:
            said = line.connect(self.host, self.port)
        except SSLError:
            raise
        except OSError:
            raise Down("no_connection") from None
        _taken(said)
        if self.tls == "starttls":
            # Without this context nobody would check who answers.
            line.starttls(context=create_default_context())
        # From here on the line is the one that is cut.
        if late.is_set():
            raise Down("broken_off")
        _taken(line.ehlo())
        if self.user:
            line.login(self.user, self.password)


def _data(line: SMTP, whole: bytes) -> tuple[int, bytes]:
    try:
        return line.data(whole)
    except SMTPDataError as no:
        return no.smtp_code, b""


def _taken(said: tuple[int, bytes], personal: bool = False) -> None:
    """personal: whether a no is about this mail. Before that it is about us, and every other mail
    would hear the same."""
    code = said[0]
    if 200 <= code < 300:
        return
    if personal and 500 <= code < 600 and code not in _LOGIN:
        raise Rejected(code)
    raise _down(code)


def _down(code: int) -> Down:
    return Down(f"said_{code}" if 400 <= code < 600 else "unreadable")


def _password() -> str:
    try:
        raw = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / "mail_password").read_bytes()
    except OSError:
        raise ValueError("Missing secret: mail_password") from None
    if not re.fullmatch(rb"[!-~]{8,200}\n?", raw):
        raise ValueError("Invalid secret: mail_password")
    return raw.decode("ascii").strip()
