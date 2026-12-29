"""Run the real S00 suites. Keep stdout reserved for the CI receipt."""

import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class Platform(unittest.TestCase):
    def run_case(self, case: str, flag: str) -> None:
        self.assertEqual(
            os.environ.get("TUVI_S00_TEST"), "1", "Local Docker requires TUVI_S00_TEST=1"
        )
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "results.xml"
            env = {
                **os.environ,
                flag: "1",
                "PYTEST_ADDOPTS": "",
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            }
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-qs",
                    "--tb=short",
                    f"--junitxml={report}",
                    "tests/integration/" + case,
                ],
                cwd=ROOT,
                env=env,
                check=True,
                stdout=sys.stderr,
            )
            cases = ET.parse(report).findall(".//testcase")
            self.assertEqual([item.get("name") for item in cases], [case.split("::")[1]])
            self.assertIsNone(cases[0].find("skipped"), "S00 cannot skip integration checks")

    def test_https_platform(self) -> None:
        self.run_case("test_web_docker.py::test_https_lifecycle", "TUVI_EDGE_TEST")

    def test_probe_delivery(self) -> None:
        self.run_case("test_probe_delivery.py::test_probe_delivery", "TUVI_WORKER_TEST")
