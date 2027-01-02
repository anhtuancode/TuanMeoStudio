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
            # Allow 18% cel-shaded orange tones on narrow 90-degree profile torso
            orange = (arr[:, :, 3] > 200) & (arr[:, :, 0] > 185) & (arr[:, :, 1] > 80) & (arr[:, :, 1] < 150)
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
        hashes = set()
        for loc in LOCATIONS_30:
            im = render_location_bg(loc.id, "wide", "cool_studio", width=270, height=480, blur_radius=2.0)
            self.assertEqual(detect_letterbox_edges(im, border_px=10), [], f"Letterbox on {loc.id}")
            hashes.add(im.tobytes())
        self.assertEqual(len(hashes), 30, "All 30 locations must have unique rendered silhouettes")

    def test_all_10_track_props_and_12_topics_direction(self):
        from director_2d import TOPICS_12
        from stage_2d import TRACK_PROPS, validate_tracks

        self.assertGreaterEqual(len(TRACK_PROPS), 18)
        for core_p in ("coffee", "phone", "wallet", "money", "receipt", "box", "bag", "card", "laptop", "watch"):
            self.assertIn(core_p, TRACK_PROPS)
        for new_p in ("cup_sml", "price_tag", "stamp_red", "magnifying_glass", "megaphone", "stopwatch", "brain_bulb", "calendar_alert"):
            self.assertIn(new_p, TRACK_PROPS)
        for p_name in TRACK_PROPS:
            validate_tracks([{"actor": "host", "action": "grab", "prop": p_name, "start": 0.0, "end": 1.0}])

        self.assertGreaterEqual(len(TOPICS_12), 12)
        sample_lines = {
            "office": ["Họp năm phút mất cả tiếng!", "Sếp đặt lịch họp tiếp."],
            "freeship": ["Tiết kiệm 15K mất thêm 100K!", "Shipper giao cả đống hàng."],
            "shopping": ["Siêu thị giảm 40%?", "Tổng đơn tăng gấp đôi."],
            "finance": ["Quét mã QR mất 500K!", "Lãi suất thẻ tín dụng 30%."],
            "cafe": ["Mua hai tặng một có thật rẻ?", "Tính lại giá thật mỗi ly."],
            "home": ["Tại sao nhà bếp luôn bừa bộn?", "Cả nhà lại dọn tiếp."],
            "transport": ["Kẹt xe 2 giờ vì một phút!", "Lái xe lại nhìn đồng hồ."],
            "tech": ["AI viết code nhanh 10 lần?", "Server lỗi đúng lúc họp."],
            "education": ["Học thuộc 100 trang trong một đêm?", "Điểm thi vẫn như cũ."],
            "medical": ["Khám 5 phút chờ 3 giờ!", "Bác sĩ kê thêm lịch tái khám."],
            "psychology": ["Tại sao não thích trì hoãn?", "Thói quen lặp lại mỗi tối."],
            "science": ["Thí nghiệm 100 lần thất bại!", "Kết quả thật bất ngờ."],
            "life": ["Chạy bộ công viên giảm 50% stress?", "Cuối tuần lại ngủ nướng."],
        }
        with tempfile.TemporaryDirectory() as td:
            for tid, lines in sample_lines.items():
                proj = local_project(f"Test {tid}", lines)
                direct(proj, Path(td) / tid, topic=tid, add_payoff=True)
                self.assertEqual(proj["meta"]["width"], 1080)
                self.assertEqual(proj["meta"]["height"], 1920)
                for sc in proj["scenes"]:
                    self.assertEqual(sc["subtitle_y_ratio"], SUBTITLE_FIXED_Y_RATIO)
                    self.assertEqual(sc["transition"], "cut")
                    validate_shots(sc["shots"])
                self.assertEqual(proj["scenes"][-1]["shots"][-1]["shot_type"], "close_reaction")

    def test_library_catalog_and_seed_api_zero_cost(self):
        from fastapi.testclient import TestClient
        from api.app import create_app
        from api.paths import StudioPaths

        with tempfile.TemporaryDirectory() as td:
            paths = StudioPaths(root=Path(td))
            paths.projects_dir.mkdir(parents=True, exist_ok=True)
            app = create_app(paths=paths)
            client = TestClient(app)
            cat = client.get("/api/library/assets/catalog")
            self.assertEqual(cat.status_code, 200)
            data = cat.json()
            self.assertEqual(data["total_locations"], 30)
            self.assertEqual(data["total_bg_combinations"], 540)
            self.assertEqual(len(data["expressions"]), 32)
            self.assertEqual(len(data["character_views"]), 8)
            self.assertEqual(len(data["actions"]), 60)
            self.assertEqual(len(data["props"]), 18)
            self.assertGreaterEqual(len(data["topics"]), 12)

            r1 = client.post("/api/library/assets/seed-builtin", json={"theme": "finance", "width": 180, "height": 320})
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r1.json()["seeded"], 3)
            # Second call is idempotent
            r2 = client.post("/api/library/assets/seed-builtin", json={"theme": "finance", "width": 180, "height": 320})
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r2.json()["seeded"], 0)
            self.assertEqual(r2.json()["total_approved"], 3)

            for kind, item_id in (
                ("location", "bank"),
                ("expression", "angry_purple"),
                ("view", "side_right"),
                ("action", "check_watch"),
                ("cast", "boss_suit"),
                ("prop", "wallet"),
            ):
                pv = client.get(f"/api/library/assets/preview/{kind}/{item_id}")
                self.assertEqual(pv.status_code, 200, f"preview failed for {kind}/{item_id}")
                self.assertEqual(pv.headers["content-type"], "image/png")
            self.assertEqual(client.get("/api/library/assets/preview/unknown/x").status_code, 404)
            self.assertEqual(client.get("/api/library/assets/preview/expression/not_real").status_code, 404)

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


    def test_elbow_bends_downward_and_outward_for_both_sides_and_facings(self) -> None:
        from stage_2d import elbow
        cx = 500.0
        for sign in (1, -1):
            for side in (-1, 1):
                outward = sign * side
                shoulder = (cx + outward * 30.0, 400.0)
                hand = (cx + outward * 60.0, 500.0)
                ex, ey = elbow(shoulder, hand, 60.0, center_x=cx, outward=outward)
                # Elbow must bend outward/below midpoint rather than flipping above the shoulder
                self.assertGreater(ey, shoulder[1], msg=f"sign={sign} side={side} elbow flipped up: {ey}")
                self.assertGreater((ex - cx) * outward, 0.0, msg=f"sign={sign} side={side} elbow bent inward: {ex}")

    def test_check_duplicate_frame_ratio_detects_frozen_vs_moving(self) -> None:
        import shutil, subprocess, tempfile
        from pathlib import Path
        from quality_check import check_duplicate_frame_ratio
        ff = shutil.which("ffmpeg")
        if not ff:
            self.skipTest("ffmpeg missing")
        with tempfile.TemporaryDirectory() as td:
            frozen = Path(td) / "frozen.mp4"
            moving = Path(td) / "moving.mp4"
            subprocess.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=90x160:r=30:d=0.6", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(frozen)], check=True)
            subprocess.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=90x160:r=30:d=0.6", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(moving)], check=True)
            r_frozen = check_duplicate_frame_ratio(frozen, fps=30)
            r_moving = check_duplicate_frame_ratio(moving, fps=30)
            self.assertIsNotNone(r_frozen)
            self.assertIsNotNone(r_moving)
            self.assertGreater(r_frozen, 0.90)
            self.assertLess(r_moving, 0.15)


if __name__ == "__main__":
    unittest.main()
