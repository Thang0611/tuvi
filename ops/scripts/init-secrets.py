"""Provision private local credentials without replacing existing secrets."""

import argparse
import os
import secrets
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--add-status", action="store_true", help="Extend existing S00.04 secrets")
args = parser.parse_args()
directory = Path(os.environ.get("TUVI_SECRETS_DIR", ".secrets"))
base = ("postgres", "migrator", "api", "worker", "backup", "redis")
monitor = ("status_admin", "status_viewer")
if args.add_status:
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

# Each file is mounted individually for different UIDs. Its parent on the
# host must prevent traversal by other users.
created = 0
for role in monitor if args.add_status else base + monitor:
    path = directory / role
    if path.is_symlink():
        parser.error(f"Từ chối liên kết cho {role}.")
    if args.add_status and path.is_file():
        continue
    with path.open("x", encoding="ascii") as handle:
        handle.write(secrets.token_hex(32) + "\n")
    path.chmod(0o444)
    created += 1
print(f"Đã tạo {created} tệp mới tại {directory}.")
