import sys
from pathlib import Path

# tools/ci.py discovers this directory with only tools/ on the import path.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tests.stages.docker_case import DockerCase


class AdminLifecycle(DockerCase):
    stage = "S06"

    def test_releases_and_recovery(self) -> None:
        self.run_case("test_web_docker.py::test_admin_lifecycle", "TUVI_S06_TEST")
