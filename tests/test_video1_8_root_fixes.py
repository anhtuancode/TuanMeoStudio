"""Unit tests verifying all 8 generalized pipeline root-cause fixes from video_1 QA."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ENGINE_DIR = Path(__file__).resolve().parent.parent / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from card_animator_2d import infer_card_template_from_scene, render_card_overlay_rgba
from expressions_2d import enforce_beat_expression_and_icon
from locations_2d import render_location_bg
from render_short import (
    _build_subtitle_chunks,
    _is_locked_vi_pair,
    assert_subtitle_invariant,
    build_comedy_silence_filter,
    check_subtitle_narration_parity,
    fit_subtitle_lines,
    resolve_ending_pause_ms,
)
from stickman_compositor import crop_close_reaction_sprite, render_stickman_rgba
from stickman_layout import Placement, box_overlap_px, subtitle_safe_box
from vision_qa import (
    check_bg_host_contrast,
    sanitize_bg_top_strip,
    validate_anti_repeat_backgrounds,
)


class TestVideo1EightRootFixes(unittest.TestCase):
    def test_1_close_reaction_no_pillar_and_zero_sub_overlap(self) -> None:
        for pose in ("panicking", "shrug", "standing"):
            sp = render_stickman_rgba(
                {"character_archetype": "host_cam", "expression": "shocked", "pose": pose},
                target_height=round(1920 * 0.46),
                supersample=2,
            )
            x, y, radius = sp.info["face"]
            for offset in (0.04, 0.10):
                r, g, b, a = sp.getpixel((round(x), round(y + radius * (1 + offset))))
                self.assertGreater(a, 200, pose)
                self.assertLess(b, 150, f"white pillar under chin in {pose}")

            cropped = crop_close_reaction_sprite(sp, waist_ratio=0.68, soft_bottom_fade=True)
            bb = cropped.getbbox()
            self.assertIsNotNone(bb)
            w_bb = bb[2] - bb[0]
            h_bb = bb[3] - bb[1]
            # Strictly reject orange-pillar stretching
            torso_aspect_ratio = h_bb / float(max(1, w_bb))
            self.assertLessEqual(torso_aspect_ratio, 1.6, msg=f"pose={pose} aspect={torso_aspect_ratio:.2f}")

            p = Placement(x=540, foot_y=1258, height=round(1920 * 0.46), close_up=True)
            paste_y = p.top(cropped.height, 1920, waist_cropped=True)
            sub_box = subtitle_safe_box(1080, 1920)
            mascot_alpha_box = (
                p.x - cropped.width // 2 + bb[0],
                paste_y + bb[1],
                p.x - cropped.width // 2 + bb[2],
                paste_y + bb[3],
            )
            # Zero alpha-pixel overlap between mascot and SUBTITLE_SAFE_ZONE
            overlap_sub_vs_mascot_alpha = box_overlap_px(mascot_alpha_box, sub_box)
            self.assertEqual(overlap_sub_vs_mascot_alpha, 0, msg=f"pose={pose} overlap={overlap_sub_vs_mascot_alpha}")

    def test_1b_subtitle_compound_lock_and_no_1word_orphan(self) -> None:
        self.assertTrue(_is_locked_vi_pair("21", "TRIỆU!"))
        self.assertTrue(_is_locked_vi_pair("HÓA", "ĐƠN."))
        self.assertTrue(_is_locked_vi_pair("TRẢ", "THẲNG"))
        self.assertTrue(_is_locked_vi_pair("ƯU", "ĐÃI"))
        words = [
            {"text": t, "startSec": 0.4 + i * 0.25, "endSec": 0.65 + i * 0.25}
            for i, t in enumerate(["Hóa", "đơn", "cộng", "thêm", "1", "triệu", "phí", "chuyển", "đổi,", "tổng", "21", "triệu!"])
        ]
        chunks = _build_subtitle_chunks([{"startSec": 0.0, "endSec": 4.0, "words": words}], chunk_size=3)
        self.assertEqual(chunks[0]["start_sec"], 0.0)
        for ch in chunks:
            toks = [w["text"] for w in ch["words"] if w["text"].strip() not in {".", ",", "!", "?"}]
            self.assertGreaterEqual(len(toks), 2, msg=f"1-word orphan chunk found: {toks}")

    def test_2_no_orange_bg_behind_host_and_top_strip_and_anti_repeat(self) -> None:
        # Cool procedural store backgrounds must pass contrast check
        cool_locs = ("supermarket", "convenience_store", "shopping_mall", "bank", "atm_booth", "mind_void")
        for loc in cool_locs:
            bg = render_location_bg(loc, "wide", "cool_studio", 540, 960)
            res = check_bg_host_contrast(bg)
            no_orange_bg_behind_host = res["passed"]
            self.assertTrue(no_orange_bg_behind_host, msg=f"{loc} failed: {res}")

        # Orange wall MUST be rejected
        orange_img = Image.new("RGB", (540, 960), (249, 115, 22))
        self.assertFalse(check_bg_host_contrast(orange_img)["passed"])

        # Top 3% stray coral bar MUST be detected and sanitized cleanly
        dirty_bg = Image.new("RGB", (540, 960), (20, 42, 68))
        ImageDraw.Draw(dirty_bg).rectangle((0, 0, 540, 28), fill=(214, 106, 76))
        self.assertTrue(check_bg_host_contrast(dirty_bg)["top_strip_anomaly"])
        cleaned = sanitize_bg_top_strip(dirty_bg)
        self.assertFalse(check_bg_host_contrast(cleaned)["top_strip_anomaly"])

        # Anti-repeat validator enforces bg != prev, max run <= 2, ratio <= 0.30
        scenes = [{"location_id": f"loc_{i % 4}"} for i in range(8)]
        good_bgs = [f"bg_{i % 4}.png" for i in range(8)]
        rep_good = validate_anti_repeat_backgrounds(scenes, good_bgs)
        self.assertTrue(rep_good["passed"])
        self.assertLessEqual(rep_good["max_consecutive_run"], 2)
        self.assertLessEqual(rep_good["max_usage_ratio"], 0.30)

        bad_bgs = ["store.png"] * 4 + ["void.png"] * 4
        self.assertFalse(validate_anti_repeat_backgrounds(scenes, bad_bgs)["passed"])

    def test_3_subtitle_matches_narration_and_no_orphan_wrap(self) -> None:
        # Exact parity with 0% <-> không phần trăm
        ok = check_subtitle_narration_parity(
            "Trả góp không phần trăm, vậy sao túi tiền bạn vẫn hụt ba triệu?",
            "Trả góp 0%, vậy sao túi tiền bạn vẫn hụt 3 triệu?",
        )
        subtitle_matches_narration = ok["passed"]
        self.assertTrue(subtitle_matches_narration, msg=ok)

        # Mismatched cảnh 10 bug MUST fail
        bad = check_subtitle_narration_parity(
            "bởi vì câu hỏi lớn nhất vẫn là",
            "ƯU ĐÃI NÀO?",
        )
        self.assertFalse(bad["passed"])

        with self.assertRaises(ValueError):
            assert_subtitle_invariant(
                "ƯU ĐÃI NÀO?",
                [{"start_sec": 0.0, "end_sec": 1.0, "words": [{"text": "ƯU"}, {"text": "ĐÃI"}, {"text": "NÀO?"}]}],
                narration="bởi vì câu hỏi lớn nhất vẫn là",
            )

        # Orphan single word on line 1 ("ĐI / NHANH CHÓNG?") must be avoided
        wrapped, _ = fit_subtitle_lines(
            ["ĐI", "NHANH", "CHÓNG", "VÀ", "HIỆU", "QUẢ?"],
            ["ĐI", "NHANH", "CHÓNG", "VÀ", "HIỆU", "QUẢ?"],
            target_font_size=82,
            max_width_px=520,
            max_line_chars=14,
        )
        lines = [ln.strip() for ln in wrapped.split(r"\N")]
        if len(lines) == 2:
            self.assertGreaterEqual(len(lines[0].split()), 2)
            self.assertGreaterEqual(len(lines[1].split()), 2)

    def test_4_overlay_labels_render_at_least_4_ui_cards(self) -> None:
        scenes = [
            {"id": "s1", "beat": "hook", "overlay_labels": ["TRẢ GÓP 0%"]},
            {"id": "s2", "beat": "setup", "overlay_labels": ["CHỐT TRẢ GÓP"]},
            {"id": "s3", "beat": "twist", "overlay_labels": ["GIÁ 20TR", "PHÍ 1TR", "TỔNG 21TR"]},
            {"id": "s4", "beat": "payoff", "overlay_labels": ["TRẢ THẲNG 18TR", "TRẢ GÓP 21TR", "CHÊNH 3TR"]},
        ]
        rendered = 0
        for sc in scenes:
            tpl = infer_card_template_from_scene(sc)
            self.assertTrue(bool(tpl))
            img = render_card_overlay_rgba(sc, None, 1080, 1920, frame_idx=12, total_frames=60, fps=30)
            if img is not None and img.getbbox() is not None:
                rendered += 1
        card_rendered_count = rendered
        self.assertGreaterEqual(card_rendered_count, 4)

    def test_5_expression_whitelist_by_beat(self) -> None:
        # tip NEVER shocked + NEVER red exclamation
        expr_tip, icon_tip = enforce_beat_expression_and_icon("tip", "shocked", "exclamation", "standing")
        tip_never_shocked = (expr_tip != "shocked") and (icon_tip != "exclamation")
        self.assertTrue(tip_never_shocked)
        self.assertIn(expr_tip, {"confident", "explaining", "smart", "eureka", "bliss_smile"})

        # rising_tension NEVER happy/smile
        expr_rt, _ = enforce_beat_expression_and_icon("rising_tension", "happy", "none", "standing")
        self.assertNotIn(expr_rt, {"happy", "bliss_smile", "smile"})

        # loop_ending NEVER bored/slumped/sighing
        expr_le, _ = enforce_beat_expression_and_icon("loop_ending", "slumped", "none", "standing")
        self.assertIn(expr_le, {"wink", "confident", "friendly", "bliss_smile"})

        # twist defaults to angry_purple
        expr_tw, _ = enforce_beat_expression_and_icon("twist", "neutral", "none", "standing")
        self.assertEqual(expr_tw, "angry_purple")

    def test_6_comedy_silence_and_loop_tail(self) -> None:
        filt = build_comedy_silence_filter([(12.5, 12.9)])
        comedy_silence_verified = "volume=enable='between(t,12.500,12.900)':volume=0.001" in filt
        self.assertTrue(comedy_silence_verified)

        # loop_ending tail strictly clamped to 350–400ms
        tail_default = resolve_ending_pause_ms({"beat": "loop_ending", "narration": "Tại sao?"}, is_last=True)
        self.assertGreaterEqual(tail_default, 350)
        self.assertLessEqual(tail_default, 400)
        tail_clamped = resolve_ending_pause_ms({"beat": "loop_ending", "narration": "Tại sao?", "pause_after_ms": 800}, is_last=True)
        self.assertEqual(tail_clamped, 400)


if __name__ == "__main__":
    unittest.main()
