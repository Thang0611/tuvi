"""Grant the first admin role from the server. Run inside the migration image only.

There is no web path to the first admin: whoever can run this already controls the database.
"""

import os
import re
import sys
from pathlib import Path

import psycopg


def grant(email: str, *, host: str | None = None, secret: Path | None = None) -> None:
    password = (secret or Path("/run/secrets/migrator")).read_text(encoding="ascii").strip()
    with psycopg.connect(
        host=host or os.getenv("DB_HOST", "postgres"),
        dbname="tuvi",
        user="tuvi_migrator",
        password=password,
        connect_timeout=5,
    ) as db:
        row = db.execute(
            "SELECT id FROM tuvi.accounts WHERE email=%s AND verified_at IS NOT NULL", (email,)
        ).fetchone()
        if row is None:
            raise SystemExit("Chưa có tài khoản đã xác minh với email này.")
        added = db.execute(
            "INSERT INTO tuvi.staff_roles(account_id,role) VALUES (%s,'admin') "
            "ON CONFLICT DO NOTHING RETURNING role",
            row,
        ).fetchone()
        db.execute(
            "INSERT INTO tuvi.audit_log(action,object,reason) VALUES "
            "('staff.bootstrap',%s,'Cấp từ máy chủ')",
            (str(row[0]),),
        )
    print("Đã cấp vai trò quản trị." if added else "Tài khoản đã là quản trị.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not re.fullmatch(r"[^@\s]{1,64}@[a-z0-9.-]{1,100}", sys.argv[1]):
        raise SystemExit("Cách dùng: python -m db.staff email")
    grant(sys.argv[1])
