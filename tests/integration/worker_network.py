"""Release only the ephemeral bridge of a stopped S00.06 test project."""

import json
import re
from collections.abc import Callable


def release_network(run: Callable[..., str], project: str) -> None:
    if not re.fullmatch("tuviqa[0-9a-f]{32}", project):
        raise RuntimeError("Not an isolated test project")
    name = project + "_backend"
    network_id = run("docker", "network", "ls", "--no-trunc", "-q", "--filter", f"name=^{name}$")
    if not network_id:
        return
    (network,) = json.loads(run("docker", "network", "inspect", network_id))
    labels = network.get("Labels") or {}
    if (
        network["Name"] != name
        or labels.get("com.docker.compose.project") != project
        or labels.get("com.docker.compose.network") != "backend"
        or not network["Internal"]
        or network["Containers"]
    ):
        raise RuntimeError("Refusing to release a shared or active network")
    run("docker", "network", "rm", network["Id"])
