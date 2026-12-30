"""Chạy tiền kiểm, hoặc bộ thử tích hợp của một hay nhiều mốc.

    tools/ci.py            tiền kiểm công cụ và kế hoạch
    tools/ci.py S02 S03    bộ thử của các mốc nêu tên
    tools/ci.py all        bộ thử của mọi mốc đã có

Mã thoát 0 chỉ khi mọi ca đều đạt. Không có ca, ca lỗi và ca bị bỏ qua đều tính là chưa đạt.
Chủ dự án bỏ biên nhận và chữ ký mốc ngày 30/12/2026: kết quả là mã thoát và dòng tóm tắt.
"""
import argparse
import os
import subprocess
import sys
import unittest

import tuvi_gate as gate

root=gate.ROOT.parents[1]
known=[s['id'] for s in gate.load_plan()]
parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('stages',nargs='*',metavar='mốc',help='Sxx, nhiều mốc, hoặc all. Bỏ trống để chạy tiền kiểm.')
args=parser.parse_args()
suites=root/'tests'/'stages'


def run(folder,pattern):
    suite=unittest.defaultTestLoader.discover(str(folder),pattern=pattern)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    passed=result.wasSuccessful() and result.testsRun and not result.skipped and not result.expectedFailures
    return bool(passed),result.testsRun


def build():
    def git(*command):
        return subprocess.run(['git',*command],cwd=root,text=True,capture_output=True)
    head=git('rev-parse','--short','HEAD')
    if head.returncode:
        return 'không có Git'
    return head.stdout.strip()+(' và thay đổi chưa commit' if git('status','--porcelain').stdout.strip() else '')


if not args.stages:
    sys.exit(0 if run(root/'tests','test_preflight.py')[0] else 1)
stages=[s for s in known if (suites/s).is_dir()] if args.stages==['all'] else args.stages
for stage in stages:
    if stage not in known:
        parser.error('Chọn mã mốc S00 đến S20 hoặc all')
    if not (suites/stage).is_dir():
        parser.error('Chưa có test tích hợp mốc '+stage)
if not stages:
    parser.error('Chưa có test tích hợp mốc')
lines,failed=[],False
for stage in stages:
    if len(stages)>1:
        # One process per stage: suites of different stages may reuse module names.
        child=subprocess.run([sys.executable,__file__,stage],stdout=subprocess.PIPE,text=True)
        passed=child.returncode==0
        lines.append((child.stdout.splitlines() or [stage+' CHƯA ĐẠT · không chạy được'])[0])
    else:
        # Naming a stage on the command line is the opt-in the Docker suites ask for.
        os.environ[f'TUVI_{stage}_TEST']='1'
        passed,count=run(suites/stage,'test_*.py')
        lines.append(f"{stage} {'ĐẠT' if passed else 'CHƯA ĐẠT'} · {count} ca")
    failed|=not passed
print(*lines,sep='\n')
print(('CHƯA ĐẠT' if failed else 'ĐẠT ĐỦ')+f' · {len(stages)} mốc · bản {build()}')
sys.exit(1 if failed else 0)
