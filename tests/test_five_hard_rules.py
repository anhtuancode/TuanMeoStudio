import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from infographic_animator import INFOGRAPHIC_ANIMS, check_infographic_spelling
import render_short
from stickman_compositor import resolve_pose_name, resolve_prop_name


class FiveHardRulesTests(unittest.TestCase):
    def test_rule1_long_subtitle_stays_within_82_percent_safe_width(self):
        words = ["HỌ", "CŨNG", "ĐANG", "BẬN"]
        styled = [
            "HỌ",
            r"{\c&H0000D7FF&\fscx122\fscy122}CŨNG{\c&H00FFFFFF&\fscx100\fscy100}",
            r"{\c&H0000D7FF&\fscx122\fscy122}ĐANG{\c&H00FFFFFF&\fscx100\fscy100}",
            r"{\c&H0000D7FF&\fscx122\fscy122}BẬN{\c&H00FFFFFF&\fscx100\fscy100}",
        ]
        line_txt, eff_fs = render_short.fit_subtitle_lines(
            words, styled, target_font_size=82, hl_flags=[False, True, True, True], hl_scale=1.22
        )
        # Must either wrap into 2 balanced lines or shrink font so every rendered line <= 885px
        for plain_seg in (["HỌ CŨNG", "ĐANG BẬN"] if r"\N" in line_txt else ["HỌ CŨNG ĐANG BẬN"]):
            w_px = render_short._measure_ass_text_px(plain_seg, eff_fs)
            self.assertLessEqual(w_px, render_short.SUBTITLE_MAX_TEXT_WIDTH)
        self.assertLessEqual(render_short.SUBTITLE_MAX_TEXT_WIDTH, int(1080 * 0.82))

    def test_rule2_hard_cut_default_and_no_infographic_crossfade(self):
        info_sc = {"shot_type": "macro_object_only", "cast_ids": [], "stickman_overlay": [], "transition": "fade"}
        info_sc_2 = {"shot_type": "macro_object_only", "cast_ids": [], "stickman_overlay": [], "transition": "smoothleft"}
        char_sc = {"cast_ids": ["nguoi_que_giai_ma"], "stickman_overlay": [{"character_id": "nguoi_que_giai_ma"}]}
        self.assertEqual(render_short.resolve_scene_transition(None, {}), "cut")
        self.assertEqual(render_short.resolve_scene_transition(char_sc, info_sc), "cut")
        self.assertEqual(render_short.resolve_scene_transition(info_sc, info_sc_2), "cut")
        self.assertEqual(render_short.resolve_scene_transition(info_sc, char_sc), "cut")

    def test_rule3_infographic_anim_types_registered(self):
        for name in ("spinning_reel", "memory_priority_cards", "spotlight_split"):
            self.assertIn(name, INFOGRAPHIC_ANIMS)

    def test_rule4_no_silent_fallback_to_magnifier_cap_or_stick(self):
        self.assertEqual(resolve_prop_name("unknown_magic_wand"), "none")
        self.assertEqual(resolve_prop_name(""), "none")
        self.assertEqual(resolve_prop_name("remote_control"), "remote")
        self.assertEqual(resolve_pose_name("hands_on_head"), "panicking")

    def test_rule5_spellcheck_and_comedy_silence_60db_04s(self):
        issues = check_infographic_spelling(["PHÁT LẬP LÚC 01:00 SÁNG", "PHÁT LẶP LÚC 01:00 SÁNG"])
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["found"], "PHÁT LẬP")
        self.assertEqual(issues[0]["suggestion"], "PHÁT LẶP")
        flt = render_short.build_comedy_silence_filter([(9.0, 9.4)])
        self.assertIn("volume=enable='between(t,9.000,9.400)':volume=0.001", flt)


if __name__ == "__main__":
    unittest.main()
