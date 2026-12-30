"""Automated $0 unit tests for Que Xuong Phim 2D Shorts standards (Parts 1–5) and full asset libraries."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import render_short
from actions_2d import ACTIONS_60, action_pose_offsets
from card_animator_2d import card_content_box, render_card_frame
from director_2d import direct, validate_loop_grammar
from expressions_2d import EXPRESSIONS_32, validate_expression_for_beat
from locations_2d import LIGHTINGS_3, LOCATIONS_30, TOTAL_COMBINATIONS, VIEWS_6, render_location_bg
from shots import local_project, validate_shots
from stage_2d import ACTIONS, rig_frame
from stickman_archetypes import CAST_12_ROLES
from stickman_compositor import (
    CHARACTER_VIEWS_8,
    compute_glasses_geometry,
    detect_letterbox_edges,
    render_stickman_rgba,
)
from stickman_layout import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    REACTION_ICON_SUBTITLE_GAP_PX,
    SUBTITLE_FIXED_Y_RATIO,
    box_overlap_px,
    graphic_safe_box,
    is_duplicate_graphic_text,
    subtitle_safe_box,
)


class Shorts2DStandardsTests(unittest.TestCase):
    def test_part1_zero_collision_layout_boxes(self):
        gx0, gy0, gx1, gy1 = graphic_safe_box(CANVAS_WIDTH, CANVAS_HEIGHT)
        sx0, sy0, sx1, sy1 = subtitle_safe_box(CANVAS_WIDTH, CANVAS_HEIGHT)
        self.assertEqual((gx0, gy0, gx1, gy1), (86, 230, 994, 1267))
        self.assertEqual((sx0, sy0, sx1, sy1), (97, 1363, 983, 1478))
        self.assertEqual(box_overlap_px((gx0, gy0, gx1, gy1), (sx0, sy0, sx1, sy1)), 0)
        self.assertGreaterEqual(sy0 - gy1, REACTION_ICON_SUBTITLE_GAP_PX)

        for kind in (
            "hook_clock_burst", "chat_mockup", "clock_dial", "people_grid",
            "math_steps", "calendar_alert", "freeship_hook_wallet",
            "cart_mockup", "bill_compare", "delivery_stack", "empty_wallet",
        ):
            box = card_content_box(kind, CANVAS_WIDTH, CANVAS_HEIGHT)
            self.assertGreaterEqual(box[0], gx0)
            self.assertGreaterEqual(box[1], gy0)
            self.assertLessEqual(box[2], gx1)
            self.assertLessEqual(box[3], gy1)
            self.assertEqual(box_overlap_px(box, (sx0, sy0, sx1, sy1)), 0)

    def test_part1_anti_double_text_and_subtitle_invariants(self):
        nar = "Tôi nhìn đồng hồ và thấy đúng năm phút thật rồi sếp lại đặt lịch họp"
        self.assertTrue(is_duplicate_graphic_text([nar], nar))
        self.assertFalse(is_duplicate_graphic_text(["5 PHÚT"], nar))
        self.assertFalse(is_duplicate_graphic_text(["12 × 5 = 60"], "Mười hai người nhân năm phút bằng sáu mươi phút."))

        with tempfile.TemporaryDirectory() as td:
            ass_p = Path(td) / "sub.ass"
            scenes = [
                {
                    "id": "s1", "phase": "setup", "startSec": 0.0, "endSec": 2.0,
                    "subtitle_y_ratio": SUBTITLE_FIXED_Y_RATIO, "is_last_scene": False,
                    "words": [
                        {"text": "Tôi|", "startSec": 0.1, "endSec": 0.5},
                        {"text": "nhìn", "startSec": 0.5, "endSec": 0.9},
                        {"text": "đồng", "startSec": 0.9, "endSec": 1.3},
                        {"text": "hồ.", "startSec": 1.3, "endSec": 1.99},
                    ],
                },
                {
                    "id": "s2", "phase": "setup", "startSec": 2.0, "endSec": 3.5,
                    "suppress_subtitle": True, "subtitle_y_ratio": SUBTITLE_FIXED_Y_RATIO,
                    "words": [{"text": "ẩn", "startSec": 2.1, "endSec": 3.0}],
                },
                {
                    "id": "s3", "phase": "loop_ending", "startSec": 3.5, "endSec": 5.0,
                    "subtitle_y_ratio": SUBTITLE_FIXED_Y_RATIO, "is_last_scene": True,
                    "words": [
                        {"text": "đúng", "startSec": 3.6, "endSec": 4.2},
                        {"text": "kiểu", "startSec": 4.2, "endSec": 4.8},
                    ],
                },
            ]
            render_short.generate_ass_subtitles(scenes, ass_p)
            txt = ass_p.read_text(encoding="utf-8-sig")
            dlgs = [ln for ln in txt.splitlines() if ln.startswith("Dialogue:")]
            self.assertNotIn("|", "\n".join(dlgs))
            self.assertNotIn("ẨN", "\n".join(dlgs))
            # Non-last scene end clamped <= 2.0 - 0.03 = 1.97
            self.assertIn("0:00:01.97", "\n".join(dlgs))
            # Loop ending holds to end 5.00
            self.assertIn("0:00:05.00", dlgs[-1])

        # Compound word guard keeps "ĐỒNG HỒ" together
        out, _ = render_short.fit_subtitle_lines(
            ["TÔI", "NHÌN", "ĐỒNG", "HỒ"], ["TÔI", "NHÌN", "ĐỒNG", "HỒ"],
            target_font_size=82, max_line_chars=14,
        )
        self.assertNotIn(r"ĐỒNG\NHỒ", out)

    def test_part2_glasses_geometry_all_views_and_identity(self):
        for view in (*CHARACTER_VIEWS_8, "profile", "side", "left", "right"):
            if view == "back":
                continue
            geom = compute_glasses_geometry(300.0, 300.0, 120.0, view, stroke=6, supersample=1)
            self.assertGreaterEqual(geom["bridge_width"], 4.0)
            self.assertGreaterEqual(geom["eye_spacing"], 2.0 * geom["lens_radius"] + geom["bridge_width"] - 1e-6)
            self.assertGreater(geom["rx"] - geom["lx"], 2.0 * geom["lens_radius"])

        # Smoke render all 8 views for orange hoodie mascot
        for view in CHARACTER_VIEWS_8:
            sp = render_stickman_rgba(
                {"character_archetype": "host_cam", "pose": "standing", "view_id": view, "expression": "neutral"},
                target_height=280, supersample=2,
            )
            arr = np.asarray(sp)
            orange = (arr[:, :, 3] > 200) & (arr[:, :, 0] > 220) & (arr[:, :, 1] > 90) & (arr[:, :, 1] < 150)
            self.assertGreater(int(orange.sum()), 300, f"Orange hoodie missing on view {view}")

    def test_part2_expression_beat_lock(self):
        self.assertEqual(validate_expression_for_beat("setup", "shocked"), "hopeful")
        self.assertEqual(validate_expression_for_beat("question", "sweating"), "hopeful")
        self.assertEqual(validate_expression_for_beat("setup", "angry_purple"), "hopeful")
        self.assertEqual(validate_expression_for_beat("twist", "angry_purple"), "angry_purple")
        self.assertEqual(validate_expression_for_beat("payoff", "slumped"), "slumped")

    def test_part4_audio_padding_comedy_silence_loop_and_hard_cut(self):
        src = Path(ROOT / "engine" / "render_short.py").read_text(encoding="utf-8")
        self.assertIn("adelay=130|130", src)
        self.assertIn("apad=pad_dur=0.140", src)
        self.assertIn("start_duration=0.0:start_threshold=-65dB", src)

        flt = render_short.build_comedy_silence_filter([(4.0, 4.4)])
        self.assertIn("0.001", flt)
        self.assertIn("between(t,4.000,4.400)", flt)

        loop_sc = {"narration": "Đúng kiểu...", "phase": "loop_ending"}
        self.assertGreaterEqual(render_short.resolve_ending_pause_ms(loop_sc, is_last=True), 350)
        self.assertEqual(render_short.resolve_scene_transition({}, {"transition": "hard_cut"}), "cut")

    def test_part4_loop_grammar_and_mandatory_payoff(self):
        self.assertTrue(validate_loop_grammar("...rồi lại đặt lịch họp, đúng kiểu...", "Họp năm phút, mất cả tiếng!"))
        self.assertFalse(validate_loop_grammar("họp", "họp năm phút"))

        lines = [
            "Họp năm phút, mất cả tiếng!",
            "Sếp nhắn, họp năm phút thôi.",
            "Tôi nhìn đồng hồ. Đúng năm phút.",
            "Nhưng có mười hai người ngồi chờ.",
            "Mười hai người nhân năm phút, bằng sáu mươi phút.",
            "Tôi hỏi, mình nhắn một dòng được không?",
            "Sếp gật đầu. Rồi đặt lịch họp tiếp...",
        ]
        with tempfile.TemporaryDirectory() as td:
            p = local_project("Họp V2", lines)
            direct(p, Path(td) / "scenes", add_payoff=True)
            self.assertEqual(p["meta"]["width"], 1080)
            self.assertEqual(p["meta"]["height"], 1920)
            self.assertEqual(p["audio"]["bgm_volume_db"], -23.5)
            for sc in p["scenes"]:
                self.assertEqual(sc["subtitle_y_ratio"], SUBTITLE_FIXED_Y_RATIO)
                self.assertEqual(sc["transition"], "cut")
                validate_shots(sc["shots"])
            self.assertEqual(p["scenes"][-1]["beat"], "loop_ending")
            self.assertEqual(p["scenes"][-1]["shots"][-1]["shot_type"], "close_reaction")

    def test_library_30_locations_32_expressions_60_actions_12_cast(self):
        self.assertEqual(len(LOCATIONS_30), 30)
        self.assertEqual(len(VIEWS_6), 6)
        self.assertEqual(len(LIGHTINGS_3), 3)
        self.assertEqual(TOTAL_COMBINATIONS, 540)
        self.assertEqual(len(EXPRESSIONS_32), 32)
        self.assertEqual(len(ACTIONS_60), 60)
        self.assertEqual(len(CAST_12_ROLES), 12)
        self.assertTrue(set(ACTIONS_60).issubset(ACTIONS))

        # Smoke render all 30 locations at compact size -> 0 letterbox, cool non-orange walls
        for loc in LOCATIONS_30:
            im = render_location_bg(loc.id, "wide", "cool_studio", width=270, height=480, blur_radius=2.0)
            self.assertEqual(detect_letterbox_edges(im, border_px=10), [], f"Letterbox on {loc.id}")

        # Smoke render all 32 expressions
        for expr in EXPRESSIONS_32:
            sp = render_stickman_rgba(
                {"character_archetype": "host_cam", "expression": expr, "view_id": "front"},
                target_height=200, supersample=1,
            )
            self.assertGreater(sp.getbbox()[2], 0)

        # Smoke render all 60 actions through stage_2d.rig_frame
        base_sp = render_stickman_rgba(
            {"character_archetype": "host_cam", "_rig_body": True, "pose": "standing", "expression": "neutral"},
            target_height=220, supersample=1,
        )
        for act in ACTIONS_60:
            off = action_pose_offsets(act, 0.5, 0.5)
            self.assertIn("left", off)
            frame = Image.new("RGB", (360, 640), (15, 28, 44))
            actor = {"id": "host", "pose": "standing", "facing": "right", "world_x": 0.0, "world_y": 100.0, "prop": "none"}
            scene = {"action_tracks": [{"actor": "host", "action": act, "start": 0.0, "end": 1.0}]}
            rig_frame(frame, base_sp, actor, scene, 0.5)


if __name__ == "__main__":
    unittest.main()
