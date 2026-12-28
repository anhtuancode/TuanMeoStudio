"""Unit tests for 16:9 long-form video support, chapter cards, survival HUD, and multi-BGM."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from director_skill_router import _prepare_whiteboard_side_base
import render_short
from stickman_animator import draw_survival_hud, render_chapter_card_clip
from stickman_layout import placements


class Longform16x9Tests(unittest.TestCase):
    def test_resolve_project_dimensions_and_backward_compat(self):
        self.assertEqual(render_short.resolve_project_dimensions({}), (1080, 1920))
        self.assertEqual(render_short.resolve_project_dimensions({"meta": {}}), (1080, 1920))
        self.assertEqual(render_short.resolve_project_dimensions({"meta": {"aspect_ratio": "16:9"}}), (1920, 1080))
        self.assertEqual(render_short.resolve_project_dimensions({"meta": {"format": "long_16_9"}}), (1920, 1080))
        self.assertEqual(render_short.resolve_project_dimensions({"meta": {"width": 1280, "height": 720}}), (1280, 720))

    def test_landscape_layout_and_whiteboard_side_split(self):
        chars = [
            {"id": "a", "position": "left", "crowd": False},
            {"id": "b", "position": "right", "crowd": False},
        ]
        pos = list(placements(chars, "medium_scene", None, 1920, 1080))
        self.assertEqual(len(pos), 2)
        self.assertLess(pos[0].x, 700)
        self.assertGreater(pos[1].x, 1200)
        self.assertGreaterEqual(pos[0].foot_y, 770)

        with tempfile.TemporaryDirectory() as td:
            bg = Path(td) / "bg.png"
            Image.new("RGB", (1920, 1080), (220, 232, 240)).save(bg, "PNG")
            scene = {
                "id": "scene_04",
                "layout_type": "whiteboard_side",
                "board_title": "BA LUẬT SỐNG CÒN",
                "diagram_steps": ["KHÓA CỬA", "ĐẾM NƯỚC", "IM LẶNG"],
                "board_hide_bullets": True,
                "survival_hud": {"day": "NGÀY 1 / 30", "resources": ["Nước: 3 chai"]},
                "stickman_overlay": [{"character_id": "huy", "pose": "pointing_up", "position": "right", "facing": "left"}],
            }
            proj = {"stickman_cast": [{"id": "huy", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"}]}
            canvas, meta = _prepare_whiteboard_side_base(bg, scene, proj, width=1920, height=1080)
            self.assertEqual(canvas.size, (1920, 1080))
            bx0, by0, bx1, by1 = meta["board_box"]
            self.assertLess(bx1, int(1920 * 0.66))
            self.assertLessEqual(by1, int(1080 * 0.85))

    def test_landscape_ass_subtitles_and_survival_hud(self):
        with tempfile.TemporaryDirectory() as td:
            ass_p = Path(td) / "long.ass"
            render_short.generate_ass_subtitles(
                [
                    {
                        "id": "scene_02",
                        "phase": "tension",
                        "shot_type": "close_reaction",
                        "endSec": 2.0,
                        "words": [
                            {"text": "Ba", "startSec": 0.0, "endSec": 0.5},
                            {"text": "chai", "startSec": 0.5, "endSec": 1.0},
                            {"text": "nước", "startSec": 1.0, "endSec": 1.5},
                        ],
                    }
                ],
                ass_p,
                width=1920,
                height=1080,
            )
            txt = ass_p.read_text(encoding="utf-8-sig")
            self.assertIn("PlayResX: 1920", txt)
            self.assertIn("PlayResY: 1080", txt)
            # In landscape mode, close_reaction stays cleanly at the bottom (no Shorts top-jump pos tag)
            dlg = next(ln for ln in txt.splitlines() if ln.startswith("Dialogue:"))
            self.assertNotIn(r"\pos(", dlg)

        frame = Image.new("RGB", (1920, 1080), (24, 34, 54))
        before = frame.tobytes()
        out = draw_survival_hud(frame, {"day": "NGÀY 8 / 30", "resources": ["Nước: 3 chai", "Cơm: Còn"]}, 1920, 1080)
        self.assertEqual(out.size, (1920, 1080))
        self.assertNotEqual(out.tobytes(), before)

    def test_chapter_card_clip_renders_1920x1080_30fps(self):
        ffmpeg = shutil.which("ffmpeg") or render_short.find_binary("ffmpeg")
        ffprobe = shutil.which("ffprobe") or render_short.find_binary("ffprobe")
        with tempfile.TemporaryDirectory() as td:
            out_mp4 = Path(td) / "chap.mp4"
            render_chapter_card_clip(
                ffmpeg,
                {"eyebrow": "CHƯƠNG 1", "title": "Đêm Đầu Tiên", "subtitle": "Thư viện tầng 5"},
                out_mp4,
                frames=18,
                width=1920,
                height=1080,
                fps=30,
            )
            probe = json.loads(
                subprocess.check_output(
                    [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,nb_frames", "-of", "json", str(out_mp4)],
                    text=True,
                )
            )["streams"][0]
            self.assertEqual(probe["width"], 1920)
            self.assertEqual(probe["height"], 1080)
            self.assertEqual(probe["r_frame_rate"], "30/1")
            self.assertEqual(int(probe["nb_frames"]), 18)

    def test_unified_longform_skill_exists(self):
        skill_root = ROOT / ".agent" / "skills" / "stickman-longform-16x9"
        self.assertTrue((skill_root / "SKILL.md").is_file())
        self.assertTrue((skill_root / "references" / "chapter_blueprint_16x9.md").is_file())
        self.assertTrue((skill_root / "references" / "visual_direction_and_qa.md").is_file())
        self.assertTrue((skill_root / "references" / "soundscape_cc0_guide.md").is_file())

    def test_storytelling_clause_pauses_and_chapters_export(self):
        clauses = render_short.split_storytelling_clauses(
            "Mười một giờ đêm... cả trường tắt đèn. Huy đứng nép sát kệ gỗ tầng năm."
        )
        self.assertEqual(len(clauses), 3)
        self.assertEqual(clauses[0][1], 440)  # ellipsis dramatic pause (< 500ms)
        self.assertEqual(clauses[1][1], 320)  # period calm breath pause
        with tempfile.TemporaryDirectory() as td:
            out_txt = Path(td) / "chapters.txt"
            ok = render_short.export_youtube_chapters(
                [
                    {"id": "scene_01", "chapter_card": {"eyebrow": "CHƯƠNG 1", "title": "Đêm Đầu Tiên"}},
                    {"id": "scene_02"},
                    {"id": "scene_03", "chapter_card": {"eyebrow": "CHƯƠNG 2", "title": "Ba Luật Sống Còn"}},
                ],
                {
                    "fps": 30,
                    "scenes": [
                        {"id": "scene_01", "start_frame": 0},
                        {"id": "scene_02", "start_frame": 300},
                        {"id": "scene_03", "start_frame": 1950},
                    ],
                },
                out_txt,
            )
            self.assertTrue(ok)
            txt = out_txt.read_text(encoding="utf-8")
            self.assertIn("00:00 CHƯƠNG 1 — Đêm Đầu Tiên", txt)
            self.assertIn("01:05 CHƯƠNG 2 — Ba Luật Sống Còn", txt)

    def test_concatenate_voice_batches_over_20_files(self):
        from unittest.mock import patch

        calls = []

        def fake_run(cmd, desc=""):
            calls.append(cmd)
            Path(cmd[-1]).write_bytes(b"mp3")

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            files = []
            for i in range(25):
                p = d / f"v_{i:02d}.mp3"
                p.write_bytes(b"x")
                files.append(p)
            out = d / "full.mp3"
            with patch.object(render_short, "run_cmd", side_effect=fake_run):
                render_short.concatenate_voice("ffmpeg", files, d, out, has_narration=True)
            # 25 files -> 2 batches (20 + 5) + 1 final merge = 3 ffmpeg calls
            self.assertEqual(len(calls), 3)
            self.assertTrue(out.is_file())

    def test_create_longform_project_2tier_mock(self):
        import script_generator

        def fake_llm(prompt: str) -> dict:
            if "Showrunner" in prompt:
                return {
                    "title": "30 Ngày Sinh Tồn Mock",
                    "stickman_cast": [
                        {"id": "huy", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses", "voice": "vieneu:Thiện Minh"}
                    ],
                    "location_bible": [{"id": "loc_1", "name": "Thư viện", "environment": "dark library"}],
                    "chapters": [
                        {
                            "index": i,
                            "eyebrow": f"CHƯƠNG {i}",
                            "title": f"Ngày {i}",
                            "day_label": f"NGÀY {i} / 30",
                            "resources": ["Nước: 3 chai"],
                            "bgm_mood": "dark_suspense" if i < 3 else "emotional_warm",
                            "location_ids": ["loc_1"],
                        }
                        for i in range(1, 11)
                    ],
                }
            return {
                "summary_after": "Tóm tắt chương.",
                "scenes": [
                    {
                        "narration": "Một câu kể chuyện chậm rãi giàu chi tiết về âm thanh ngoài hành lang tối.",
                        "subtitle_text": "Một câu kể chuyện chậm rãi.",
                        "location_id": "loc_1",
                        "motion": "static",
                        "pause_after_ms": 500,
                    }
                ],
            }

        slug = "tmp_test_longform_mock"
        dest_dir = ROOT / "projects" / slug
        try:
            out_json = script_generator.create_longform_project(
                "Thử nghiệm sinh tồn 15 phút", slug, duration_min=15, chapters=10, llm_fn=fake_llm
            )
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(data["meta"]["aspect_ratio"], "16:9")
            self.assertEqual(data["meta"]["pacing"], "storytelling")
            self.assertEqual(data["meta"]["voiceRate"], "-2%")
            self.assertEqual(data["pipeline"]["budget"]["max_project_cost"], 0.0)
            self.assertEqual(len([s for s in data["scenes"] if "chapter_card" in s]), 10)
            self.assertEqual(len(data["audio"]["bgm_segments"]), 2)
        finally:
            if dest_dir.exists():
                import shutil as _sh
                _sh.rmtree(dest_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
