import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import tuvi_gate as gate
import quality


class Preparation(unittest.TestCase):
    def test_unapproved_inputs(self):
        for folder,stage,count in [('golden','S03',200),('ai','S07',160)]:
            rows=json.loads((Path(__file__).parent/folder/'inputs.json').read_text())
            self.assertEqual(len(rows),count)
            self.assertEqual(len({json.dumps(r['input'],sort_keys=True) for r in rows}),count)
            with self.assertRaises((KeyError,ValueError)):
                quality.benchmark(stage,rows)

    def test_missing_stage_suite(self):
        with tempfile.TemporaryDirectory() as d:
            tmp=Path(d)
            (tmp/'tools').mkdir()
            import shutil
            root=gate.ROOT.parents[1]
            shutil.copy(root/'tools/ci.py',tmp/'tools')
            for path in ['docs','.codex']:
                (tmp/path).symlink_to(root/path)
            # Resolve the runner from the fixture and keep its suite absent.
            for module in ['quality.py','tuvi_gate.py']:
                shutil.copy(root/'tools'/module,tmp/'tools')
            run=subprocess.run([sys.executable,str(tmp/'tools/ci.py'),'S00','--issuer','bot','--run','test'],
                               capture_output=True,text=True)
            self.assertEqual(run.returncode,2)
            self.assertIn('Chưa có test tích hợp',run.stderr)

    def test_matrix(self):
        plan=gate.load_plan()
        self.assertIn('QA-08',plan[1]['qa'])
        self.assertIn('D10-S20',quality.required(plan[-1]))
        plan[1]['qa'].remove('QA-08')
        with self.assertRaises(ValueError):
            quality.validate_plan(gate.ROOT,plan)

    def test_skills(self):
        root=gate.ROOT.parents[1]
        locks=json.loads((root/'ops/skills.lock.json').read_text())
        installed = json.loads((root / "skills-lock.json").read_text())
        self.assertEqual(installed["version"], 2)
        skills = root / ".agents/skills"
        active = {item["name"] for item in locks if item["group"] == "start"}
        self.assertEqual(len(active), 9)
        self.assertEqual(set(installed["skills"]), active)
        self.assertEqual(len(locks), 12)
        self.assertEqual(len({x['name'] for x in locks}),12)
        for item in locks:
            self.assertRegex(item['commit'],'^[a-f0-9]{40}$')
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
        for agent in (root/'.codex/agents').glob('*.toml'):
            self.assertTrue((root/'.claude/agents'/agent.with_suffix('.md').name).exists())

    def test_golden(self):
        answer=dict(calendar='sample',palaces=list(range(1,13)))
        rows=[dict(id=str(i),source='fixture',version='v1',expert='test',input={'i':i},
                   tags='hour sex cuc midnight tet leap period'.split(),expected=answer,actual=answer)
              for i in range(200)]
        quality.benchmark('S03',rows)
        with self.assertRaises(ValueError):
            quality.benchmark('S03',rows[:-1])
        rows[0]['actual']={}
        with self.assertRaises(ValueError):
            quality.benchmark('S03',rows)

    def test_ai(self):
        rows=[dict(id=str(i),source='fixture',version='v1',input={'i':i},
                   group='grounded' if i<100 else 'noise' if i<130 else 'missing',
                   critical=False,answer='sample',rubric='sample',grades={'a':4,'b':5})
              for i in range(160)]
        quality.benchmark('S07',rows)
        rows[0]['critical']=True
        with self.assertRaises(ValueError):
            quality.benchmark('S07',rows)
        rows[0]['critical']=False
        for r in rows[:17]:
            r['grades']['b']=3
        with self.assertRaises(ValueError):
            quality.benchmark('S07',rows)

    def test_signed_stage(self):
        stage=gate.load_plan()[0]
        with tempfile.TemporaryDirectory() as temp:
            tmp=Path(temp)
            repo=tmp/'repo'
            repo.mkdir()
            def run(*cmd):
                return subprocess.check_output(cmd,cwd=repo,stderr=subprocess.PIPE,text=True).strip()
            run('git','init','-q')
            run('git','-c','user.name=test','-c','user.email=test@example.invalid',
                'commit','-qm','fixture','--allow-empty')
            sha=run('git','rev-parse','HEAD')
            folder=tmp/'S00'
            folder.mkdir()
            def sign(f,role):
                key=tmp/(role+'.key')
                run('ssh-keygen','-q','-t','ed25519','-N','','-f',str(key))
                (tmp/role).write_text('tester '+Path(str(key)+'.pub').read_text())
                run('ssh-keygen','-Y','sign','-f',str(key),'-n','tuvi-'+role,str(f))
            data=gate.template(stage)
            data.update(build=sha,author='builder',reviewer='tester',blocking_issues=0,decision='APPROVED')
            for k,ch in data['checks'].items():
                f=folder/k
                if k.startswith('ui_'):
                    image=Image.new('RGB',(int(k[3:]),30))
                    image.putpixel((0,0),(255,255,255))
                    image.save(f,format='PNG')
                elif k in ('ci','D01'):
                    f.write_text(json.dumps(dict(stage='S00',build=sha,id=k,status='APPROVED',
                        approver='tester',choice='local',reason='test',rollback='restore',
                        date='2026-12-29',result='PASS',tests=1,failures=0,run='test',issuer='tester')))
                    sign(f,k)
                else:
                    f.write_text('synthetic report '+k)
                ch.update(status='PASS',build=sha,evidence=k,note='test result',
                          sha256=hashlib.sha256(f.read_bytes()).hexdigest())
            review=folder/'review.json'
            review.write_text(json.dumps(data))
            sign(review,'review')
            with patch.object(gate,'BASE',tmp),patch.object(gate,'ROOT',repo),patch.dict(os.environ,TUVI_TRUST=temp):
                self.assertEqual(gate.inspect(stage,True),[])
                (repo/'dirty').touch()
                self.assertTrue(gate.inspect(stage,True))
                (repo/'dirty').unlink()
                for name in ('ci.sig','D01.sig','review.json.sig','api','ui_360'):
                    file=folder/name
                    original=file.read_bytes()
                    file.write_bytes(b'invalid')
                    self.assertTrue(gate.inspect(stage,True),name)
                    file.write_bytes(original)
                data['reviewer']='builder'
                review.write_text(json.dumps(data))
                self.assertIn('Cần người duyệt độc lập',gate.inspect(stage))
