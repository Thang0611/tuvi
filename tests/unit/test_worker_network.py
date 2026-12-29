import json
from unittest.mock import Mock
from uuid import uuid4

import pytest

from tests.integration.worker_network import release_network


@pytest.mark.parametrize("unsafe", ["other", "active", "public", "renamed", "missing", ""])
def test_release_only_own_empty_network(unsafe: str) -> None:
    project = "tuviqa" + uuid4().hex
    name = project + "_backend"
    network = {
        "Name": name if unsafe != "renamed" else "shared",
        "Id": "network-id",
        "Containers": {"client": {}} if unsafe == "active" else {},
        "Internal": unsafe != "public",
        "Labels": {
            "com.docker.compose.project": "other" if unsafe == "other" else project,
            "com.docker.compose.network": "backend",
        },
    }
    run = Mock(side_effect=["network-id", json.dumps([network]), "network-id"])
    if unsafe == "missing":
        run.side_effect = [""]
    if unsafe and unsafe != "missing":
        with pytest.raises(RuntimeError):
            release_network(run, project)
    else:
        release_network(run, project)
    if unsafe:
        assert all("rm" not in call.args for call in run.call_args_list)
    else:
        assert run.call_args.args == ("docker", "network", "rm", "network-id")
