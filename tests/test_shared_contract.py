"""Verify /shared Single Source of Truth (SSOT) parity across web/, website/, and Python."""
from __future__ import annotations

import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARED_DIR = ROOT / "shared"
TARGETS = [
    ROOT / "web" / "src" / "generated" / "shared",
    ROOT / "website" / "src" / "generated" / "shared",
]
FILES = ("tokens.css", "skills.catalog.json", "contract.ts")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SharedContractTests(unittest.TestCase):
    def test_generated_shared_files_match_sha256(self) -> None:
        for fname in FILES:
            src = SHARED_DIR / fname
            self.assertTrue(src.is_file(), f"Missing canonical shared file: {src}")
            expected = _sha256(src)
            for target_dir in TARGETS:
                dst = target_dir / fname
                self.assertTrue(dst.is_file(), f"Missing synced file: {dst}")
                self.assertEqual(
                    _sha256(dst),
                    expected,
                    f"Drift detected in {dst}. Run `node scripts/sync_shared.mjs`.",
                )

    def test_sync_script_check_mode_exits_zero(self) -> None:
        res = subprocess.run(
            ["node", str(ROOT / "scripts" / "sync_shared.mjs"), "--check"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_skills_catalog_schema_and_routes(self) -> None:
        data = json.loads((SHARED_DIR / "skills.catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(data.get("version"), 1)
        skills = data.get("skills")
        self.assertIsInstance(skills, list)
        self.assertGreaterEqual(len(skills), 5)
        seen: set[str] = set()
        for sk in skills:
            sid = sk["id"]
            self.assertNotIn(sid, seen, f"Duplicate skill id: {sid}")
            seen.add(sid)
            self.assertTrue(sk["studioRoute"].startswith("/"), f"Bad studioRoute for {sid}")
            self.assertTrue(sk["libraryRoute"].startswith("/"), f"Bad libraryRoute for {sid}")
            # Verify web/public thumbnail file exists
            thumb_rel = sk["thumbStudio"].split("?")[0].lstrip("/")
            thumb_path = ROOT / "web" / "public" / thumb_rel
            self.assertTrue(thumb_path.is_file(), f"Missing studio thumbnail for {sid}: {thumb_path}")


if __name__ == "__main__":
    unittest.main()
