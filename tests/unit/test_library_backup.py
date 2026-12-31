"""The folder of books and exams: archived when it changed, sent away, and brought back whole."""

import os
import secrets
import shutil
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.unit.test_offsite import ROOT, Case

SCRIPT = ROOT / "ops/backup/backup.sh"
pytestmark = pytest.mark.skipif(not shutil.which("gpg"), reason="gpg is not installed")


class Library:
    def __init__(self, base: Path) -> None:
        self.case = Case(base)
        self.folder, self.store, self.key = base / "kho", self.case.local, base / "backup_key"
        self.key.write_text(secrets.token_hex(32) + "\n")
        (base / "work").mkdir()
        (self.folder / "Tân Biên/trống").mkdir(parents=True)
        self.write("Tân Biên/quyển 1.pdf", b"%PDF" + os.urandom(300_000))
        self.write("đề thi\nđợt 1.json", '{"đáp án": "Tử Vi cư Ngọ"}'.encode())
        self.env = self.case.env | {"BACKUP_WORK_DIR": str(base / "work")}
        self.env["LIBRARY_DIR"] = str(self.folder)

    def write(self, name: str, content: bytes) -> None:
        (self.folder / name).write_bytes(content)

    def script(self, *args: str, ok: bool = True, why: str = "") -> bytes:
        done = subprocess.run(
            ["bash", str(SCRIPT), *args], env=self.env, capture_output=True, timeout=60
        )
        assert (done.returncode == 0) is ok and why in done.stderr.decode(), done.stderr
        return done.stdout

    def archives(self) -> list[str]:
        return sorted(path.name for path in self.store.glob("library-*"))

    def unpack(self, target: Path, *name: str) -> dict[str, bytes]:
        """What an operator does: a new folder, and the stream of the script unpacked in it."""
        target.mkdir()
        stream = self.script("library-restore", *name)
        subprocess.run(["tar", "-xk", "-C", str(target)], input=stream, check=True)
        return tree(target)


def tree(folder: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(folder)): path.read_bytes() if path.is_file() else b"folder"
        for path in folder.rglob("*")
    }


@pytest.fixture
def library(tmp_path: Path) -> Library:
    return Library(tmp_path)


def test_a_lost_server_gets_its_library_back(library: Library, tmp_path: Path) -> None:
    case, original = library.case, tree(library.folder)
    library.script("library")
    (first,) = library.archives()
    content = (library.store / first).read_bytes()
    assert "Tử Vi".encode() not in content and b"%PDF" not in content
    assert (library.store / first).stat().st_mode & 0o077 == 0
    case.archive(datetime.now(UTC))
    case.deletions(1)
    case.run("sync")
    # A second pass finds nothing new, neither to archive nor to send.
    library.script("library")
    case.run("sync")
    assert library.archives() == case.names("library") == [first]
    assert case.store.refused == [] and case.store.objects["library/" + first] == content

    time.sleep(1)  # Names count seconds.
    library.write("đề thi\nđợt 1.json", b"{}")
    library.script("library")
    case.run("sync")
    assert len(case.names("library")) == 2

    for path in library.store.iterdir():
        path.unlink()
    listed = case.run("list")
    assert all(f"{name} library" in listed for name in case.names("library"))
    case.run("fetch", "library")
    assert library.archives() == [case.names("library")[1]]
    assert library.unpack(tmp_path / "new") == tree(library.folder) != original
    # An older state stays within reach.
    case.run("fetch", first)
    assert library.unpack(tmp_path / "old", first) == original
    case.run("fetch", "library-20200101T000000Z-0123456789abcdef.tar.gpg", ok=False)
    case.run("fetch", "library/../deletions.csv", ok=False)


def test_every_change_counts_and_two_archives_stay_here(library: Library) -> None:
    seen: list[str] = []
    for content in (b"1", b"2", b"1"):
        library.write("quyển 2.txt", content)
        library.script("library")
        seen.append(library.archives()[-1])
        time.sleep(1)  # Names count seconds.
    # The third state equals the first, yet the newest archive must be the state of today.
    assert seen[0].split("-")[2] == seen[2].split("-")[2] != seen[1].split("-")[2]
    assert library.archives() == sorted(seen)[-2:]


def test_a_damaged_or_foreign_archive_is_never_handed_out(library: Library) -> None:
    library.script("library")
    (name,) = library.archives()
    path = library.store / name
    good = path.read_bytes()
    path.write_bytes(good[: len(good) // 2] + b"?" + good[len(good) // 2 + 1 :])
    assert library.script("library-restore", ok=False) == b""
    path.write_bytes(good)
    # A whole archive under the name of another state is not that state.
    other = library.store / name.replace(name.split("-")[2], "0123456789abcdef.tar.gpg")
    path.rename(other)
    assert library.script("library-restore", ok=False) == b""
    other.rename(path)
    assert library.script("library-restore", "../backup_key", ok=False) == b""
    library.key.write_text(secrets.token_hex(32) + "\n")
    assert library.script("library-restore", ok=False) == b""
    # What the current key cannot open is no copy: the next pass makes one that it can.
    path.rename(library.store / name.replace("library-20", "library-19"))
    library.script("library")
    assert len(library.archives()) == 2 and library.script("library-restore")


@pytest.mark.parametrize(
    ("case", "why"),
    [
        ("unset", "LIBRARY_DIR"),
        ("missing", "LIBRARY_DIR"),
        ("empty", "holds no file"),
        ("link", "neither a file nor a folder: ./ngoài"),
        ("unreadable", "Permission denied"),
        ("changing", "changed while"),
    ],
)
def test_what_cannot_be_kept_whole_is_refused(
    library: Library, tmp_path: Path, case: str, why: str
) -> None:
    if case == "unset":
        del library.env["LIBRARY_DIR"]
    elif case == "missing":
        library.env["LIBRARY_DIR"] += "x"
    elif case == "empty":
        # An unmounted disk looks like this.
        library.env["LIBRARY_DIR"] += "/Tân Biên/trống"
    elif case == "link":
        (library.folder / "ngoài").symlink_to(tmp_path)
    elif case == "unreadable":
        if os.getuid() == 0:
            pytest.skip("root reads everything")
        (library.folder / "Tân Biên/quyển 1.pdf").chmod(0)
    else:
        # Somebody saves a file after it was counted and before it is packed.
        tools = tmp_path / "bin"
        tools.mkdir()
        (tools / "tar").write_text(
            f'#!/bin/sh\necho more >> "$LIBRARY_DIR/new.txt"\nexec {shutil.which("tar")} "$@"\n'
        )
        (tools / "tar").chmod(0o755)
        library.env["PATH"] = f"{tools}:{library.env['PATH']}"
    library.script("library", ok=False, why=why)
    assert library.archives() == [] and not (library.store / ".library-ok").exists()


def test_the_schedule_goes_on_and_says_so_when_the_library_fails() -> None:
    loop = SCRIPT.read_text().split("\nloop() {")[1].split("\n}")[0]
    assert '"$BASH" "$0" library || log library_failed' in loop


def test_a_library_that_cannot_leave_is_a_failure_that_shows(library: Library) -> None:
    library.script("library")
    case = library.case
    name = case.archive(datetime.now(UTC))
    case.deletions(1)
    (library.store / library.archives()[0]).chmod(0)
    if os.access(library.store / library.archives()[0], os.R_OK):
        pytest.skip("root reads everything")
    case.run("sync", ok=False)
    # The database archive is away all the same, but the report of a complete pass is missing.
    assert case.names("recent") == [name] and not (case.state / "last-ok").exists()
