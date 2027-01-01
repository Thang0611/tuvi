"""A stand-in for the payment gateway's list of transfers, inside the project of a test.

GET /v2/transactions answers as the gateway's documents say. What it lists is put in by the test:
python fake_bank.py tell < transfers.json, run inside the container.
"""

import json
import sys
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

PORT = 9100
# Small, so that more than one page is read.
PAGE = 2


class Bank(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, token: str, host: str = "127.0.0.1", port: int = 0) -> None:
        super().__init__((host, port), Handler)
        self.token = token
        self.transfers: list[dict[str, Any]] = []
        # Set by a test: answer every question with this status.
        self.fail = 0


class Handler(BaseHTTPRequestHandler):
    server: Bank

    def log_message(self, *args: Any) -> None:
        pass

    def answer(self, status: int, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        at = urlsplit(self.path)
        asked = {name: values[0] for name, values in parse_qs(at.query).items()}
        if self.server.fail:
            return self.answer(self.server.fail, {"status": "error"})
        if self.headers.get("Authorization") != f"Bearer {self.server.token}":
            return self.answer(401, {"status": "error"})
        if at.path != "/v2/transactions":
            return self.answer(404, {"status": "error"})
        since, until = asked["transaction_date_from"], asked["transaction_date_to"]
        found = [one for one in self.server.transfers if since <= one["transaction_date"] <= until]
        found.sort(key=lambda one: str(one["transaction_date"]))
        number = int(asked.get("page", "1"))
        pages = max((len(found) + PAGE - 1) // PAGE, 1)
        pagination = {
            "total": len(found),
            "per_page": PAGE,
            "current_page": number,
            "last_page": pages,
            "has_more": number < pages,
        }
        items = found[(number - 1) * PAGE : number * PAGE]
        self.answer(200, {"status": "success", "data": items, "meta": {"pagination": pagination}})

    def do_PUT(self) -> None:
        given = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.fail = given["fail"]
        self.server.transfers += given["transfers"]
        self.answer(200, {"listed": len(self.server.transfers)})


def main() -> None:
    if sys.argv[1:] == ["tell"]:
        line = HTTPConnection("127.0.0.1", PORT, timeout=5)
        line.request("PUT", "/", sys.stdin.buffer.read())
        print(line.getresponse().read().decode())
        return
    token = Path("/run/secrets/sepay_token").read_text(encoding="ascii").strip()
    Bank(token, "0.0.0.0", PORT).serve_forever()


if __name__ == "__main__":
    main()
