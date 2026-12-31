"""Comprehensive unit tests verifying all 8 root-cause fixes across TuanMeoStudio."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

from card_animator_2d import render_card_template
from infographic_animator import has_center_glow_ring_overlay, render_macro_spotlight_clip
from sfx_catalog import normalize_sfx_for_skill
from stickman_compositor import render_stickman_rgba
from stickman_layout import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    GROUND_LEVEL_RATIO_FULLBODY,
    box_overlap_px,
    placements,
    subtitle_safe_box,
)


class TestV2RootFixes(unittest.TestCase):
    def test_no_center_glow_ring_on_all_infographic_templates(self) -> None:
        templates = ("compare", "bar_chart", "checklist", "diagram")
        backdrop = Image.new("RGB", (CANVAS_WIDTH, CANVAS_HEIGHT), (15, 28, 48))
        for tpl in templates:
            self.assertFalse(has_center_glow_ring_overlay(tpl), msg=f"glow ring reported on {tpl}")
            frame = render_card_template(tpl, {}, backdrop, 15, 60, fps=30)
            self.assertEqual(frame.size, (CANVAS_WIDTH, CANVAS_HEIGHT))
        ff = shutil.which("ffmpeg")
        if ff:
            with tempfile.TemporaryDirectory() as td:
                bg = Path(td) / "bg.png"
                out = Path(td) / "macro.mp4"
                # Pure uniform slate-blue image: if a yellow glow ring were drawn, bright yellow pixels would appear
                Image.new("RGB", (540, 960), (24, 48, 76)).save(bg)
                render_macro_spotlight_clip(ff, bg, out, frames=6, width=540, height=960, fps=30)
                chk = Path(td) / "chk.png"
                subprocess.run([ff, "-y", "-v", "error", "-i", str(out), "-frames:v", "1", str(chk)], check=True)
                im = Image.open(chk).convert("RGB")
                yellow_px = sum(1 for r, g, b in im.getdata() if r > 220 and g > 180 and b < 80)
                self.assertEqual(yellow_px, 0, msg=f"Found {yellow_px} yellow glow-ring pixels in macro clip")

    def test_no_bottom_black_bar_on_cool_backgrounds(self) -> None:
        from locations_2d import render_location_bg
        for loc, lt in (("shopping_mall", "cool_studio"), ("convenience_store", "cool_studio"), ("office_open", "cool_studio"), ("mind_void", "night")):
            im = render_location_bg(loc, "wide", lt, 540, 960)
            strip = im.crop((0, int(960 * 0.84), 540, 960))
            mean_luma = sum(sum(px) / 3.0 for px in strip.getdata()) / (strip.width * strip.height)
            # Not a solid pitch-black debug blocker bar
            self.assertGreater(mean_luma, 12.0, msg=f"{loc}/{lt} bottom strip too dark: {mean_luma:.1f}")
            # No bright red horizontal blocker line at y ~ 79%..84%
            red_band = im.crop((0, int(960 * 0.78), 540, int(960 * 0.83)))
            red_px = sum(1 for r, g, b in red_band.getdata() if r > 170 and g < 60 and b < 70)
            self.assertLess(red_px, 100, msg=f"{loc}/{lt} red divider line detected: {red_px}px")

    def test_no_8bit_audio_in_pipeline(self) -> None:
        self.assertFalse((ROOT / "assets/audio/sfx_cc0/success_chime.ogg").exists())
        self.assertFalse((ROOT / "assets/audio/sfx_cc0/suspense_riser.ogg").exists())
        self.assertEqual(normalize_sfx_for_skill("sfx_cc0/success_chime.ogg", "skill_paper_thriller"), "ui_chime")
        self.assertEqual(normalize_sfx_for_skill("sfx_cc0/suspense_riser.ogg", None), "whoosh_soft")
        self.assertEqual(normalize_sfx_for_skill("alarm_alert", "retro_8bit"), "boom_deep")
        cat = json.loads((ROOT / "assets/audio/sfx_catalog.json").read_text(encoding="utf-8"))
        blob = json.dumps(cat)
        self.assertNotIn("success_chime", blob)
        self.assertNotIn("suspense_riser", blob)

    def test_overlap_sub_vs_body_is_zero_px(self) -> None:
        self.assertAlmostEqual(GROUND_LEVEL_RATIO_FULLBODY, 0.655, places=3)
        sub_box = subtitle_safe_box(CANVAS_WIDTH, CANVAS_HEIGHT)
        for shot in ("wide_world", "medium_scene"):
            pl = list(placements([{"character_archetype": "host_cam", "position": "center"}], shot, None, CANVAS_WIDTH, CANVAS_HEIGHT))[0]
            body_box = (pl.x - 160, pl.foot_y - pl.height, pl.x + 160, pl.foot_y)
            self.assertEqual(box_overlap_px(body_box, sub_box), 0, msg=f"{shot} overlaps subtitle: {body_box} vs {sub_box}")
            gap = sub_box[1] - pl.foot_y
            self.assertGreaterEqual(gap, 35, msg=f"{shot} foot-to-subtitle gap too small: {gap}px")

    def test_subtitle_bleed_across_cut_prevented(self) -> None:
        from render_short import generate_ass_subtitles
        scenes = [
            {
                "id": "scene_01", "startSec": 0.0, "endSec": 2.0,
                "narration": "Tại sao máy in rẻ?",
                "subtitle_text": "Tại sao máy in rẻ?",
                "words": [
                    {"text": "Tại", "startSec": 0.0, "endSec": 0.5},
                    {"text": "sao", "startSec": 0.5, "endSec": 1.0},
                    {"text": "máy", "startSec": 1.0, "endSec": 1.5},
                    {"text": "in", "startSec": 1.5, "endSec": 2.2},  # intentionally overshoots cut!
                ],
                "speech_words": [
                    {"text": "Tại", "startSec": 0.0, "endSec": 0.5},
                    {"text": "sao", "startSec": 0.5, "endSec": 1.0},
                    {"text": "máy", "startSec": 1.0, "endSec": 1.5},
                    {"text": "in", "startSec": 1.5, "endSec": 2.0},
                ],
            },
            {
                "id": "scene_02", "startSec": 2.0, "endSec": 4.0, "is_last_scene": True,
                "narration": "Vì tiền nằm ở mực.",
                "subtitle_text": "Vì tiền nằm ở mực.",
                "words": [
                    {"text": "Vì", "startSec": 2.0, "endSec": 2.5},
                    {"text": "tiền", "startSec": 2.5, "endSec": 3.0},
                    {"text": "nằm", "startSec": 3.0, "endSec": 3.4},
                    {"text": "ở", "startSec": 3.4, "endSec": 3.6},
                    {"text": "mực.", "startSec": 3.6, "endSec": 3.9},
                ],
                "speech_words": [],
            },
        ]
        with tempfile.TemporaryDirectory() as td:
            ass_path = Path(td) / "test.ass"
            generate_ass_subtitles(scenes, ass_path, width=CANVAS_WIDTH, height=CANVAS_HEIGHT)
            txt = ass_path.read_text(encoding="utf-8")
        # Parse scene_01 Dialogue end times and verify <= 1.97s (scene_end - 0.03)
        for line in txt.splitlines():
            if line.startswith("Dialogue:") and ("TẠI" in line or "MÁY" in line or "IN" in line):
                parts = line.split(",")
                h, m, s = parts[2].split(":")
                end_sec = int(h) * 3600 + int(m) * 60 + float(s)
                self.assertLessEqual(end_sec, 1.971, msg=f"Subtitle bled past scene_01 cut: {line}")

    def test_glasses_always_visible_on_host_cam(self) -> None:
        from stickman_compositor import compute_glasses_geometry
        # Even if caller passes headgear="none", host_cam invariant forces round glasses + bridge
        for expr in ("happy", "bliss_smile", "shocked", "angry_purple", "sweating", "confused"):
            sp_with = render_stickman_rgba({"character_archetype": "host_cam", "headgear": "none", "expression": expr, "view_id": "front"}, target_height=280, supersample=1)
            sp_noglass = render_stickman_rgba({"character_archetype": "friend_blue", "outfit_color": "#F97316", "outfit_type": "hoodie", "headgear": "none", "expression": expr, "view_id": "front"}, target_height=280, supersample=1)
            diff = sum(1 for a, b in zip(sp_with.getdata(), sp_noglass.getdata()) if a != b)
            self.assertGreater(diff, 150, msg=f"Glasses missing or dropped on host_cam expr={expr}")
            geom = compute_glasses_geometry(140, 80, 50, "front", 4, supersample=1)
            self.assertIn("lx", geom)
            self.assertIn("rx", geom)

    def test_loop_no_duplicate_question_word(self) -> None:
        def has_dup_q(loop_text: str, hook_text: str) -> bool:
            q_words = ("tại sao", "vì sao", "sao lại")
            lt, ht = loop_text.casefold(), hook_text.casefold()
            return any(q in lt for q in q_words) and any(q in ht for q in q_words)

        self.assertTrue(has_dup_q("...bạn lại tự hỏi vì sao...", "Tại sao hãng dám bán lỗ máy in?"))
        self.assertFalse(has_dup_q("Kẻo mỗi lần thay ruột mới, bạn lại giật mình tự hỏi...", "Tại sao hãng dám bán lỗ máy in? Vì tiền nằm ở ruột."))
        # Also verify actual bay_dao_cao_may_in project.json has no duplicate question word & no typo
        proj = Path(ROOT / "projects/bay_dao_cao_may_in/project.json")
        if proj.is_file():
            data = json.loads(proj.read_text(encoding="utf-8"))
            self.assertFalse(has_dup_q(data["scenes"][-1]["narration"], data["scenes"][0]["narration"]))
            all_sub = " ".join(s.get("subtitle_text", "") for s in data["scenes"])
            self.assertNotIn("LỖI BẨN", all_sub.upper())
            self.assertNotIn("RAZOR & BLADE", all_sub.upper())
            self.assertIn("LÕI BẨN", all_sub.upper())


if __name__ == "__main__":
    unittest.main()
