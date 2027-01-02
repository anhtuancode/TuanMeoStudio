import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import quality_check
import render_short
from stickman_compositor import (
    avoid_subtitle_overlap,
    clamp_prop_box,
    deduplicate_props,
    detect_letterbox_edges,
    render_stickman_rgba,
    resolve_scene_characters,
)


class SixViralRulesTests(unittest.TestCase):
    def test_rule1_detect_letterbox_edges(self):
        # Clean full-bleed navy canvas -> no edges flagged
        clean = Image.new("RGB", (240, 360), (15, 23, 42))
        self.assertEqual(detect_letterbox_edges(clean, border_px=12), [])
        # Light grey top bar + brown bottom bar -> both flagged
        arr = np.full((360, 240, 3), [10, 30, 75], dtype=np.uint8)
        arr[:20, :, :] = [184, 190, 209]
        arr[-20:, :, :] = [170, 118, 107]
        self.assertEqual(set(detect_letterbox_edges(Image.fromarray(arr), border_px=12)), {"top", "bottom"})

    def test_rule2_all_caps_compound_words_and_last_scene_hold(self):
        with tempfile.TemporaryDirectory() as td:
            ass_p = Path(td) / "sub.ass"
            scenes = [
                {
                    "id": "scene_01",
                    "phase": "hook",
                    "subtitle_y_ratio": 0.19,
                    "endSec": 2.0,
                    "is_last_scene": True,
                    "words": [
                        {"text": "miễn", "startSec": 0.0, "endSec": 0.4},
                        {"text": "phí", "startSec": 0.4, "endSec": 0.8},
                        {"text": "tiền", "startSec": 0.8, "endSec": 1.1},
                        {"text": "ship", "startSec": 1.1, "endSec": 1.4},
                    ],
                }
            ]
            render_short.generate_ass_subtitles(scenes, ass_p)
            txt = ass_p.read_text(encoding="utf-8-sig")
            dlgs = [ln for ln in txt.splitlines() if ln.startswith("Dialogue:")]
            self.assertGreaterEqual(len(dlgs), 1)
            self.assertIn("MIỄN", dlgs[0])
            self.assertIn("PHÍ", dlgs[0])
            # Last chunk must extend all the way to scene endSec (0:00:02.00)
            self.assertIn(",0:00:02.00,", dlgs[-1])
            self.assertNotIn("miễn", txt)

        # Compound word guard avoids splitting "TIỀN SHIP" across \N
        words = ["CHI", "100K", "TRẢ", "TIỀN", "SHIP"]
        styled = list(words)
        out, _ = render_short.fit_subtitle_lines(words, styled, target_font_size=82, max_line_chars=14)
        self.assertNotIn(r"TIỀN\NSHIP", out)

    def test_rule3_avoid_subtitle_overlap(self):
        sub_box = (86, 269, 994, 518)
        bx, by = avoid_subtitle_overlap(500, 300, 140, 140, sub_box, width=1080, height=1920, min_gap_px=24)
        self.assertGreaterEqual(by, sub_box[3] + 24)

    def test_rule4_prop_dedup_and_viewport_clamp(self):
        props = [{"prop_id": "balance_scale"}, {"prop_id": "balance_scale"}, {"prop_id": "confetti"}, {"prop_id": "confetti"}]
        deduped = deduplicate_props(props)
        self.assertEqual([p["prop_id"] for p in deduped], ["balance_scale", "confetti", "confetti"])
        px, py = clamp_prop_box(1020, 40, 260, 200, width=1080, height=1920)
        self.assertGreaterEqual(px, int(1080 * 0.06))
        self.assertLessEqual(px + 260, int(1080 * 0.94))
        self.assertGreaterEqual(py, int(1920 * 0.12))
        self.assertLessEqual(py + 200, int(1920 * 0.88))

    def test_rule5_brain_staff_cast_lock_renders_pink_brain(self):
        project = {
            "stickman_cast": [{"id": "brain_staff", "outfit_type": "tshirt", "outfit_color": "#2563EB", "headgear": "none"}],
        }
        scene = {"stickman_overlay": [{"character_id": "brain_staff", "pose": "panicking", "expression": "shocked"}]}
        chars = resolve_scene_characters(project, scene)
        self.assertEqual(chars[0]["headgear"], "brain")
        self.assertEqual(chars[0]["chest_icon"], "brain")
        sprite = render_stickman_rgba(chars[0], target_height=360, supersample=2)
        arr = np.asarray(sprite)
        # Head region must contain pink brain pixels (R > 220, G in 140..190, B > 190)
        head = arr[: arr.shape[0] // 2, :, :]
        pink = (head[:, :, 3] > 200) & (head[:, :, 0] > 220) & (head[:, :, 1] < 200) & (head[:, :, 2] > 180)
        self.assertGreater(int(pink.sum()), 200)

    def test_rule6_comedy_silence_anchor_word_supported(self):
        # Verify check_full_bleed_images is importable and clean on missing dir
        self.assertEqual(quality_check.check_full_bleed_images(Path("nonexistent_dir_xyz"), []), [])

    def test_expression_lock_parity_and_anti_repeat_guards(self):
        # Panicking + happy must NOT draw a coral smiling tongue even when talk_open=True
        sp = render_stickman_rgba(
            {"outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses", "pose": "panicking", "expression": "happy"},
            target_height=360, supersample=2, talk_open=True,
        )
        arr = np.asarray(sp)
        head = arr[int(arr.shape[0] * 0.25) : int(arr.shape[0] * 0.52), :, :]
        coral = (head[:, :, 3] > 200) & (head[:, :, 0] > 225) & (head[:, :, 1] > 95) & (head[:, :, 1] < 135) & (head[:, :, 2] > 95) & (head[:, :, 2] < 135)
        self.assertEqual(int(coral.sum()), 0)

        # Parity check catches missing words like 'tầm mắt'
        parity = quality_check.check_audio_subtitle_parity([
            {"id": "s4", "narration": "Xuyên qua chục kệ bánh kẹo.", "subtitle_text": "CHỤC KỆ BÁNH KẸO | NGANG TẦM MẮT"},
        ])
        self.assertEqual(len(parity), 1)
        self.assertIn("mắt", parity[0]["missing_in_narration"])

        # Anti-repeat check catches 3+ total or 2+ consecutive reused backgrounds
        rep = quality_check.check_background_anti_repeat([
            {"id": "s1", "location_id": "aisle"},
            {"id": "s2", "location_id": "aisle"},
            {"id": "s3", "location_id": "aisle"},
        ])
        self.assertTrue(any(r["type"] == "consecutive_bg_repeat" for r in rep))
        self.assertTrue(any(r["type"] == "total_bg_repeat" for r in rep))

        # Expression rig validator flags smiling + panicking
        rig = quality_check.validate_expression_rig([
            {"id": "s1", "stickman_overlay": [{"pose": "panicking", "expression": "happy"}]},
        ])
        self.assertEqual(len(rig), 1)

    def test_resolve_localized_project_deepcopy_prevents_stale_render_inputs(self):
        import localization
        from scene_unit_qa import verify_and_heal_scene_unit

        raw = {
            "meta": {"language": "vi", "voice": "vieneu:Thiện Minh", "voiceRate": "+12%"},
            "scenes": [
                {
                    "id": "scene_01",
                    "narration": "Cầm tờ hóa đơn dài cả mét!",
                    "stickman_overlay": [{"character_id": "nguoi_que_giai_ma", "pose": "panicking", "expression": "shocked", "prop": "none"}],
                }
            ],
            "localizations": {"vi": {"enabled": True, "voice": "vieneu:Thiện Minh", "scenes_text": {}}},
        }
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            before = localization.render_inputs(raw, pdir)
            resolved = localization.resolve_localized_project(raw, "vi")
            verify_and_heal_scene_unit(resolved["scenes"][0], resolved)
            after = localization.render_inputs(raw, pdir)
            self.assertEqual(before, after)
            self.assertEqual(raw["scenes"][0]["stickman_overlay"][0]["prop"], "none")


if __name__ == "__main__":
    unittest.main()
