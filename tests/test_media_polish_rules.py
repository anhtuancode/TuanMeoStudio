import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import render_short
from stickman_compositor import (
    SAFE_ZONE_X_MAX_RATIO,
    SAFE_ZONE_X_MIN_RATIO,
    SAFE_ZONE_Y_MAX_RATIO,
    SAFE_ZONE_Y_MIN_RATIO,
    clamp_box_to_safe_zone,
)


class MediaPolishRulesTests(unittest.TestCase):
    def test_ending_pause_loop_vs_non_loop_and_explicit_override(self):
        # Loop endings default to 380ms (Part 4 seamless loop standard: 350–400ms)
        self.assertEqual(
            render_short.resolve_ending_pause_ms({"narration": "Nên lần tới đừng hoảng khi tự hỏi..."}, is_last=True),
            380,
        )
        self.assertEqual(
            render_short.resolve_ending_pause_ms({"narration": "Kết bằng dấu ba chấm…"}, is_last=True),
            380,
        )
        self.assertEqual(
            render_short.resolve_ending_pause_ms({"narration": "Quay về đầu video", "loop_ending": True}, is_last=True),
            380,
        )
        self.assertEqual(
            render_short.resolve_ending_pause_ms({"narration": "Quay về đầu video", "role": "loop"}, is_last=True),
            380,
        )
        # Non-loop endings default to 450ms
        self.assertEqual(
            render_short.resolve_ending_pause_ms({"narration": "Cảm ơn bạn đã xem hết video."}, is_last=True),
            450,
        )
        # Loop ending explicit override clamps into 350-400ms; non-loop preserves explicit value
        self.assertEqual(
            render_short.resolve_ending_pause_ms({"narration": "Tự hỏi...", "pause_after_ms": 80}, is_last=True),
            350,
        )
        self.assertEqual(
            render_short.resolve_ending_pause_ms({"narration": "Cảm ơn bạn đã xem.", "pause_after_ms": 80}, is_last=True),
            80,
        )
        # Non-final scene & silent fixture keep 0ms
        self.assertEqual(
            render_short.resolve_ending_pause_ms({"narration": "Câu giữa."}, is_last=False),
            0,
        )
        self.assertEqual(
            render_short.resolve_ending_pause_ms({"durationSec": 0.6}, is_last=True),
            0,
        )

    def test_final_scene_trim_keeps_tail_padding_in_filter(self):
        captured: list[list[str]] = []

        def fake_run(cmd, desc=""):
            captured.append(cmd)

        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "raw.mp3"
            out = Path(td) / "out.mp3"
            raw.write_bytes(b"x")
            with patch.object(render_short, "run_cmd", side_effect=fake_run), patch.object(
                render_short, "get_duration", return_value=1.2
            ), patch("phase2_common.safe_replace_file"):
                render_short._trim_silence_and_adjust_words("ffmpeg", "ffprobe", raw, out, [], "scene_last", is_last=True)
            self.assertTrue(any("apad=pad_dur=0.140" in " ".join(c) and "adelay=130|130" in " ".join(c) for c in captured))

    def test_hard_cut_at_infographic_character_boundaries(self):
        char_sc = {"scene_style": "stickman_2d_on_3d", "cast_ids": ["nguoi_que_giai_ma"], "stickman_overlay": [{"character_id": "nguoi_que_giai_ma"}], "transition": "fade"}
        info_sc = {"scene_style": "stickman_2d_on_3d", "shot_type": "macro_object_only", "cast_ids": [], "stickman_overlay": [], "transition": "smoothleft"}
        info_sc_2 = {"scene_style": "whiteboard_sketch", "transition": "smoothleft"}
        char_sc_2 = {"scene_style": "stickman_2d_on_3d", "cast_ids": ["nguoi_que_giai_ma"], "stickman_overlay": [{"character_id": "nguoi_que_giai_ma"}], "transition": "zoomin"}

        self.assertFalse(render_short.is_infographic_scene(char_sc))
        self.assertTrue(render_short.is_infographic_scene(info_sc))
        self.assertTrue(render_short.is_infographic_scene(info_sc_2))
        # Boundary crossings force hard cut ("cut")
        self.assertEqual(render_short.resolve_scene_transition(char_sc, info_sc), "cut")
        self.assertEqual(render_short.resolve_scene_transition(info_sc, char_sc), "cut")
        # Rule 2: infographic scenes always use hard cut ("cut") — never overlap text!
        self.assertEqual(render_short.resolve_scene_transition(info_sc, info_sc_2), "cut")
        self.assertEqual(render_short.resolve_scene_transition(char_sc, char_sc_2), "zoomin")

    def test_clamp_reaction_icon_box_inside_shorts_safe_zone(self):
        w, h, bw, bh = 1080, 1920, 180, 180
        # Top-right overflowing corner (would clip and hide under Like/Subscribe)
        bx, by = clamp_box_to_safe_zone(1020, 10, bw, bh, w, h)
        self.assertGreaterEqual(bx, math.ceil(w * SAFE_ZONE_X_MIN_RATIO))
        self.assertLessEqual(bx + bw, math.floor(w * SAFE_ZONE_X_MAX_RATIO))
        self.assertGreaterEqual(by, math.ceil(h * SAFE_ZONE_Y_MIN_RATIO))
        self.assertLessEqual(by + bh, math.floor(h * SAFE_ZONE_Y_MAX_RATIO))
        # Bottom-left overflowing corner
        bx2, by2 = clamp_box_to_safe_zone(-40, 1850, bw, bh, w, h)
        self.assertGreaterEqual(bx2, math.ceil(w * SAFE_ZONE_X_MIN_RATIO))
        self.assertLessEqual(bx2 + bw, math.floor(w * SAFE_ZONE_X_MAX_RATIO))
        self.assertGreaterEqual(by2, math.ceil(h * SAFE_ZONE_Y_MIN_RATIO))
        self.assertLessEqual(by2 + bh, math.floor(h * SAFE_ZONE_Y_MAX_RATIO))

    def test_subtitle_on_infographic_flag_and_bottom_compact_style(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SUBTITLE_ON_INFOGRAPHIC", None)
            self.assertTrue(render_short.subtitle_on_infographic_enabled())
        with patch.dict(os.environ, {"SUBTITLE_ON_INFOGRAPHIC": "false"}):
            self.assertFalse(render_short.subtitle_on_infographic_enabled())

        with tempfile.TemporaryDirectory() as td:
            ass_path = Path(td) / "subtitles.ass"
            render_short.generate_ass_subtitles(
                [
                    {
                        "id": "scene_04",
                        "phase": "rising_tension",
                        "is_infographic": True,
                        "subtitle_y_ratio": 0.75,
                        "endSec": 1.2,
                        "words": [
                            {"text": "HIỆU", "startSec": 0.0, "endSec": 0.4},
                            {"text": "ỨNG", "startSec": 0.4, "endSec": 0.8},
                        ],
                    }
                ],
                ass_path,
            )
            dlgs = [ln for ln in ass_path.read_text(encoding="utf-8-sig").splitlines() if ln.startswith("Dialogue:")]
            self.assertEqual(len(dlgs), 1)
            self.assertIn(r"\an5\pos(540,1440)\fs63", dlgs[0])


if __name__ == "__main__":
    unittest.main()
