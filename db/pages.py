"""Publish the information pages in db/pages. Run inside the migration image only.

A page that reads the same as the published one is left alone, so this may run after every update.
Pages are append-only in the database: a change is a new version and the old one stays on record.
"""

import os
import re
import sys
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

FOLDER = Path(__file__).parent / "pages"


def pages(folder: Path = FOLDER) -> dict[str, dict[str, str]]:
    """The first line is the title. An empty line, then the text."""
    found = {}
    for file in sorted(folder.glob("*.md")):
        head, _, body = file.read_text(encoding="utf-8").partition("\n\n")
        title, body = head.removeprefix("# ").strip(), body.strip()
        if not head.startswith("# ") or "\n" in head or not 0 < len(body) <= 20_000:
            raise ValueError(f"Invalid page: {file.name}")
        found[file.stem] = {"title": title, "body": body}
    return found


def publish(
    reviewer: str, folder: Path = FOLDER, *, host: str | None = None, secret: Path | None = None
) -> list[str]:
    password = (secret or Path("/run/secrets/migrator")).read_text(encoding="ascii").strip()
    changed = []
    with psycopg.connect(
        host=host or os.getenv("DB_HOST", "postgres"),
        dbname="tuvi",
        user="tuvi_migrator",
        password=password,
        connect_timeout=5,
    ) as db:
        db.execute("LOCK TABLE tuvi.content_versions IN SHARE ROW EXCLUSIVE MODE")
        for slug, page in pages(folder).items():
            now = db.execute(
                "SELECT payload FROM tuvi.published_content WHERE slug=%s", (slug,)
            ).fetchone()
            if now and now[0] == page:
                continue
            row = db.execute(
                """
                INSERT INTO tuvi.content_versions(slug,version,payload)
                SELECT %s, coalesce(max(version),0)+1, %s FROM tuvi.content_versions WHERE slug=%s
                RETURNING version
                """,
                (slug, Jsonb(page), slug),
            ).fetchone()
            assert row
            db.execute(
                "INSERT INTO tuvi.content_reviews(slug,version,decision,reviewer)"
                " VALUES (%s,%s,'publish',%s)",
                (slug, row[0], reviewer),
            )
            changed.append(f"{slug} {row[0]}")
    return changed


if __name__ == "__main__":
    if len(sys.argv) != 2 or not re.fullmatch(r"[^\n]{3,120}", sys.argv[1]):
        raise SystemExit("Cách dùng: python -m db.pages 'ai cho đăng, theo quyết định nào'")
    print("\n".join(publish(sys.argv[1])) or "Không có trang nào đổi.")
