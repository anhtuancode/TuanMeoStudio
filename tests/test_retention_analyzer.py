"""Unit tests for Phase 3: offline YouTube Studio retention.csv analyzer."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from retention_analyzer import analyze_retention


class TestRetentionAnalyzer(unittest.TestCase):
    def _write_project(self, base: Path) -> Path:
        proj = base / "project.json"
        data = {
            "meta": {"title": "Retention Demo", "durationSec": 20},
            "scenes": [
                {"id": "scene_01", "durationSec": 4, "narration": "Câu hook mở đầu cần cực gắt ngay giây đầu."},
                {"id": "scene_02", "durationSec": 4, "narration": "Bối cảnh ngắn gọn về nhân vật."},
                {"id": "scene_03", "durationSec": 4, "narration": "Xung đột bắt đầu tăng dần."},
                {"id": "scene_04", "durationSec": 4, "narration": "Đoạn giải thích dài dòng làm người xem thoát ra."},
                {"id": "scene_05", "durationSec": 4, "narration": "Cú lật kết nối vòng lặp."},
            ],
        }
        proj.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return proj

    def test_gradual_loss_across_dense_samples(self):
        from retention_analyzer import analyze_points

        windows = [{"scene_id": str(t), "start_sec": t, "end_sec": t + 5, "narration": "demo"}
                   for t in range(0, 30, 5)]
        for step in (1, 0.5):
            points = [(i * step, 100 - 3 * i * step) for i in range(int(30 / step) + 1)]
            report = analyze_points(points, False, windows, 30, strict=True)
            self.assertEqual(report["end_pct"], 10)
            self.assertIn("81.0", report["one_priority_fix"])
            self.assertEqual(report["priority_scene_id"], "5")
        flat = analyze_points([(0, 100), (30, 95)], False, windows, 30)
        self.assertIsNone(flat["priority_scene_id"])
        self.assertNotIn("Thumbnail", flat["one_priority_fix"])

    def test_detects_hook_leak_and_scene_04_cliff_seconds_axis(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            proj = self._write_project(base)
            csv_path = base / "retention.csv"
            csv_path.write_text(
                "Time (s),Audience retention (%)\n"
                "0,100\n"
                "3,64\n"
                "6,60\n"
                "10,58\n"
                "12,56\n"
                "15,36\n"
                "20,30\n",
                encoding="utf-8",
            )
            res = analyze_retention(csv_path, proj)
            self.assertTrue(res["hook_leak"])
            self.assertEqual(res["hook_retention_3s"], 64.0)
            self.assertEqual(res["hook_drop_3s"], 36.0)
            self.assertEqual(res["biggest_drop_cliff"]["scene_id"], "scene_04")
            self.assertEqual(res["biggest_drop_cliff"]["drop_pct"], 20.0)
            self.assertIn("scene_01", res["one_priority_fix"])
            self.assertIn("HOOK_LEAK", res["markdown"])

    def test_healthy_hook_points_one_priority_fix_to_cliff_scene_and_supports_pct_axis(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            proj = self._write_project(base)
            csv_path = base / "retention_pct.csv"
            csv_path.write_text(
                "Video position (%),Absolute audience retention (%)\n"
                "0,100%\n"
                "15,92%\n"
                "40,86%\n"
                "60,84%\n"
                "75,58%\n"
                "100,52%\n",
                encoding="utf-8",
            )
            res = analyze_retention(csv_path, proj)
            self.assertFalse(res["hook_leak"])
            self.assertEqual(res["hook_retention_3s"], 92.0)
            self.assertEqual(res["biggest_drop_cliff"]["scene_id"], "scene_04")
            self.assertIn("scene_04", res["one_priority_fix"])
            self.assertIn("26.0%", res["one_priority_fix"])
            self.assertEqual(res["priority_scene_id"], "scene_04")
            scenes = {s["scene_id"]: s for s in res["scene_breakdown"]}
            self.assertIn("26 điểm %", scenes["scene_04"]["suggestion"])

    def test_cli_json_and_markdown_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            proj = self._write_project(base)
            csv_path = base / "retention.csv"
            csv_path.write_text("Second,Percentage\n0,100\n3,88\n12,80\n15,65\n20,60\n", encoding="utf-8")

            proc_json = subprocess.run(
                [sys.executable, str(ROOT / "engine" / "retention_analyzer.py"), str(csv_path), str(proj), "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            parsed = json.loads(proc_json.stdout)
            self.assertEqual(parsed["biggest_drop_cliff"]["scene_id"], "scene_04")

            proc_md = subprocess.run(
                [sys.executable, str(ROOT / "engine" / "retention_analyzer.py"), str(csv_path), str(proj)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            self.assertIn("Ưu tiên số 1", proc_md.stdout)


if __name__ == "__main__":
    unittest.main()
