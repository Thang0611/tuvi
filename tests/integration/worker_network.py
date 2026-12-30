"""Release only the ephemeral bridge of a stopped S00 test project."""

import json
import re
from collections.abc import Callable


def release_network(
    run: Callable[..., str], project: str, *, frontend: bool = False, kind: str = ""
) -> None:
    if not re.fullmatch("tuviqa[0-9a-f]{32}", project):
        raise RuntimeError("Not an isolated test project")
    kind = kind or ("frontend" if frontend else "backend")
    name = project + "_" + kind
    network_id = run("docker", "network", "ls", "--no-trunc", "-q", "--filter", f"name=^{name}$")
    if network_id:
        (network,) = json.loads(run("docker", "network", "inspect", network_id))
        labels = network.get("Labels") or {}
        if (
            network["Name"] != name
            or network["Id"] != network_id
            or network["Scope"] != "local"
            or network["Driver"] != "bridge"
            or labels.get("com.docker.compose.project") != project
            or labels.get("com.docker.compose.network") != kind
            or network["Internal"] is not (not frontend)
            or network["Containers"]
        ):
            raise RuntimeError("Refusing to release a shared or active network")
        run("docker", "network", "rm", network["Id"])
    # Verify independently of the filtered ID lookup, including when it returned nothing.
    if name in run("docker", "network", "ls", "--format", "{{.Name}}").splitlines():
        raise RuntimeError("Test network still exists")
    print(f"Verified absent network {name}", flush=True)
