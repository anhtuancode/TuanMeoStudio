import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from camera_motion import camera_filter
from edit_styles import (
    DEFAULT_EDIT_STYLE,
    EDIT_STYLE_IDS,
    apply_anti_monotony_motions,
    normalize_ass_bgr,
    normalize_counter_badge_spec,
    resolve_edit_style,
    resolve_style_name,
)
import render_short
from stickman_animator import StageCamera25D, draw_counter_badge_pill


class AiDirectorTests(unittest.TestCase):
    def test_five_presets_and_backward_compat_fallback(self):
        self.assertEqual(
            set(EDIT_STYLE_IDS),
            {"comedy_fast", "mystery_thriller", "science_explainer", "debunk_shock", "story_emotional"},
        )
        # Legacy project without edit_style falls back cleanly to science_explainer
        self.assertEqual(resolve_style_name({}, {}), DEFAULT_EDIT_STYLE)
        self.assertEqual(resolve_style_name({"edit_style": "unknown_xyz"}, {}), DEFAULT_EDIT_STYLE)
        # Scene style_override overrides project edit_style
        proj = {"edit_style": "comedy_fast"}
        twist_sc = {"style_override": "mystery_thriller"}
        self.assertEqual(resolve_style_name(proj, {}), "comedy_fast")
        self.assertEqual(resolve_style_name(proj, twist_sc), "mystery_thriller")
        self.assertEqual(resolve_edit_style(proj, twist_sc)["vignette"], "PI/4")
        self.assertIn("bs=0.08", resolve_edit_style(proj, twist_sc)["color_filter"])

    def test_anti_monotony_breaks_triple_repeat_and_enforces_debunk_hook(self):
        scenes = [
            {"id": "scene_01", "motion": "slow_zoom_in"},
            {"id": "scene_02", "motion": "slow_zoom_in"},
            {"id": "scene_03", "motion": "slow_zoom_in"},
            {"id": "scene_04", "motion": "zoom_out"},
        ]
        out = apply_anti_monotony_motions(scenes, edit_style="debunk_shock")
        self.assertTrue(out[0].get("flash_in"))
        self.assertEqual(out[0]["motion"], "punch_shake")
        # Three consecutive identical motions never survive
        scenes2 = [{"motion": "zoom_out"} for _ in range(4)]
        out2 = apply_anti_monotony_motions(scenes2, edit_style="science_explainer")
        self.assertNotEqual(out2[0]["motion"], out2[2]["motion"])

    def test_arc_dolly_in_ffmpeg_and_25d_parallax(self):
        vf = camera_filter(
            1080, 1920, 30, 90, "arc_dolly_in",
            color_filter="colorbalance=rs=-0.06:gs=-0.02:bs=0.08",
            vignette_override="PI/4",
        )
        self.assertIn("sin(PI*", vf)
        self.assertIn("colorbalance=rs=-0.06:gs=-0.02:bs=0.08", vf)
        self.assertIn("vignette=PI/4", vf)
        # 2.5D camera accepts independent BG zoom and counter-phase offset
        bg = Image.new("RGBA", (1400, 2400), (20, 30, 50, 255))
        cam = StageCamera25D(cam_x=-30.0, actor_zoom=1.16, out_w=1080, out_h=1920)
        rendered = cam.render_bg(bg, bg_zoom_override=1.08, bg_offset_x=75.0)
        self.assertEqual(rendered.size, (1080, 1920))

    def test_ass_subtitle_style_pop_ms_scale_and_bgr(self):
        self.assertEqual(normalize_ass_bgr("&H3C4CE7&"), "&H003C4CE7&")
        with tempfile.TemporaryDirectory() as td:
            ass_path = Path(td) / "sub.ass"
            render_short.generate_ass_subtitles(
                [
                    {
                        "id": "scene_03",
                        "phase": "twist",
                        "subtitle_pop_ms": 180,
                        "subtitle_highlight_bgr": "&H003C4CE7&",
                        "subtitle_highlight_scale": 125,
                        "highlight_words": ["SỐC"],
                        "subtitle_y_ratio": 0.2,
                        "endSec": 1.0,
                        "words": [
                            {"text": "QUÁ", "startSec": 0.0, "endSec": 0.4},
                            {"text": "SỐC", "startSec": 0.4, "endSec": 0.8},
                        ],
                    }
                ],
                ass_path,
            )
            dlg = next(ln for ln in ass_path.read_text(encoding="utf-8-sig").splitlines() if ln.startswith("Dialogue:"))
            self.assertIn(r"\t(0,90,\fscx108\fscy108)\t(90,180,\fscx100\fscy100)", dlg)
            self.assertIn(r"\c&H003C4CE7&\fscx125\fscy125}SỐC", dlg)
            self.assertNotIn(r"{\r}", dlg)

    def test_counter_badge_top_pill_label_and_numeric(self):
        self.assertEqual(normalize_counter_badge_spec("01:00 SÁNG")["label"], "01:00 SÁNG")
        base = Image.new("RGBA", (1080, 1920), (240, 240, 240, 255))
        drawn = draw_counter_badge_pill(base.copy(), {"label": "01:00 SÁNG"}, progress=1.0, width=1080, height=1920)
        # Pixel at top pill center (y ~= 13% -> 249..333) changed from light grey to dark pill / yellow text
        px = drawn.getpixel((540, int(1920 * 0.13) + 12))
        self.assertLess(sum(px[:3]), 300)


if __name__ == "__main__":
    unittest.main()
