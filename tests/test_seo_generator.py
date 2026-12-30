"""Unit tests for engine/seo_generator.py (mocked Gemini, real FFmpeg thumbnail)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from render_short import find_binary
from seo_generator import MAX_TAGS_CHARS, MAX_THUMBNAIL_BYTES, MAX_TITLE_LEN, generate_seo


class TestSeoGenerator(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.proj_dir = Path(self.tmp.name) / "sample_proj"
        (self.proj_dir / "scenes").mkdir(parents=True, exist_ok=True)
        (self.proj_dir / ".build_tmp").mkdir(parents=True, exist_ok=True)

        # Create a real tiny PNG for scene_01 using FFmpeg
        ff = find_binary("ffmpeg")
        subprocess.run(
            [ff, "-y", "-f", "lavfi", "-i", "color=c=red:s=360x640:d=0.1", "-frames:v", "1", str(self.proj_dir / "scenes" / "scene_01.png")],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )

        self.proj_json = self.proj_dir / "project.json"
        self.proj_json.write_text(
            json.dumps(
                {
                    "engine": "media",
                    "meta": {"title": "Midnight Door", "voice": "en-US-AndrewNeural"},
                    "scenes": [
                        {"id": "scene_01", "phase": "hook_horror", "narration": "Never open this door at 3 AM."},
                        {"id": "scene_02", "phase": "twist", "narration": "It was a bakery all along."},
                    ],
                }
            ),
            encoding="utf-8",
        )
        (self.proj_dir / ".build_tmp" / "resolved_timeline.json").write_text(
            json.dumps({"width": 1080, "height": 1920, "fps": 30, "total_frames": 900}),
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_generate_seo_limits_and_thumbnail(self):
        long_title = "This is an intentionally super long YouTube Shorts title that definitely exceeds seventy characters limit"
        huge_tags = [f"roblox_keyword_tag_{i:02d}" for i in range(40)]

        def fake_gemini(_parts, _schema):
            return {
                "title_options": [long_title, "Short Hook Title", "Twist Reveal Title"],
                "description": "A spooky Roblox short story. #Shorts #Roblox",
                "tags": huge_tags,
                "thumbnail_scene_id": "scene_01",
            }

        seo = generate_seo(self.proj_json, llm_fn=fake_gemini)

        self.assertEqual(len(seo["title_options"]), 3)
        for t in seo["title_options"]:
            self.assertLessEqual(len(t), MAX_TITLE_LEN)
        self.assertEqual(seo["selected_title"], seo["title_options"][0])
        self.assertIn("ai", seo["description"].lower())

        joined_tags = ",".join(seo["tags"])
        self.assertLessEqual(len(joined_tags), MAX_TAGS_CHARS)
        self.assertEqual(seo["thumbnail_scene_id"], "scene_01")

        seo_file = self.proj_dir / ".build_tmp" / "seo.json"
        self.assertTrue(seo_file.is_file())

        thumb = self.proj_dir / ".build_tmp" / "thumbnail.jpg"
        self.assertTrue(thumb.is_file())
        self.assertGreater(thumb.stat().st_size, 0)
        self.assertLess(thumb.stat().st_size, MAX_THUMBNAIL_BYTES)

    def test_que_xuong_phim_template_hashtags_comment_and_no_duplicate_footer(self):
        from youtube_publisher import compose_channel_metadata

        def fake_gemini(_parts, _schema):
            return {
                "title_options": [
                    "Vì Sao Càng Lớn Thời Gian Trôi Càng Nhanh?",
                    "Bí Mật Não Nén Ký Ức Mỗi Ngày",
                    "Tại Sao Năm Nay Qua Trong Chớp Mắt?",
                ],
                "description": "Não bạn nén các ngày lặp lại như file ZIP khiến cả năm trôi vèo. Người Que giải mã trong chưa đầy 1 phút!",
                "hashtags": ["#TamLyHoc", "#ThoiGian", "#Shorts"],
                "tags": ["tam ly", "thoi gian"],
                "thumbnail_scene_id": "scene_01",
                "pinned_comment": "Năm nay của bạn trôi nhanh ở tháng nào nhất?",
            }

        seo = generate_seo(self.proj_json, llm_fn=fake_gemini, lang="vi")
        desc = seo["description"]
        self.assertTrue(desc.startswith("Não bạn nén các ngày lặp lại như file ZIP"))
        self.assertIn("Chào mừng đến với Que Xưởng Phim:", desc)
        self.assertIn("nguyenanhtuan.forwork@gmail.com", desc)
        self.assertIn("#Shorts #QueXuongPhim", desc)
        self.assertIn("#TamLyHoc", desc)
        self.assertIn("#ThoiGian", desc)
        self.assertEqual(desc.count("#Shorts"), 1)
        self.assertTrue((self.proj_dir / "seo.txt").is_file())

        saved_proj = json.loads(self.proj_json.read_text(encoding="utf-8"))
        self.assertEqual(saved_proj["first_comment_text"], "Năm nay của bạn trôi nhanh ở tháng nào nhất?")
        self.assertEqual(saved_proj["localizations"]["vi"]["metadata"]["description"], desc)

        # Ensure channel footer isn't appended twice when first line already exists in description
        final_desc, _, _ = compose_channel_metadata(
            desc,
            seo["tags"],
            {
                "default_description_footer": (
                    "Não bạn đang lừa bạn mỗi ngày — và Người Que sẽ bóc trần tất cả chỉ trong 45 giây! 🧠💡\n"
                    "Phiên bản footer cũ trên YouTube"
                )
            },
        )
        self.assertEqual(final_desc.count("Não bạn đang lừa bạn mỗi ngày"), 1)
        self.assertNotIn("Phiên bản footer cũ", final_desc)


if __name__ == "__main__":
    unittest.main()
