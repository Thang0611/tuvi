"""A passed stage run removes what it made, and nothing that belongs to anybody else."""

import json
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from tests.integration import cleanup

PROJECT = "tuviqa" + uuid4().hex
OTHER = "tuviqa" + uuid4().hex
LABEL = "com.docker.compose.project"
CONFIG = {
    "networks": {"backend": {"internal": True}, "frontend": {}},
    "volumes": {key: {"name": f"{PROJECT}_{key}"} for key in ("pgdata", "redisdata")},
}


class Docker:
    """Just enough of the command line, with the things of other projects next to ours."""

    def __init__(self) -> None:
        self.stuck = ""
        self.removed: list[str] = []
        self.things: dict[str, dict[str, dict[str, Any]]] = {
            kind: {} for kind in ("container", "network", "volume", "image")
        }
        for project in (PROJECT, OTHER, "shop"):
            labels = {LABEL: project}
            for name in ("api-1", "postgres-1"):
                self.things["container"][f"{project}-{name}"] = {
                    "Config": {"Labels": labels},
                    "State": {"Running": False},
                }
            for key in ("backend", "frontend"):
                self.things["network"][f"{project}_{key}"] = {
                    "Scope": "local",
                    "Driver": "bridge",
                    "Internal": key == "backend",
                    "Containers": {},
                    "Labels": {**labels, "com.docker.compose.network": key},
                }
            for key in ("pgdata", "redisdata"):
                self.things["volume"][f"{project}_{key}"] = {"Labels": labels}
            for name in ("api:latest", "api:unready", "worker:local"):
                self.things["image"][f"{project}-{name}"] = {}
        self.things["image"]["postgres:17-bookworm"] = {}

    def __call__(self, *args: str) -> str:
        assert args[0] == "docker"
        kind, action, *rest = args[1:]
        things = self.things[kind]
        if action == "ls":
            names = list(things)
            if "--filter" in rest:
                key, _, value = rest[rest.index("--filter") + 1].partition("=")
                if key == "name":
                    names = [n for n in names if n == value.removeprefix("^").removesuffix("$")]
                elif key == "reference":
                    names = [n for n in names if fnmatchcase(n.split(":")[0], value)]
                else:
                    assert key == "label"
                    label, _, wanted = value.partition("=")
                    names = [n for n in names if self.labels(kind, n).get(label) == wanted]
            return "\n".join(names)
        names = [item for item in rest if not item.startswith("-")]
        if action == "inspect":
            return json.dumps([{"Name": n, "Id": n, **things[n]} for n in names])
        assert action == "rm" and names and "-f" not in rest and "--force" not in rest
        for name in names:
            self.removed.append(name)
            if name != self.stuck:
                del things[name]
        return ""

    def labels(self, kind: str, name: str) -> dict[str, str]:
        thing = self.things[kind][name]
        found: dict[str, str] = thing.get("Config", thing).get("Labels", {})
        return found

    def names(self) -> set[str]:
        return {name for things in self.things.values() for name in things}


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(cleanup, "ROOT", tmp_path)
    monkeypatch.delenv("TUVI_KEEP", raising=False)
    for project in (PROJECT, OTHER):
        secrets = tmp_path / f".secrets-{project}-abc" / "secrets"
        secrets.mkdir(parents=True)
        (secrets / "redis").write_text("made up")
    return tmp_path / f".secrets-{PROJECT}-abc"


def test_passed_run_removes_exactly_its_own(folder: Path) -> None:
    docker = Docker()
    before = docker.names()
    cleanup.remove_project(docker, PROJECT, CONFIG, folder)
    assert before - docker.names() == {name for name in before if PROJECT in name}
    assert sorted(docker.removed) == sorted(name for name in before if PROJECT in name)
    assert [item.name for item in folder.parent.iterdir()] == [f".secrets-{OTHER}-abc"]


def test_kept_on_request(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("TUVI_KEEP", "1")
    docker = Docker()
    cleanup.remove_project(docker, PROJECT, CONFIG, folder)
    assert docker.removed == [] and folder.is_dir()
    assert PROJECT in capsys.readouterr().out


@pytest.mark.parametrize(
    "unsafe", ["project", "folder", "link", "lost", "label", "extra", "running", "no-image"]
)
def test_refuses_before_removing_anything(unsafe: str, folder: Path) -> None:
    docker = Docker()
    project = "tuvi-local" if unsafe == "project" else PROJECT
    volume = docker.things["volume"]
    if unsafe == "folder":
        folder = folder.with_name(f".secrets-{OTHER}-abc")
    if unsafe == "link":
        folder.rename(folder.with_name("moved"))
        folder.symlink_to("moved")
    if unsafe == "lost":
        del volume[f"{PROJECT}_pgdata"]
    if unsafe == "label":
        volume[f"{PROJECT}_pgdata"] = {"Labels": {LABEL: OTHER}}
    if unsafe == "extra":
        volume["shared"] = {"Labels": {LABEL: PROJECT}}
    if unsafe == "running":
        docker.things["container"][f"{PROJECT}-api-1"]["State"]["Running"] = True
    if unsafe == "no-image":
        for name in [name for name in docker.things["image"] if PROJECT in name]:
            del docker.things["image"][name]
    with pytest.raises(RuntimeError):
        cleanup.remove_project(docker, project, CONFIG, folder)
    assert docker.removed == [] and folder.exists()


@pytest.mark.parametrize("name", ["-api-1", "_backend", "_pgdata", "-api:unready"])
def test_leftover_fails_the_run_and_keeps_the_secrets(name: str, folder: Path) -> None:
    docker = Docker()
    docker.stuck = PROJECT + name
    with pytest.raises(RuntimeError):
        cleanup.remove_project(docker, PROJECT, CONFIG, folder)
    assert folder.is_dir()


def test_failed_run_prints_its_name(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(AssertionError), cleanup.isolated_project() as project:
        raise AssertionError
    assert project in capsys.readouterr().out
    with cleanup.isolated_project() as second:
        pass
    assert second != project and second not in capsys.readouterr().out
