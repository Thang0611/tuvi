"""The end of a stage run. A passed run removes what it created, a failed one keeps it all."""

import json
import os
import re
import shutil
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

from tests.integration.worker_network import release_network

ROOT = Path(__file__).resolve().parents[2]
LABEL = "com.docker.compose.project"
NAMES = {
    "container": ("-a", "--format", "{{.Names}}"),
    "network": ("--format", "{{.Name}}"),
    "volume": ("--format", "{{.Name}}"),
    "image": ("--format", "{{.Repository}}:{{.Tag}}"),
}


@contextmanager
def isolated_project() -> Iterator[str]:
    """Name one run. If it fails, say under which name everything is kept."""
    project = "tuviqa" + uuid4().hex
    try:
        yield project
    except BaseException:
        print(f"FAILED, kept for inspection: {project}", flush=True)
        raise


def remove_project(
    run: Callable[..., str], project: str, config: dict[str, Any], folder: Path
) -> None:
    """Remove the stopped project `config` describes. Check all of it before removing any of it."""
    if not re.fullmatch("tuviqa[0-9a-f]{32}", project):
        raise RuntimeError("Not an isolated test project")
    if (
        folder.parent != ROOT
        or not folder.name.startswith(f".secrets-{project}-")
        or folder.is_symlink()
        or not folder.is_dir()
    ):
        raise RuntimeError("Not the secrets folder of this run")
    if os.getenv("TUVI_KEEP") == "1":
        print(f"TUVI_KEEP=1, kept: {project}", flush=True)
        return

    def names(kind: str, *filters: str) -> list[str]:
        return run("docker", kind, "ls", *NAMES[kind], *filters).splitlines()

    own = ("--filter", f"label={LABEL}={project}")
    containers = names("container", *own)
    for item in json.loads(run("docker", "container", "inspect", *containers)):
        if item["Config"]["Labels"].get(LABEL) != project or item["State"]["Running"]:
            raise RuntimeError("Refusing to remove a shared or running container")
    # The data outlived its containers up to here. Only now may it go.
    volumes = names("volume", *own)
    if not {item["name"] for item in config["volumes"].values()} <= set(volumes) or not all(
        name.startswith(project + "_") for name in volumes
    ):
        raise RuntimeError("The volumes are not those of this run")
    images = names("image", "--filter", f"reference={project}-*")
    if not images or not all(name.startswith(project + "-") for name in images):
        raise RuntimeError("The images are not those of this run")

    run("docker", "container", "rm", "--volumes", *containers)
    for key, item in config["networks"].items():
        release_network(run, project, frontend=not item.get("internal"), kind=key)
    run("docker", "volume", "rm", *volumes)
    run("docker", "image", "rm", *images)
    # Verify without the filters used above.
    left = [name for kind in NAMES for name in names(kind) if project in name]
    if left:
        raise RuntimeError(f"Still there: {left}")
    shutil.rmtree(folder)
    print(
        f"Removed {project}: {len(containers)} containers, {len(volumes)} volumes, "
        f"{len(images)} images, its networks and its secrets",
        flush=True,
    )
