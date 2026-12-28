"""Safely copy root studio.db into data/studio.db with WAL checkpoint and row-count verification.

Never deletes root studio.db.
"""
from __future__ import annotations

import argparse
import shutil
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE_TABLES = ("jobs", "youtube_channels", "publish_schedules")


def _count_rows(db_path: Path) -> dict[str, int]:
    conn = sqlite3.connect(str(db_path), timeout=10)
    try:
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        return {
            t: int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
            for t in CORE_TABLES
            if t in tables
        }
    finally:
        conn.close()


def migrate_db(src: Path, dst: Path, *, force: bool = False) -> dict[str, int]:
    if not src.is_file():
        raise FileNotFoundError(f"Source database not found: {src}")
    if dst.exists() and not force:
        raise FileExistsError(f"Destination already exists: {dst} (pass --force to overwrite)")

    conn = sqlite3.connect(str(src), timeout=10)
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    finally:
        conn.close()

    src_counts = _count_rows(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    dst_counts = _count_rows(dst)

    if src_counts != dst_counts:
        raise RuntimeError(f"Row-count mismatch after copy: src={src_counts} dst={dst_counts}")
    return dst_counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Safely migrate studio.db to data/studio.db")
    parser.add_argument("--src", type=Path, default=ROOT / "studio.db")
    parser.add_argument("--dst", type=Path, default=ROOT / "data" / "studio.db")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    counts = migrate_db(args.src.resolve(), args.dst.resolve(), force=args.force)
    print(f"[OK] Migrated {args.src} -> {args.dst}")
    for table, count in counts.items():
        print(f"  - {table}: {count} rows (verified)")
    print("[NOTE] Root studio.db was kept untouched as backup.")


if __name__ == "__main__":
    main()
