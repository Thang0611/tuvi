"""Provision a fresh private directory. Never replace credentials on restart."""

import os
import secrets
from pathlib import Path

directory = Path(os.environ.get("TUVI_SECRETS_DIR", ".secrets"))
try:
    directory.mkdir(mode=0o700)
except FileExistsError:
    raise SystemExit(f"{directory} đã tồn tại. Giữ nguyên khóa khi khởi động lại.") from None

# Different container UIDs read individual bind mounts. On the host the
# enclosing 0700 directory limits traversal to the generating user.
for role in (
    "postgres",
    "migrator",
    "api",
    "worker",
    "backup",
    "redis",
    "status_admin",
    "status_viewer",
):
    path = directory / role
    with path.open("x", encoding="ascii") as handle:
        handle.write(secrets.token_hex(32) + "\n")
    path.chmod(0o444)
print(f"Đã tạo tám tệp bí mật tại {directory}.")
