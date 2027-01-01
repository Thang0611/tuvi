import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import quality
import tuvi_gate as gate


class Preparation(unittest.TestCase):
    def test_unapproved_inputs(self):
        for folder, stage, count in [("golden", "S03", 200), ("ai", "S07", 160)]:
            rows = json.loads((Path(__file__).parent / folder / "inputs.json").read_text())
            self.assertEqual(len(rows), count)
            self.assertEqual(len({json.dumps(r["input"], sort_keys=True) for r in rows}), count)
            with self.assertRaises((KeyError, ValueError)):
                quality.benchmark(stage, rows)

    def runner(self, suites, *stages):
        """Run a copy of tools/ci.py in a folder that has only the given stage suites."""
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            (tmp / "tools").mkdir()
            root = gate.ROOT.parents[1]
            for module in ["ci.py", "quality.py", "tuvi_gate.py"]:
                shutil.copy(root / "tools" / module, tmp / "tools")
            for path in ["docs", ".codex"]:
                (tmp / path).symlink_to(root / path)
            for stage, body in suites.items():
                folder = tmp / "tests/stages" / stage
                folder.mkdir(parents=True)
                (folder / "test_case.py").write_text(
                    "import unittest\nclass Case(unittest.TestCase):\n" + body
                )
            return subprocess.run(
                [sys.executable, str(tmp / "tools/ci.py"), *stages], capture_output=True, text=True
            )

    def test_missing_stage_suite(self):
        run = self.runner({}, "S00")
        self.assertEqual(run.returncode, 2)
        self.assertIn("Chưa có test tích hợp", run.stderr)
        self.assertEqual(self.runner({}, "all").returncode, 2)
        self.assertEqual(self.runner({}, "S99").returncode, 2)

    def test_stage_passes_without_receipt(self):
        # No issuer, no run id, no clean commit: the exit code and the summary are the result.
        ok = ' def test_ok(self):\n  import os\n  self.assertEqual(os.environ["TUVI_S00_TEST"],"1")\n'
        run = self.runner({"S00": ok}, "S00")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.splitlines()[0], "S00 ĐẠT · 1 ca")
        self.assertTrue(run.stdout.splitlines()[-1].startswith("ĐẠT ĐỦ · 1 mốc · bản "))
        self.assertNotIn("issuer", run.stdout)

    def test_every_stage_must_pass(self):
        ok = " def test_ok(self):\n  pass\n"
        cases = {
            "lỗi": ' def test_bad(self):\n  self.fail("x")\n',
            "bỏ qua": ' @unittest.skip("x")\n def test_skipped(self):\n  pass\n',
            "không có ca": " pass\n",
        }
        for name, body in cases.items():
            with self.subTest(name):
                run = self.runner({"S00": ok, "S01": body}, "all")
                self.assertEqual(run.returncode, 1)
                self.assertEqual(run.stdout.splitlines()[0], "S00 ĐẠT · 1 ca", run.stderr)
                self.assertTrue(run.stdout.splitlines()[1].startswith("S01 CHƯA ĐẠT"))
                self.assertTrue(run.stdout.splitlines()[-1].startswith("CHƯA ĐẠT · 2 mốc"))
        run = self.runner({"S00": ok, "S01": ok}, "all")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(run.stdout.splitlines()[-1].startswith("ĐẠT ĐỦ · 2 mốc"))

    def test_status_lists_suites(self):
        root = gate.ROOT.parents[1]
        run = subprocess.run(
            [sys.executable, str(root / "tools/tuvi_gate.py"), "status"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        lines = run.stdout.splitlines()
        self.assertEqual(len(lines), 22)
        have = sorted(
            p.name
            for p in (root / "tests/stages").iterdir()
            if p.is_dir() and p.name.startswith("S")
        )
        self.assertEqual(
            [line[:3] for line in lines[:21] if line[4:].startswith(("P0 CÓ", "P1 CÓ", "P2 CÓ"))],
            have,
        )
        self.assertTrue(lines[-1].startswith(f"{len(have)}/21 mốc có bộ thử tích hợp"))
        for retired in ("init", "check"):
            self.assertEqual(
                subprocess.run(
                    [sys.executable, str(root / "tools/tuvi_gate.py"), retired, "S00"],
                    capture_output=True,
                ).returncode,
                2,
            )

    def test_matrix(self):
        plan = gate.load_plan()
        self.assertIn("QA-08", plan[1]["qa"])
        self.assertIn("D10-S20", quality.required(plan[-1]))
        plan[1]["qa"].remove("QA-08")
        with self.assertRaises(ValueError):
            quality.validate_plan(gate.ROOT, plan)

    def test_skills(self):
        root = gate.ROOT.parents[1]
        locks = json.loads((root / "ops/skills.lock.json").read_text())
        installed = json.loads((root / "skills-lock.json").read_text())
        self.assertEqual(installed["version"], 2)
        skills = root / ".agents/skills"
        active = {item["name"] for item in locks if item["group"] == "start"}
        self.assertEqual(len(active), 9)
        self.assertEqual(set(installed["skills"]), active)
        self.assertEqual(len(locks), 12)
        self.assertEqual(len({x["name"] for x in locks}), 12)
        for item in locks:
            self.assertRegex(item["commit"], "^[a-f0-9]{40}$")
            name = item["name"]
            folder = skills / name
            self.assertIn(item["group"], {"start", "later"})
            self.assertIs(item["enabled"], name in active, name)
            self.assertFalse(folder.is_symlink(), name)
            self.assertEqual(folder.exists(), item["enabled"], name)
            if not item["enabled"]:
                continue
            entry = installed["skills"][name]
            self.assertEqual(entry["sourceType"], "github")
            self.assertEqual(entry["source"], item["src"])
            self.assertEqual(entry["commit"], item["commit"])
            upstream_name = name.removeprefix("vercel-")
            self.assertTrue(entry["skillPath"].endswith(f"/{upstream_name}/SKILL.md"))
            header = (folder / "SKILL.md").read_text().split("---", 2)[1]
            self.assertIn(f"name: {name}", header.splitlines())
            # skills-lock.json v2 hashes paths and LF-normalized file contents in byte order.
            digest = hashlib.sha256()
            for path in sorted(folder.rglob("*"), key=lambda p: p.as_posix().encode()):
                self.assertFalse(path.is_symlink(), path)
                if path.is_dir():
                    continue
                self.assertFalse(path.stat().st_mode & 0o111, path)
                data = path.read_bytes().replace(b"\r\n", b"\n")
                digest.update(path.relative_to(folder).as_posix().encode() + b"\0")
                digest.update(str(len(data)).encode() + b"\0" + data)
            self.assertEqual(digest.hexdigest(), entry["computedHash"], name)
        for agent in (root / ".codex/agents").glob("*.toml"):
            self.assertTrue((root / ".claude/agents" / agent.with_suffix(".md").name).exists())

    def test_golden(self):
        answer = dict(calendar="sample", palaces=list(range(1, 13)))
        rows = [
            dict(
                id=str(i),
                source="fixture",
                version="v1",
                expert="test",
                input={"i": i},
                tags="hour sex cuc midnight tet leap period".split(),
                expected=answer,
                actual=answer,
            )
            for i in range(200)
        ]
        quality.benchmark("S03", rows)
        with self.assertRaises(ValueError):
            quality.benchmark("S03", rows[:-1])
        rows[0]["actual"] = {}
        with self.assertRaises(ValueError):
            quality.benchmark("S03", rows)

    def test_ai(self):
        rows = [
            dict(
                id=str(i),
                source="fixture",
                version="v1",
                input={"i": i},
                group="grounded" if i < 100 else "noise" if i < 130 else "missing",
                critical=False,
                answer="sample",
                rubric="sample",
                grades={"a": 4, "b": 5},
            )
            for i in range(160)
        ]
        quality.benchmark("S07", rows)
        rows[0]["critical"] = True
        with self.assertRaises(ValueError):
            quality.benchmark("S07", rows)
        rows[0]["critical"] = False
        for r in rows[:17]:
            r["grades"]["b"] = 3
        with self.assertRaises(ValueError):
            quality.benchmark("S07", rows)
