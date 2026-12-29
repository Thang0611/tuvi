"""Run preflight or an actual stage test suite. Signing is external."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import unittest

import tuvi_gate as gate

root=gate.ROOT.parents[1]
plan=gate.load_plan()
parser=argparse.ArgumentParser()
parser.add_argument('stage',nargs='?',choices=[s['id'] for s in plan])
parser.add_argument('--issuer')
parser.add_argument('--run')
args=parser.parse_args()
folder=root/'tests'
if args.stage:
    if not args.run or not args.issuer:
        parser.error('Thiếu --run hoặc --issuer')
    folder=folder/'stages'/args.stage
    if not folder.is_dir():
        parser.error('Chưa có test tích hợp mốc')
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    gate.validate_build(root,sha,True)
suite=unittest.defaultTestLoader.discover(str(folder),pattern='test_*.py' if args.stage else 'test_preflight.py')
result=unittest.TextTestRunner(verbosity=2).run(suite)
if not result.wasSuccessful() or not result.testsRun or result.skipped or result.expectedFailures:
    sys.exit(1)
if args.stage:
    gate.validate_build(root,sha,True)
    print(json.dumps(dict(stage=args.stage,build=sha,issuer=args.issuer,run=args.run,
                          tests=result.testsRun,failures=0,result='PASS')))
