import sys
from pathlib import Path

# tools/ci.py discovers this directory with only tools/ on the import path.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tests.stages.docker_case import DockerCase


class AccountLifecycle(DockerCase):
    stage = "S05"

    def test_accounts_and_profiles(self) -> None:
        self.run_case("test_web_docker.py::test_account_lifecycle", "TUVI_S05_TEST")
