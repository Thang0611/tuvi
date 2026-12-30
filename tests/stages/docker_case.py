"""Run the real Docker suites. Test output goes to stderr, the runner prints the summary."""

import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DockerCase(unittest.TestCase):
    stage: str

    def run_case(self, case: str, flag: str) -> None:
        self.assertEqual(
            os.environ.get(f"TUVI_{self.stage}_TEST"),
            "1",
            f"Local Docker requires TUVI_{self.stage}_TEST=1",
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
            self.assertIsNone(cases[0].find("skipped"), "Stage cannot skip integration checks")
