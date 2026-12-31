"""A stand-in for an S3-compatible bucket with lock rules: objects are never replaced.

It checks the parts of a request that the client must get right. The signature itself is
compared with published AWS examples in tests/unit/test_offsite.py.
"""

import json
import re
import sys
from hashlib import md5, sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit
from xml.sax.saxutils import escape

BUCKET, ACCESS = "tuvi-qa", "QA-ACCESS-KEY"
PAGE = 2


class Store(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        super().__init__((host, port), Handler)
        self.objects: dict[str, bytes] = {}
        self.refused: list[str] = []
        # Set by a test: prefixes without a lock rule.
        self.unlocked: set[str] = set()
        # Set by a test: answer every request with this status, or damage a download.
        self.fail, self.damage = 0, False


class Handler(BaseHTTPRequestHandler):
    server: Store

    def log_message(self, *args: Any) -> None:
        pass

    def answer(self, status: int, body: bytes = b"", etag: str = "") -> None:
        self.send_response(status)
        if etag:
            self.send_header("ETag", f'"{etag}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def key(self, body: bytes) -> str | None:
        """The object name, or None after refusing the request."""
        path = unquote(urlsplit(self.path).path)
        good = re.fullmatch(
            rf"AWS4-HMAC-SHA256 Credential={ACCESS}/\d{{8}}/auto/s3/aws4_request, ?"
            r"SignedHeaders=[a-z0-9;-]*host[a-z0-9;-]*, ?Signature=[a-f0-9]{64}",
            self.headers.get("Authorization", ""),
        )
        status = self.server.fail or (0 if good else 403)
        if not status and self.headers.get("x-amz-content-sha256") != sha256(body).hexdigest():
            status = 400
        if not status and not path.startswith(f"/{BUCKET}"):
            status = 404
        if status:
            self.answer(status)
            return None
        return path.removeprefix(f"/{BUCKET}").lstrip("/")

    def do_PUT(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        key = self.key(body)
        if key is None:
            return
        if key in self.server.objects:
            self.server.refused.append(key)
            return self.answer(409)
        self.server.objects[key] = body
        self.answer(200, etag=md5(body).hexdigest())

    def do_DELETE(self) -> None:
        key = self.key(b"")
        if key is None:
            return
        if key.split("/")[0] not in self.server.unlocked:
            return self.answer(409)
        self.server.objects.pop(key, None)
        self.answer(204)

    def do_GET(self) -> None:
        key = self.key(b"")
        if key is None:
            return
        if key:
            body = self.server.objects.get(key)
            if body is None:
                return self.answer(404)
            etag = md5(body).hexdigest()
            return self.answer(200, body[:-1] + b"?" if self.server.damage else body, etag)
        query = {name: value[0] for name, value in parse_qs(urlsplit(self.path).query).items()}
        after = query.get("continuation-token", "")
        names = sorted(
            n for n in self.server.objects if n.startswith(query["prefix"]) and n > after
        )
        page, more = names[:PAGE], len(names) > PAGE
        rows = "".join(f"<Contents><Key>{escape(name)}</Key></Contents>" for name in page)
        token = f"<NextContinuationToken>{escape(page[-1])}</NextContinuationToken>" if more else ""
        self.answer(
            200,
            '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
            f"<IsTruncated>{json.dumps(more)}</IsTruncated>{token}{rows}</ListBucketResult>".encode(),
        )


if __name__ == "__main__":
    Store("0.0.0.0", int(sys.argv[1])).serve_forever()  # noqa: S104
