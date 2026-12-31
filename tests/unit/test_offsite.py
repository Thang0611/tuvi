"""FR-80. Encrypted archives leave the server, stay for a year, and come back complete."""

import importlib.util
import os
import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest

from tests.integration.fake_store import ACCESS, BUCKET, Store

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "ops/backup/offsite.py"
spec = importlib.util.spec_from_file_location("offsite", SCRIPT)
assert spec and spec.loader
offsite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(offsite)
SECRET = "qa-offsite-secret-value"


class Case:
    def __init__(self, base: Path) -> None:
        self.store = Store()
        threading.Thread(target=self.store.serve_forever, daemon=True).start()
        self.local, self.state = base / "backup", base / "state"
        self.local.mkdir()
        self.state.mkdir()
        (base / "offsite_key").write_text(f"{ACCESS}\n{SECRET}\n")
        self.env = os.environ | {
            "APP_ENV": "test",
            "OFFSITE_ENDPOINT": f"http://127.0.0.1:{self.store.server_port}",
            "OFFSITE_BUCKET": BUCKET,
            "SECRETS_DIR": str(base),
            "BACKUP_DIR": str(self.local),
            "OFFSITE_STATE_DIR": str(self.state),
        }

    def run(self, *args: str, ok: bool = True) -> str:
        done = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *args],
            env=self.env,
            text=True,
            capture_output=True,
            timeout=30,
        )
        output = done.stdout + done.stderr
        assert (done.returncode == 0) is ok, output
        assert SECRET not in output and "Traceback" not in output, output
        return output

    def archive(self, at: datetime) -> str:
        name = f"tuvi-{at:%Y%m%dT%H%M%SZ}.dump.gpg"
        (self.local / name).write_bytes(name.encode() * 500)
        return name

    def deletions(self, count: int) -> list[str]:
        rows = [f"{uuid4()},{uuid4()},2026-12-31 01:02:0{n}+00\n" for n in range(count)]
        with (self.local / "deletions.csv").open("a") as handle:
            handle.writelines(rows)
        return rows

    def names(self, prefix: str) -> list[str]:
        return sorted(n.split("/")[1] for n in self.store.objects if n.startswith(prefix + "/"))


@pytest.fixture
def case(tmp_path: Path) -> Case:
    return Case(tmp_path)


@pytest.mark.parametrize(
    ("method", "path", "query", "extra", "body", "signature"),
    [
        ("GET", "/test.txt", {}, {"range": "bytes=0-9"}, b"",
         "f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41"),
        ("PUT", "/test$file.text", {},
         {"date": "Fri, 24 May 2013 00:00:00 GMT", "x-amz-storage-class": "REDUCED_REDUNDANCY"},
         b"Welcome to Amazon S3.",
         "98ad721746da40c64f1a55b78f14c238d841ea1380cd77a1b5971af0ece108bd"),
        ("GET", "/", {"max-keys": "2", "prefix": "J"}, {}, b"",
         "34b48302e7b5fa45bde8084f4b7868a86f0a534bc59db6670ed5711ef69dc6f7"),
    ],
)  # fmt: skip
def test_signature_matches_the_published_examples(
    method: str, path: str, query: dict[str, str], extra: dict[str, str], body: bytes,
    signature: str,
) -> None:  # fmt: skip
    _, headers = offsite.signed(
        method, "examplebucket.s3.amazonaws.com", path, query, extra, sha256(body).hexdigest(),
        "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        datetime(2013, 5, 24, tzinfo=UTC), "us-east-1",
    )  # fmt: skip
    assert headers["Authorization"].endswith("Signature=" + signature)


def test_every_archive_leaves_with_one_copy_a_day_and_one_a_month(case: Case) -> None:
    start = datetime(2026, 12, 30, 23, 30, tzinfo=UTC)
    names = [case.archive(start + timedelta(minutes=15 * step)) for step in range(4)]
    later = case.archive(datetime(2027, 1, 1, 0, 5, tzinfo=UTC))
    case.deletions(2)
    case.run("sync")
    assert case.names("recent") == [*names, later]
    assert case.names("daily") == [names[0], names[2], later]
    assert case.names("monthly") == [names[0], later]
    assert case.store.objects["daily/" + later] == (case.local / later).read_bytes()
    assert (case.state / "last-ok").read_text().split()[1] == later
    # A second run and a restarted service send nothing twice, so a locked bucket never refuses.
    before = dict(case.store.objects)
    case.run("sync")
    assert case.store.objects == before and case.store.refused == []


def test_the_deletion_list_leaves_whenever_it_grows(case: Case) -> None:
    case.archive(datetime.now(UTC))
    case.run("sync", ok=False)
    # Without the list an archive must not count as a usable copy.
    assert not (case.state / "last-ok").exists()
    case.deletions(1)
    case.run("sync")
    case.deletions(1)
    case.run("sync")
    case.run("sync")
    lists = [case.store.objects["deletions/" + name] for name in case.names("deletions")]
    assert sorted(item.count(b"\n") for item in lists) == [1, 2]


def test_a_lost_server_gets_the_newest_archive_and_every_known_deletion(case: Case) -> None:
    old = case.archive(datetime(2026, 11, 3, tzinfo=UTC))
    new = case.archive(datetime(2026, 12, 31, tzinfo=UTC))
    rows = case.deletions(3)
    case.run("sync")
    content = (case.local / new).read_bytes()
    # A later, shorter list must not hide what an earlier one knew.
    (case.local / "deletions.csv").write_text(rows[0])
    case.run("sync")
    for path in case.local.iterdir():
        path.unlink()
    assert new in case.run("list") and old in case.run("list")
    case.run("fetch")
    assert (case.local / new).read_bytes() == content
    assert (case.local / "deletions.csv").read_text() == "".join(sorted(rows))
    assert (case.local / new).stat().st_mode & 0o077 == 0
    # Months later only the monthly copy is left.
    for name in list(case.store.objects):
        if name.startswith(("recent/", "daily/")):
            del case.store.objects[name]
    case.run("fetch", old)
    assert (case.local / old).is_file()
    case.run("fetch", "tuvi-20200101T000000Z.dump.gpg", ok=False)
    case.run("fetch", "../deletions.csv", ok=False)


def test_a_damaged_download_and_a_bad_list_are_refused(case: Case) -> None:
    name = case.archive(datetime(2026, 12, 31, tzinfo=UTC))
    case.deletions(1)
    case.run("sync")
    (case.local / name).unlink()
    case.store.damage = True
    case.run("fetch", ok=False)
    assert not (case.local / name).exists()
    case.store.damage = False
    case.store.objects["deletions/20270101T000000Z-x.csv"] = b"not,a,row\n"
    case.run("fetch", ok=False)
    assert not (case.local / name).exists()


def test_a_refusing_store_is_a_failure_that_shows(case: Case) -> None:
    case.archive(datetime(2026, 12, 31, tzinfo=UTC))
    case.deletions(1)
    case.store.fail = 503
    assert "503" in case.run("sync", ok=False)
    assert not (case.state / "last-ok").exists()
    case.store.fail = 0
    case.run("sync")
    assert (case.state / "last-ok").is_file()


def test_the_lock_of_every_folder_is_tried(case: Case) -> None:
    name = case.archive(datetime(2027, 1, 1, tzinfo=UTC))
    rows = case.deletions(2)
    case.run("sync")
    kept = dict(case.store.objects)
    output = case.run("locks")
    prefixes = ["recent", "daily", "monthly", "deletions", "library"]
    assert all(f"{prefix} locked" in output for prefix in prefixes)
    # A rule that is missing shows, and only the trial object was ever at risk.
    case.store.unlocked = {"monthly", "library"}
    output = case.run("locks", ok=False)
    assert [line for line in output.splitlines() if "NOT LOCKED" in line] == [
        "monthly NOT LOCKED",
        "library NOT LOCKED",
    ]
    assert kept.items() <= case.store.objects.items()
    # A key without the right to delete says nothing about the rules.
    case.store.fail = 403
    assert "403" in case.run("locks", ok=False)
    case.store.fail = 0
    # What the trial leaves behind is in nobody's way.
    (case.local / name).unlink()
    (case.local / "deletions.csv").unlink()
    case.run("fetch")
    assert (case.local / name).read_bytes() == kept["recent/" + name]
    assert (case.local / "deletions.csv").read_text() == "".join(sorted(rows))
    case.run("fetch", "library", ok=False)
    case.run("sync")


@pytest.mark.parametrize(
    "change",
    [
        {"APP_ENV": "production"},  # plain http is for the test store only
        {"OFFSITE_ENDPOINT": "https://host/path"},
        {"OFFSITE_BUCKET": "../x"},
        {"SECRETS_DIR": "/nonexistent"},
    ],
)
def test_bad_settings_stop_before_any_request(case: Case, change: dict[str, str]) -> None:
    case.env |= change
    case.run("sync", ok=False)
    assert case.store.objects == {}
