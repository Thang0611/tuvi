"""Provision private local credentials without replacing existing secrets."""

import argparse
import hmac
import os
import re
import secrets
import sys
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
upgrade = parser.add_mutually_exclusive_group()
upgrade.add_argument("--add-status", action="store_true", help="Extend existing S00.04 secrets")
upgrade.add_argument(
    "--add-s05",
    action="store_true",
    help="Add a dedicated profile key to an existing local/test project",
)
upgrade.add_argument(
    "--add-s06",
    action="store_true",
    help="Add the backup encryption key to an existing local/test project",
)
upgrade.add_argument(
    "--add-s07",
    action="store_true",
    help="Derive the key of AI readings from the profile key of an existing project",
)
upgrade.add_argument(
    "--add-s08",
    action="store_true",
    help="Add the key of tickets to an existing project",
)
upgrade.add_argument(
    "--add-writer",
    action="store_true",
    help="Keep the key of the AI provider, read from standard input",
)
upgrade.add_argument(
    "--add-s09",
    action="store_true",
    help="Derive the key of the shop and draw the secret the payment gateway signs with",
)
upgrade.add_argument(
    "--add-sepay",
    action="store_true",
    help="Keep the API token of the payment gateway, read from standard input",
)
upgrade.add_argument(
    "--add-s10",
    action="store_true",
    help="Derive the keys of reports and of mail from the profile key of an existing project",
)
upgrade.add_argument(
    "--add-mail",
    action="store_true",
    help="Keep the password of the mail server, read from standard input",
)
upgrade.add_argument(
    "--add-google",
    action="store_true",
    help="Keep the client secret of signing in with Google, read from standard input",
)
args = parser.parse_args()
directory = Path(os.environ.get("TUVI_SECRETS_DIR", ".secrets"))
base = ("postgres", "migrator", "api", "worker", "backup", "redis")
monitor = ("status_admin", "status_viewer")
added = (
    args.add_status
    or args.add_s05
    or args.add_s06
    or args.add_s07
    or args.add_s08
    or args.add_writer
    or args.add_s09
    or args.add_sepay
    or args.add_s10
    or args.add_mail
    or args.add_google
)
if added:
    if (
        directory.is_symlink()
        or not directory.is_dir()
        or directory.stat().st_mode & 0o077
        or directory.stat().st_uid != os.getuid()
    ):
        parser.error("Cần thư mục riêng của người dùng hiện tại (0700).")
    for role in base:
        path = directory / role
        if path.is_symlink() or not path.is_file():
            parser.error(f"Thiếu tệp gốc hợp lệ cho {role}.")
else:
    try:
        directory.mkdir(mode=0o700)
    except FileExistsError:
        parser.error("Thư mục đã tồn tại. Chỉ dùng --add-status để nâng cấp S00.04.")

given = {}
if args.add_s07 or args.add_s09 or args.add_s10:
    # A worker must not hold the key of profiles, only one that follows from it.
    derived = {"reading_key": b"tuvi readings v1"}
    if args.add_s09:
        derived = {"shop_key": b"tuvi shop v1"}
    elif args.add_s10:
        derived = {"report_key": b"tuvi reports v1", "mail_key": b"tuvi mail v1"}
    path = directory / "profile_key"
    profile_key = path.read_text(encoding="ascii").strip() if path.is_file() else ""
    if not re.fullmatch("[a-f0-9]{64}", profile_key):
        parser.error("Thiếu profile_key hợp lệ. Chạy --add-s05 trước.")
    for name, label in derived.items():
        given[name] = hmac.new(bytes.fromhex(profile_key), label, "sha256").hexdigest()
        path = directory / name
        if path.is_file() and path.read_text(encoding="ascii").strip() != given[name]:
            parser.error(f"{name} không khớp profile_key. Kiểm tra lại trước khi thay.")

if args.add_mail:
    given["mail_password"] = sys.stdin.read(1000).strip()
    if not re.fullmatch("[!-~]{8,200}", given["mail_password"]):
        parser.error("Đưa mật khẩu máy chủ thư qua đầu vào chuẩn, một dòng.")
    path = directory / "mail_password"
    if path.is_file() and path.read_text(encoding="ascii").strip() != given["mail_password"]:
        parser.error("Đã có mail_password khác. Xóa tệp cũ rồi chạy lại nếu muốn thay.")

if args.add_google:
    given["google_secret"] = sys.stdin.read(1000).strip()
    if not re.fullmatch("[!-~]{8,200}", given["google_secret"]):
        parser.error("Đưa mã bí mật của ứng dụng Google qua đầu vào chuẩn, một dòng.")
    path = directory / "google_secret"
    if path.is_file() and path.read_text(encoding="ascii").strip() != given["google_secret"]:
        parser.error("Đã có google_secret khác. Xóa tệp cũ rồi chạy lại nếu muốn thay.")

if args.add_writer:
    given["writer_key"] = sys.stdin.read(1000).strip()
    if not re.fullmatch("[!-~]{20,300}", given["writer_key"]):
        parser.error("Đưa khóa của nhà cung cấp AI qua đầu vào chuẩn, một dòng.")
    path = directory / "writer_key"
    if path.is_file() and path.read_text(encoding="ascii").strip() != given["writer_key"]:
        parser.error("Đã có writer_key khác. Xóa tệp cũ rồi chạy lại nếu muốn thay.")

if args.add_sepay:
    given["sepay_token"] = sys.stdin.read(1000).strip()
    if not re.fullmatch("[A-Za-z0-9]{64}", given["sepay_token"]):
        parser.error("Đưa mã API của SePay, 64 chữ và số, qua đầu vào chuẩn, một dòng.")
    path = directory / "sepay_token"
    if path.is_file() and path.read_text(encoding="ascii").strip() != given["sepay_token"]:
        parser.error("Đã có sepay_token khác. Xóa tệp cũ rồi chạy lại nếu muốn thay.")

# Each file is mounted individually for different UIDs. Its parent on the
# host must prevent traversal by other users.
created = 0
roles = (
    monitor
    if args.add_status
    else ("profile_key",)
    if args.add_s05
    else ("backup_key",)
    if args.add_s06
    else ("reading_key",)
    if args.add_s07
    else ("ticket_key",)
    if args.add_s08
    else ("writer_key",)
    if args.add_writer
    else ("shop_key", "sepay_webhook")
    if args.add_s09
    else ("sepay_token",)
    if args.add_sepay
    else ("report_key", "mail_key")
    if args.add_s10
    else ("mail_password",)
    if args.add_mail
    else ("google_secret",)
    if args.add_google
    else base + monitor
)
for role in roles:
    path = directory / role
    if path.is_symlink():
        parser.error(f"Từ chối liên kết cho {role}.")
    if added and path.is_file():
        continue
    with path.open("x", encoding="ascii") as handle:
        handle.write(given.get(role, secrets.token_hex(32)) + "\n")
    path.chmod(0o444)
    created += 1
print(f"Đã tạo {created} tệp mới tại {directory}.")
