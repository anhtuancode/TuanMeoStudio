"""Unit tests for structural hygiene changes: DB path fallback, slug cap, render lock, migration."""
from __future__ import annotations

import os
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.paths import StudioPaths, get_db_path
from render_short import render_lock
from scripts.migrate_db_to_data import migrate_db
from style_presets import slugify_vi


class TestStructuralHygiene(unittest.TestCase):
    def test_get_db_path_priority_and_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            # 1. Neither exists -> defaults to data/studio.db
            self.assertEqual(get_db_path(base), base.resolve() / "data" / "studio.db")

            # 2. Only root studio.db exists -> safe fallback to root studio.db
            root_db = base / "studio.db"
            root_db.write_bytes(b"root")
            self.assertEqual(get_db_path(base), root_db.resolve())

            # 3. Both exist -> prefers data/studio.db
            data_db = base / "data" / "studio.db"
            data_db.parent.mkdir(parents=True, exist_ok=True)
            data_db.write_bytes(b"data")
            self.assertEqual(get_db_path(base), data_db.resolve())

            # 4. StudioPaths on isolated root ignores global STUDIO_DB_PATH
            with patch.dict(os.environ, {"STUDIO_DB_PATH": "custom/override.db"}):
                self.assertEqual(StudioPaths(base).db_path, data_db.resolve())
                self.assertEqual(get_db_path(None), (ROOT / "custom" / "override.db").resolve())

    def test_slugify_vi_caps_long_vietnamese_titles_and_dedups(self):
        title_a = (
            "Tòa nhà 200 triệu bảng vừa xây xong ở trung tâm London đã bắn tia nắng làm chảy nhựa "
            "siêu xe hạng sang đỗ ngay bên kia đường khiến cả thành phố sửng sốt phần một"
        )
        title_b = (
            "Tòa nhà 200 triệu bảng vừa xây xong ở trung tâm London đã bắn tia nắng làm chảy nhựa "
            "siêu xe hạng sang đỗ ngay bên kia đường khiến cả thành phố sửng sốt phần hai"
        )
        self.assertGreater(len(title_a), 100)
        slug_a = slugify_vi(title_a)
        slug_b = slugify_vi(title_b)

        for slug in (slug_a, slug_b):
            self.assertLessEqual(len(slug), 40)
            self.assertRegex(slug, r"^[a-z0-9][a-z0-9_]*$")
            self.assertFalse(slug.endswith("_"))
        self.assertNotEqual(slug_a, slug_b)

        dup = slugify_vi(title_a, existing_slugs={slug_a})
        self.assertNotEqual(dup, slug_a)
        self.assertLessEqual(len(dup), 40)
        self.assertTrue(dup.endswith("_2"))

    def test_render_lock_keeps_engine_and_remotion_clean(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d)
            with render_lock(proj):
                self.assertTrue((proj / ".render.lock").is_file())
        with render_lock(ROOT / "remotion"):
            self.assertFalse((ROOT / "remotion" / ".render.lock").exists())
        with render_lock(ROOT / "engine"):
            self.assertFalse((ROOT / "engine" / ".render.lock").exists())

    def test_migrate_db_to_data_preserves_source_and_verifies_counts(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            src = base / "studio.db"
            dst = base / "data" / "studio.db"
            conn = sqlite3.connect(str(src))
            conn.execute("CREATE TABLE jobs (id TEXT PRIMARY KEY)")
            conn.execute("CREATE TABLE youtube_channels (id TEXT PRIMARY KEY)")
            conn.execute("CREATE TABLE publish_schedules (id TEXT PRIMARY KEY)")
            conn.execute("INSERT INTO jobs VALUES ('j1'), ('j2')")
            conn.execute("INSERT INTO youtube_channels VALUES ('UC1')")
            conn.commit()
            conn.close()

            counts = migrate_db(src, dst)
            self.assertEqual(counts, {"jobs": 2, "youtube_channels": 1, "publish_schedules": 0})
            self.assertTrue(src.is_file())
            self.assertTrue(dst.is_file())
            with self.assertRaises(FileExistsError):
                migrate_db(src, dst)

    def test_engine_directory_contains_no_node_or_ts_files(self):
        engine_dir = ROOT / "engine"
        bad = [
            p.name
            for p in engine_dir.iterdir()
            if p.name in {"node_modules", "package.json", "package-lock.json", "remotion.config.ts", "tsconfig.json"}
            or p.suffix in {".ts", ".tsx", ".js"}
        ]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
