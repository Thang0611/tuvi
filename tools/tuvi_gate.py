"""Kiểm tra hồ sơ từng mốc Tử Vi AI. Chỉ dùng thư viện chuẩn Python 3.10+."""
from pathlib import Path
import argparse
import sys
import json
import re
import hashlib
import subprocess
from quality import required as extra_checks, validate_build, validate_file, validate_plan, verify

ROOT = Path(__file__).resolve().parents[1] / "docs" / "tuvi"
BASE = ROOT / "evidence"
CORE = ["ui_360", "ui_390", "ui_768", "ui_1440", "api", "data", "permissions",
        "failure_recovery", "e2e", "performance", "rollback", "review"]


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


def template(s):
    result = dict(stage=s["id"], build="", author="", reviewer="", decision="PENDING",
                blocking_issues=None, checks={k: dict(status="PENDING", build="", evidence="", sha256="", note="")
                                             for k in CORE + s["requirements"] + extra_checks(s)})

    if "benchmark" in result["checks"]:
        result["checks"]["benchmark"]["expert"] = ""
    return result


def folder(s):
    path = BASE / s["id"]
    if BASE.is_symlink() or path.is_symlink() or (path / "review.json").is_symlink():
        raise ValueError("Thư mục hoặc tệp duyệt là liên kết")
    return path


def filled(v):
    return isinstance(v, str) and v.strip().casefold() not in {"", "todo", "pending", "n/a", "tbd", "-"}


def inspect(s, current=False):
    path = folder(s)
    file = path / "review.json"
    if not file.is_file():
        return ["Chưa có hồ sơ"]
    try:
        data = json.loads(file.read_text(encoding="utf8"))
    except (OSError, ValueError):
        return ["Không đọc được review.json"]
    if not isinstance(data, dict) or data.get("stage") != s["id"]:
        return ["Sai mã mốc"]
    errors = []
    for k in ["build", "author", "reviewer"]:
        if not filled(data.get(k)):
            errors.append("Thiếu " + k)
    if str(data.get("author")).strip().casefold() == str(data.get("reviewer")).strip().casefold():
        errors.append("Cần người duyệt độc lập")
    if data.get("decision") != "APPROVED":
        errors.append("Chưa duyệt")
    if type(data.get("blocking_issues")) is not int or data["blocking_issues"] != 0:
        errors.append("Chưa xác nhận hết lỗi chặn")
    checks = data.get("checks")
    required = template(s)["checks"]
    if not isinstance(checks, dict) or set(checks) != set(required):
        return errors + ["Thiếu hoặc thừa mục kiểm tra"]
    images = set()
    for key, check in checks.items():
        if not isinstance(check, dict) or check.get("status") != "PASS":
            errors.append(key + " chưa đạt")
            continue
        if not filled(check.get("note")) or check.get("build") != data.get("build"):
            errors.append(key + " thiếu kết quả hoặc khác bản chạy")
        src = check.get("evidence")
        if not filled(src) or Path(src).is_absolute() or ".." in Path(src).parts:
            errors.append(key + " thiếu đường dẫn tương đối hợp lệ")
            continue
        try:
            f = (path / src).resolve(strict=True)
            if not f.is_relative_to(path.resolve()) or f.samefile(file) or not f.is_file() or f.stat().st_size == 0:
                raise ValueError
            validate_file(f,key,check,data)
            if key.startswith("ui_"):
                buf = f.read_bytes()
                if (len(buf) < 33 or buf[:8] != b"\x89PNG\r\n\x1a\n" or buf[12:16] != b"IHDR"
                        or int.from_bytes(buf[16:20], "big") != int(key[3:]) or hashlib.sha256(buf).digest() in images):
                    raise ValueError
                images.add(hashlib.sha256(buf).digest())
        except (RuntimeError, OSError, ValueError, KeyError, TypeError, SyntaxError, subprocess.SubprocessError) as exc:
            errors.append(key + " bằng chứng không hợp lệ " + type(exc).__name__)
    if not errors:
        try:
            validate_build(ROOT,data["build"],current)
            verify(file,data["reviewer"],"review")
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
            errors.append("Kiểm tra lại Git, TUVI_TRUST và chữ ký review")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["status", "init", "check"])
    parser.add_argument("stage", nargs="?")
    args = parser.parse_args()
    plan = load_plan()
    stages = {s["id"]: s for s in plan}
    if args.action == "status":
        if args.stage:
            parser.error("status không nhận mã mốc")
        count = 0
        for i, s in enumerate(plan):
            errors = inspect(s)
            state = "CHỜ MỐC TRƯỚC" if i > count else "ĐỦ HỒ SƠ" if not errors else errors[0]
            print(s["id"], s["phase"], state, "·", s["title"])
            if i == count and not errors:
                count += 1
        print(f"{count}/21 mốc đủ hồ sơ theo thứ tự · 80 yêu cầu")
        return 0
    if args.stage not in stages:
        parser.error("Chọn mã mốc S00 đến S20")
    s = stages[args.stage]
    if args.action == "init":
        path = folder(s)
        path.mkdir(parents=True, exist_ok=True)
        with (path / "review.json").open("x", encoding="utf8") as out:
            json.dump(template(s), out, indent=2, ensure_ascii=False)
        print(path / "review.json")
        return 0
    for current in plan:
        errors = inspect(current, current==s)
        if errors:
            print(current["id"], *errors, sep="\n- ")
            return 1
        if current["id"] == args.stage:
            break
    print(args.stage, "đủ hồ sơ theo thứ tự. Người phụ trách quyết định phát hành.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as err:
        print("Không thể kiểm tra hoặc khởi tạo hồ sơ.", err, file=sys.stderr)
        sys.exit(2)
