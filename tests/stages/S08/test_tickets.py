import sys
from pathlib import Path

# tools/ci.py discovers this directory with only tools/ on the import path.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tests.stages.docker_case import DockerCase


class TicketLifecycle(DockerCase):
    stage = "S08"

    def test_reports_and_tickets(self) -> None:
        self.run_case("test_web_docker.py::test_ticket_lifecycle", "TUVI_S08_TEST")
