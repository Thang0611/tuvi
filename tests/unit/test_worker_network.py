import json
from unittest.mock import Mock
from uuid import uuid4

import pytest

from tests.integration.worker_network import release_network


@pytest.mark.parametrize(
    "unsafe",
    [
        "other",
        "active",
        "public",
        "renamed",
        "missing",
        "scope",
        "driver",
        "id",
        "label",
        "retained",
        "unlisted",
        "",
    ],
)
def test_release_only_own_empty_network(unsafe: str) -> None:
    project = "tuviqa" + uuid4().hex
    name = project + "_backend"
    network: dict[str, object] = {
        "Name": name if unsafe != "renamed" else "shared",
        "Id": "other" if unsafe == "id" else "network-id",
        "Scope": "swarm" if unsafe == "scope" else "local",
        "Driver": "overlay" if unsafe == "driver" else "bridge",
        "Containers": {"client": {}} if unsafe == "active" else {},
        "Internal": unsafe != "public",
        "Labels": {
            "com.docker.compose.project": "other" if unsafe == "other" else project,
            "com.docker.compose.network": "other" if unsafe == "label" else "backend",
        },
    }
    run = Mock(
        side_effect=[
            "network-id",
            json.dumps([network]),
            "network-id",
            name if unsafe == "retained" else "",
        ]
    )
    if unsafe == "missing":
        run.side_effect = ["", ""]
    if unsafe == "unlisted":
        run.side_effect = ["", name]
    if unsafe and unsafe != "missing":
        with pytest.raises(RuntimeError):
            release_network(run, project)
    else:
        release_network(run, project)
    if unsafe != "retained" and unsafe:
        assert all("rm" not in call.args for call in run.call_args_list)
    else:
        assert run.call_args_list[-2].args == ("docker", "network", "rm", "network-id")
        assert run.call_args.args[:3] == ("docker", "network", "ls")


def test_invalid_project_is_inert() -> None:
    run = Mock()
    with pytest.raises(RuntimeError):
        release_network(run, "tuvi-local")
    run.assert_not_called()


@pytest.mark.parametrize("internal", [True, False])
def test_isolated_web_bridge(internal: bool) -> None:
    project = "tuviqa" + uuid4().hex
    item = {
        "Name": project + "_frontend",
        "Id": "bridge-id",
        "Driver": "bridge",
        "Scope": "local",
        "Containers": {},
        "Internal": internal,
        "Labels": {"com.docker.compose.project": project, "com.docker.compose.network": "frontend"},
    }
    run = Mock(side_effect=["bridge-id", json.dumps([item]), "bridge-id", ""])
    if internal:
        with pytest.raises(RuntimeError):
            release_network(run, project, frontend=True)
        assert all("rm" not in call.args for call in run.call_args_list)
    else:
        release_network(run, project, frontend=True)
        assert run.call_args_list[-2].args == ("docker", "network", "rm", "bridge-id")
