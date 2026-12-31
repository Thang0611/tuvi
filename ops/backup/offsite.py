"""Copy the encrypted archives to an S3-compatible bucket, and bring them back.

offsite.py loop          send new archives and the deletion list on a schedule
offsite.py sync          one pass
offsite.py locks         try in every folder whether the bucket refuses to give up an object
offsite.py list          archives that can be fetched, and the newest deletion list
offsite.py fetch [name]  download one archive (default: the newest) and the deletion list
offsite.py fetch library[-...]  download the newest or the named archive of books and exams

This runs next to the backup service but holds neither the backup key nor a database password,
so it only ever sees encrypted archives. It never deletes or replaces one: how long each
prefix is kept, and that nobody can remove it earlier, are rules of the bucket (ops/recovery.md).
"locks" tries those rules on empty objects of its own.
Standard library only.
"""

import hmac
import http.client
import json
import os
import re
import ssl
import sys
import time
from datetime import UTC, datetime
from hashlib import md5, sha256
from pathlib import Path
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

ARCHIVE = re.compile(r"tuvi-(\d{8})T\d{6}Z\.dump\.gpg")
LIBRARY = re.compile(r"library-\d{8}T\d{6}Z-[0-9a-f]{16}\.tar\.gpg")
UUID = "[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
DELETION = re.compile(rf"{UUID},{UUID},[0-9]{{4}}-[0-9: .+-]+\n")
# Every list holds all earlier rows. Reading many protects against one bad or shortened list.
LISTS = 200
PREFIXES = ("recent", "daily", "monthly", "deletions", "library")
CHUNK = 1 << 20


class OffsiteError(Exception):
    """A message that is safe to log."""

    status = 0


def signed(
    method: str,
    host: str,
    path: str,
    query: dict[str, str],
    extra: dict[str, str],
    payload: str,
    access: str,
    secret: str,
    now: datetime,
    region: str = "auto",
) -> tuple[str, dict[str, str]]:
    """The request target and headers for AWS Signature Version 4."""
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    headers = extra | {"host": host, "x-amz-content-sha256": payload, "x-amz-date": stamp}
    names = ";".join(sorted(headers))
    route = quote(path, safe="/-_.~")
    search = "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in sorted(query.items()))
    lines = "".join(f"{name}:{headers[name].strip()}\n" for name in sorted(headers))
    request = "\n".join((method, route, search, lines, names, payload))
    scope = f"{stamp[:8]}/{region}/s3/aws4_request"
    text = f"AWS4-HMAC-SHA256\n{stamp}\n{scope}\n{sha256(request.encode()).hexdigest()}"
    key = ("AWS4" + secret).encode()
    for part in scope.split("/"):
        key = hmac.digest(key, part.encode(), "sha256")
    signature = hmac.new(key, text.encode(), "sha256").hexdigest()
    headers["Authorization"] = (
        f"AWS4-HMAC-SHA256 Credential={access}/{scope}, SignedHeaders={names}, "
        f"Signature={signature}"
    )
    return route + (f"?{search}" if search else ""), headers


class Bucket:
    def __init__(self) -> None:
        url = urlsplit(os.getenv("OFFSITE_ENDPOINT", ""))
        self.bucket = os.getenv("OFFSITE_BUCKET", "")
        plain = url.scheme == "http" and os.getenv("APP_ENV") == "test"
        if (
            not (url.scheme == "https" or plain)
            or not re.fullmatch(r"[a-z0-9.-]+(:\d+)?", url.netloc)
            or url.path not in {"", "/"}
            or url.query
            or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", self.bucket)
        ):
            raise OffsiteError("Invalid OFFSITE_ENDPOINT or OFFSITE_BUCKET")
        self.host, self.tls = url.netloc, not plain
        try:
            lines = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / "offsite_key").read_text()
            self.access, self.secret = lines.split()
        except (OSError, ValueError) as error:
            # No detail: a parsing message could quote the file.
            raise OffsiteError("offsite_key must hold two lines: access key, secret") from error

    def request(
        self,
        method: str,
        key: str = "",
        query: dict[str, str] | None = None,
        source: Path | None = None,
        target: Path | None = None,
    ) -> bytes:
        """One request. Uploads and downloads go through files and are compared with the ETag."""
        payload, check, size = sha256(), md5(usedforsecurity=False), 0
        if source:
            with source.open("rb") as handle:
                while part := handle.read(CHUNK):
                    payload.update(part)
                    check.update(part)
                    size += len(part)
        path = f"/{self.bucket}" + (f"/{key}" if key else "")
        route, headers = signed(
            method, self.host, path, query or {}, {}, payload.hexdigest(), self.access,
            self.secret, datetime.now(UTC),
        )  # fmt: skip
        link = (
            http.client.HTTPSConnection(self.host, timeout=60, context=ssl.create_default_context())
            if self.tls
            else http.client.HTTPConnection(self.host, timeout=60)
        )
        try:
            if source:
                with source.open("rb") as handle:
                    link.request(method, route, handle, headers | {"content-length": str(size)})
                    reply = link.getresponse()
            else:
                link.request(method, route, headers=headers)
                reply = link.getresponse()
            if reply.status not in {200, 204}:
                refused = OffsiteError(f"{method} {key or 'list'} answered {reply.status}")
                refused.status = reply.status
                raise refused
            body = b""
            if target:
                with target.open("wb") as handle:
                    while part := reply.read(CHUNK):
                        check.update(part)
                        handle.write(part)
                    handle.flush()
                    os.fsync(handle.fileno())
            else:
                body = reply.read()
            etag = (reply.getheader("ETag") or "").strip('"')
        except (OSError, http.client.HTTPException) as error:
            raise OffsiteError(f"{method} {key or 'list'}: {type(error).__name__}") from error
        finally:
            link.close()
        if (source or target) and etag != check.hexdigest():
            raise OffsiteError(f"{method} {key}: the copy differs from the original")
        return body

    def names(self, prefix: str) -> list[str]:
        """Sorted object names below one prefix. They start with a time stamp."""
        found: list[str] = []
        query = {"list-type": "2", "prefix": prefix + "/"}
        while True:
            try:
                tree = ElementTree.fromstring(self.request("GET", query=query))  # noqa: S314
            except ElementTree.ParseError as error:
                raise OffsiteError("The list of objects is unreadable") from error
            values = [(item.tag.rsplit("}", 1)[-1], item.text or "") for item in tree.iter()]
            found += [text.split("/", 1)[1] for tag, text in values if tag == "Key"]
            token = next((text for tag, text in values if tag == "NextContinuationToken"), None)
            if token is None:
                return sorted(found)
            query["continuation-token"] = token


class Offsite:
    def __init__(self) -> None:
        self.remote = Bucket()
        self.local = Path(os.getenv("BACKUP_DIR", "/backup"))
        self.state = Path(os.getenv("OFFSITE_STATE_DIR", "/state"))
        self.sent: dict[str, list[str]] = {}
        interval = os.getenv("OFFSITE_INTERVAL_SECONDS", "60")
        if not re.fullmatch("[1-9][0-9]{0,3}", interval):
            raise OffsiteError("Invalid OFFSITE_INTERVAL_SECONDS")
        self.interval = int(interval)

    def known(self, prefix: str) -> list[str]:
        if prefix not in self.sent:
            self.sent[prefix] = self.remote.names(prefix)
        return self.sent[prefix]

    def send(self, prefix: str, name: str, source: Path) -> None:
        self.remote.request("PUT", f"{prefix}/{name}", source=source)
        self.known(prefix).append(name)

    def sync(self) -> bool:
        """Returns whether an archive newer than the last report is now off the server."""
        started = datetime.now(UTC)
        archives = sorted(p for p in self.local.glob("tuvi-*") if ARCHIVE.fullmatch(p.name))
        if not archives:
            return False
        self.send_list(started)
        # The newest first: after an outage it is the copy that matters.
        for path in reversed(archives):
            if path.name in self.known("recent"):
                continue
            try:
                self.send("recent", path.name, path)
            except FileNotFoundError:
                continue  # The backup service just dropped it as too old.
        # The first archive of each day and month is also kept under a longer rule.
        for prefix, length in (("daily", 8), ("monthly", 6)):
            for path in archives:
                period = path.name[: len("tuvi-") + length]
                if not any(name.startswith(period) for name in self.known(prefix)):
                    try:
                        self.send(prefix, path.name, path)
                    except FileNotFoundError:
                        continue
        # Books and exams, if they are kept here. Failing to send them holds back the report
        # below, which is what somebody will notice. The database archives are away by now.
        for path in sorted(self.local.glob("library-*")):
            if LIBRARY.fullmatch(path.name) and path.name not in self.known("library"):
                self.send("library", path.name, path)
        newest = archives[-1]
        report = self.state / "last-ok"
        if report.is_file() and report.read_text().split()[1:2] == [newest.name]:
            return False
        fresh = self.state / ".last-ok"
        size = newest.stat().st_size
        fresh.write_text(f"{started:%Y-%m-%dT%H:%M:%SZ} {newest.name} {size}\n")
        fresh.replace(report)
        return True

    def send_list(self, now: datetime) -> None:
        source = self.local / "deletions.csv"
        if not source.is_file():
            raise OffsiteError("The deletion list is missing; an archive alone is not usable")
        # Read once, so the name describes exactly what is sent while the list keeps growing.
        content = source.read_bytes()
        copy = self.state / ".deletions"
        copy.write_bytes(content)
        mark = f"-{sha256(content).hexdigest()[:12]}.csv"
        # Sent again every day, so a list always outlives the archives of the same day.
        if not any(
            name.startswith(f"{now:%Y%m%d}") and name.endswith(mark)
            for name in self.known("deletions")
        ):
            self.send("deletions", f"{now:%Y%m%dT%H%M%SZ}{mark}", copy)

    def locks(self) -> dict[str, bool]:
        """Whether each prefix holds on to an object that was just written."""
        # Sorts before every archive and list, and is none of them.
        name, empty = f"0-lock-trial-{datetime.now(UTC):%Y%m%dT%H%M%S.%f}", self.state / ".trial"
        empty.write_bytes(b"")
        found = dict.fromkeys(PREFIXES, False)
        for prefix in PREFIXES:
            self.remote.request("PUT", f"{prefix}/{name}", source=empty)
            try:
                self.remote.request("DELETE", f"{prefix}/{name}")
            except OffsiteError as error:
                # 409 is the answer of a lock rule. Any other refusal says nothing about one.
                if error.status != 409:
                    raise
                found[prefix] = True
        return found

    def available(self) -> dict[str, str]:
        """Archive name to the prefix that holds it."""
        return {
            name: prefix
            for prefix in ("monthly", "daily", "recent")
            for name in self.remote.names(prefix)
            if ARCHIVE.fullmatch(name)
        }

    def fetch(self, name: str | None) -> str:
        found = self.available()
        name = name or max(found, default=None)
        if name is None or name not in found:
            raise OffsiteError("No such archive in the bucket")
        lists = self.remote.names("deletions")[-LISTS:]
        if not lists:
            raise OffsiteError("The bucket has no deletion list")
        part, target = self.local / ".fetch", self.local / "deletions.csv"
        rows: set[str] = set(target.read_text().splitlines(True)) if target.is_file() else set()
        for item in lists:
            self.remote.request("GET", f"deletions/{item}", target=part)
            rows.update(part.read_text(encoding="ascii", errors="replace").splitlines(True))
        if not all(DELETION.fullmatch(row) for row in rows):
            part.unlink()
            raise OffsiteError("A deletion list holds a damaged row; ask before going on")
        part.write_text("".join(sorted(rows)), encoding="ascii")
        part.replace(target)
        self.download(found[name], name)
        return f"Fetched {found[name]}/{name}, {len(rows)} known deletions"

    def libraries(self) -> list[str]:
        return [name for name in self.remote.names("library") if LIBRARY.fullmatch(name)]

    def fetch_library(self, name: str) -> str:
        found = self.libraries()
        if name == "library":
            name = max(found, default="")
        if name not in found:
            raise OffsiteError("No such library archive in the bucket")
        self.download("library", name)
        return f"Fetched library/{name}"

    def download(self, prefix: str, name: str) -> None:
        part = self.local / ".fetch"
        try:
            self.remote.request("GET", f"{prefix}/{name}", target=part)
            part.replace(self.local / name)
        finally:
            part.unlink(missing_ok=True)


def log(event: str, detail: str = "") -> None:
    line = {"timestamp": f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}", "service": "offsite"}
    print(json.dumps(line | {"event": event} | ({"detail": detail} if detail else {})), flush=True)


def main(args: list[str]) -> int:
    os.umask(0o077)
    if not (
        args in (["loop"], ["sync"], ["list"], ["locks"]) or args[:1] == ["fetch"] and len(args) < 3
    ):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        copies = Offsite()
        if args[0] == "sync":
            copies.sync()
        elif args[0] == "locks":
            found = copies.locks()
            for prefix, held in found.items():
                print(prefix, "locked" if held else "NOT LOCKED")
            return 0 if all(found.values()) else 1
        elif args[0] == "list":
            for name, prefix in sorted(copies.available().items()):
                print(name, prefix)
            for name in copies.libraries():
                print(name, "library")
            print("deletions", max(copies.remote.names("deletions"), default="none"))
        elif args[0] == "fetch" and args[1:] and args[1].startswith("library"):
            print(copies.fetch_library(args[1]))
        elif args[0] == "fetch":
            print(copies.fetch(args[1] if len(args) == 2 else None))
    except (OffsiteError, OSError) as error:
        log(f"{args[0]}_failed", str(error))
        return 1
    if args[0] == "loop":
        log("started")
    while args[0] == "loop":
        try:
            if copies.sync():
                log("offsite_ok")
        except (OffsiteError, OSError) as error:
            # Read the bucket again next time: an upload may have arrived before the error.
            copies.sent.clear()
            log("offsite_failed", str(error))
        time.sleep(copies.interval)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
