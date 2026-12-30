"""Provision private local credentials without replacing existing secrets."""

import argparse
import os
import secrets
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
args = parser.parse_args()
directory = Path(os.environ.get("TUVI_SECRETS_DIR", ".secrets"))
base = ("postgres", "migrator", "api", "worker", "backup", "redis")
monitor = ("status_admin", "status_viewer")
added = args.add_status or args.add_s05 or args.add_s06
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
    else base + monitor
)
for role in roles:
    path = directory / role
    if path.is_symlink():
        parser.error(f"Từ chối liên kết cho {role}.")
    if added and path.is_file():
        continue
    with path.open("x", encoding="ascii") as handle:
        handle.write(secrets.token_hex(32) + "\n")
    path.chmod(0o444)
    created += 1
print(f"Đã tạo {created} tệp mới tại {directory}.")
