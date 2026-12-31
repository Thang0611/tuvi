import sys
from pathlib import Path

# tools/ci.py discovers this directory with only tools/ on the import path.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tests.stages.docker_case import DockerCase


class ReadingLifecycle(DockerCase):
    stage = "S07"

    def test_knowledge_overview_and_readings(self) -> None:
        self.run_case("test_web_docker.py::test_reading_lifecycle", "TUVI_S07_TEST")
