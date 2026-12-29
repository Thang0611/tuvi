import sys
from pathlib import Path

# tools/ci.py discovers this directory with only tools/ on the import path.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tests.stages.docker_case import DockerCase


class Platform(DockerCase):
    stage = "S00"

    def test_https_platform(self) -> None:
        self.run_case("test_web_docker.py::test_https_lifecycle", "TUVI_EDGE_TEST")

    def test_probe_delivery(self) -> None:
        self.run_case("test_probe_delivery.py::test_probe_delivery", "TUVI_WORKER_TEST")
