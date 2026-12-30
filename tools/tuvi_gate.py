"""Kiểm tra kế hoạch 21 mốc và liệt kê bộ thử tích hợp của từng mốc.

Chủ dự án bỏ hồ sơ nghiệm thu có chữ ký và biên nhận mốc ngày 30/12/2026. Một mốc đạt khi
CI và `tools/ci.py Sxx` đều đạt, không bỏ qua ca nào. Chỉ dùng thư viện chuẩn Python 3.10+.
"""
from pathlib import Path
import argparse
import sys
import json
import re
from quality import validate_plan

ROOT = Path(__file__).resolve().parents[1] / "docs" / "tuvi"
SUITES = ROOT.parents[1] / "tests" / "stages"


def load_plan():
    plan = json.loads((ROOT / "plan.json").read_text(encoding="utf8"))
    if not isinstance(plan, list) or len(plan) != 21:
        raise ValueError("Cần đủ 21 mốc")
    phase = None
    req = {}
    for line in (ROOT / "requirements.md").read_text(encoding="utf8").splitlines():
        if line.startswith("## P"):
            phase = line[3:].strip()
        if line.startswith("| FR-"):
            k = line.split("|")[1].strip()
            if k in req:
                raise ValueError(f"Trùng {k} trong ma trận")
            req[k] = phase
    seen = []
    for i, s in enumerate(plan):
        key = f"S{i:02d}"
        prev = plan[i - 1]["id"] if i else None
        expected = "P0" if i <= 10 else "P1" if i <= 15 else "P2"
        if (s["id"], s["previous"], s["phase"]) != (key, prev, expected):
            raise ValueError("Sai thứ tự hoặc giai đoạn " + key)
        flow = (ROOT / "flows" / (key + ".md")).read_text(encoding="utf8")
        if re.findall(r"\*\*(FR-\d\d) ·", flow) != s["requirements"]:
            raise ValueError("Sai danh sách yêu cầu trong " + key)
        for k in s["requirements"]:
            if req.get(k) != expected:
                raise ValueError("Sai giai đoạn " + k)
            seen.append(k)
    if sorted(req) != sorted(seen) or sorted(seen) != [f"FR-{n:02}" for n in range(1, 81)]:
        raise ValueError("Cần đủ FR-01 đến FR-80, mỗi mã đúng một lần")
    validate_plan(ROOT, plan)
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["status"])
    parser.parse_args()
    plan = load_plan()
    count = 0
    for s in plan:
        ready = (SUITES / s["id"]).is_dir()
        count += ready
        print(s["id"], s["phase"], "CÓ BỘ THỬ" if ready else "CHƯA CÓ BỘ THỬ", "·", s["title"])
    print(f"{count}/21 mốc có bộ thử tích hợp · 80 yêu cầu. Chạy tools/ci.py Sxx hoặc tools/ci.py all.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as err:
        print("Không thể kiểm tra kế hoạch.", err, file=sys.stderr)
        sys.exit(2)
