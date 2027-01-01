"""A stand-in for a mail server and every mailbox behind it, inside the project of a test.

It speaks enough SMTP for one sender, keeps what it took in memory and shows it over HTTP. Inside
the container: python fake_mail.py show, and python fake_mail.py tell < orders.json, where orders are
{"answers": {stage: line}, "slow": {stage: seconds}, "forget": true}, each of them optional. What is
left out goes back to normal. A stage is one of connect, ehlo, starttls, auth, mail, rcpt, data, and
end for the answer to a whole mail. A line is what the server says there, or "hang up".
"""

import asyncio
import json
import re
import sys
from base64 import b64encode
from email import message_from_bytes
from email.policy import default
from http.client import HTTPConnection
from ssl import SSLContext
from typing import Any

SMTP, HTTP = 1025, 8025
HANG_UP = "hang up"


class Box:
    def __init__(
        self,
        login: tuple[str, str] | None = None,
        tls: SSLContext | None = None,
        # TLS from the first byte on, and not after STARTTLS.
        wrapped: bool = False,
    ) -> None:
        self.login, self.tls, self.wrapped = login, tls, wrapped
        self.mails: list[dict[str, Any]] = []
        # The verbs of every caller, without what came with them.
        self.heard: list[str] = []
        self.answers: dict[str, str] = {}
        self.slow: dict[str, float] = {}
        self.port = self.http = 0
        self._servers: list[asyncio.Server] = []

    async def open(self, host: str = "127.0.0.1", smtp: int = 0, http: int = 0) -> None:
        tls = self.tls if self.wrapped else None
        self._servers = [
            await asyncio.start_server(self._smtp, host, smtp, ssl=tls),
            await asyncio.start_server(self._http, host, http),
        ]
        self.port, self.http = (one.sockets[0].getsockname()[1] for one in self._servers)

    async def close(self) -> None:
        for server in self._servers:
            server.close()
            server.abort_clients()
        rest = asyncio.all_tasks() - {asyncio.current_task()}
        for task in rest:
            task.cancel()
        await asyncio.gather(*rest, return_exceptions=True)

    async def _smtp(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            await self._talk(reader, writer)
        except OSError, EOFError:
            # Somebody hung up. One of them may have been told to.
            pass
        finally:
            writer.close()

    async def _say(self, writer: asyncio.StreamWriter, stage: str, line: str) -> bool:
        """Whether the caller may go on."""
        await asyncio.sleep(self.slow.get(stage, 0))
        line = self.answers.get(stage, line)
        if line == HANG_UP:
            raise ConnectionResetError
        writer.write(f"{line}\r\n".encode())
        await writer.drain()
        return line[0] in "23"

    async def _talk(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        secret = b64encode("\0".join(("", *(self.login or ()))).encode()).decode()
        known, sender, to = self.login is None, "", ""
        if not await self._say(writer, "connect", "220 fake"):
            return
        while raw := await reader.readline():
            verb, _, rest = raw.decode().strip().partition(" ")
            self.heard.append(verb.upper())
            match verb.upper():
                case "EHLO":
                    offers = ["fake"]
                    if self.tls and not writer.get_extra_info("ssl_object"):
                        offers.append("STARTTLS")
                    if self.login:
                        offers.append("AUTH PLAIN")
                    lines = [f"250-{one}" for one in offers] + ["250 8BITMIME"]
                    await self._say(writer, "ehlo", "\r\n".join(lines))
                case "STARTTLS" if self.tls:
                    if await self._say(writer, "starttls", "220 go on"):
                        await writer.start_tls(self.tls)
                case "AUTH":
                    known = rest == f"PLAIN {secret}"
                    line = "235 welcome" if known else "535 5.7.8 nobody knows you"
                    known = await self._say(writer, "auth", line)
                case "MAIL":
                    sender = _address(rest)
                    await self._say(writer, "mail", "250 ok" if known else "530 5.7.0 log in first")
                case "RCPT":
                    to = _address(rest)
                    await self._say(writer, "rcpt", "250 ok")
                case "DATA":
                    if await self._say(writer, "data", "354 go on"):
                        whole = await reader.readuntil(b"\r\n.\r\n")
                        # Kept before it is said: a caller may be gone by then. One it hangs up on
                        # is kept too, which is the worst a server can do.
                        if self.answers.get("end", "250")[0] in ("2", HANG_UP[0]):
                            self.mails.append(_opened(sender, to, whole[:-3]))
                        await self._say(writer, "end", "250 ok")
                case "QUIT":
                    await self._say(writer, "quit", "221 bye")
                    return
                case _:
                    await self._say(writer, "other", "502 no")

    async def _http(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1")
            size = re.search(r"^content-length: *(\d+)", head, re.IGNORECASE | re.MULTILINE)
            body = await reader.readexactly(int(size[1]) if size else 0)
            if head.startswith("PUT "):
                told = json.loads(body)
                self.answers, self.slow = told.get("answers", {}), told.get("slow", {})
                if told.get("forget"):
                    self.mails, self.heard = [], []
            shown = json.dumps({"mails": self.mails, "heard": self.heard}, ensure_ascii=False)
            data = shown.encode()
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n"
                b"Content-Length: %d\r\n\r\n%b" % (len(data), data)
            )
            await writer.drain()
        except OSError, EOFError:
            pass
        finally:
            writer.close()


def _address(rest: str) -> str:
    return rest.partition("<")[2].partition(">")[0]


def _opened(sender: str, to: str, raw: bytes) -> dict[str, Any]:
    """As a program for mail would show it, next to how it came."""
    raw = re.sub(rb"(?m)^\.", b"", raw)
    mail = message_from_bytes(raw, policy=default)
    parts = {kind: mail.get_body((kind,)) for kind in ("plain", "html")}
    return {
        # Of the envelope.
        "from": sender,
        "to": to,
        "headers": [[name, str(value)] for name, value in mail.items()],
        "text": parts["plain"].get_content() if parts["plain"] else "",
        "html": parts["html"].get_content() if parts["html"] else "",
        "raw": raw.decode("latin-1"),
    }


async def _forever() -> None:
    await Box().open("0.0.0.0", SMTP, HTTP)
    await asyncio.Event().wait()


def main() -> None:
    if sys.argv[1:] in (["tell"], ["show"]):
        line = HTTPConnection("127.0.0.1", HTTP, timeout=5)
        if sys.argv[1] == "tell":
            line.request("PUT", "/", sys.stdin.buffer.read())
        else:
            line.request("GET", "/")
        print(line.getresponse().read().decode())
        return
    asyncio.run(_forever())


if __name__ == "__main__":
    main()
