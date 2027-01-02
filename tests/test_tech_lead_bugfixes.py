"""Targeted unit tests for whiteboard guard/auto-fit, smart subtitle safe-zone, script QA, SFX & artifacts."""
from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from director_skill_router import _prepare_whiteboard_side_base, render_whiteboard_side_image
from quality_check import (
    check_background_diversity,
    check_hook_body_redundancy,
    check_number_fact_sync,
    normalize_vietnamese_numbers_for_subtitle,
    validate_script_quality,
)
import render_short
from script_generator import _deterministic_script_issues
from sfx_catalog import normalize_sfx_for_skill, resolve_sfx_cue
from stickman_animator import _render_shock_burst
from stickman_compositor import (
    HARD_EMPTY_BG_NEGATIVE,
    enforce_stickman_bg_prompt,
    extract_whiteboard_content,
    has_valid_whiteboard_content,
    merge_hard_bg_negative,
    sanitize_background_prompt,
)


class TechLeadBugfixTests(unittest.TestCase):
    def test_empty_whiteboard_fallback_and_autofit_height(self):
        self.assertFalse(has_valid_whiteboard_content({"layout_type": "whiteboard_side"}))
        self.assertFalse(has_valid_whiteboard_content({"layout_type": "whiteboard_side", "whiteboard_items": ["only one"]}))
        self.assertTrue(has_valid_whiteboard_content({"diagram_steps": ["A", "B", "C"]}))
        self.assertTrue(has_valid_whiteboard_content({"whiteboard_items": ["One", "Two"]}))
        self.assertEqual(extract_whiteboard_content({"diagram_steps": ["X", "Y"]})[0], ["X", "Y"])

        with tempfile.TemporaryDirectory() as td:
            bg = Path(td) / "bg.png"
            out_empty = Path(td) / "empty.png"
            # Distinct flat teal background so we verify NO white box is drawn on fallback
            Image.new("RGB", (1080, 1920), (30, 90, 120)).save(bg, "PNG")
            proj = {
                "stickman_cast": [{"id": "host", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"}],
            }
            empty_sc = {
                "id": "scene_03",
                "layout_type": "whiteboard_side",
                "shot_type": "medium_scene",
                "stickman_overlay": [{"character_id": "host", "expression": "neutral", "pose": "standing", "position": "left", "facing": "right"}],
            }
            render_whiteboard_side_image(bg, out_empty, empty_sc, proj)
            with Image.open(out_empty) as im:
                # Top-center pixel (where empty whiteboard used to sit) must stay dark teal, not white
                r, g, b = im.getpixel((540, 320))
                self.assertLess(r + g + b, 300)

            # Valid whiteboard with 3 short diagram steps must auto-fit height < 50% of 1920px frame
            valid_sc = {
                **empty_sc,
                "board_title": "CƠ CHẾ DÉJÀ VU",
                "diagram_steps": ["NHÌN CẢNH MỚI", "CHẬP MẠCH 0.1s", "LƯU NHẦM KHO CŨ"],
                "board_hide_bullets": True,
            }
            _, meta = _prepare_whiteboard_side_base(bg, valid_sc, proj, width=1080, height=1920)
            bx0, by0, bx1, by1 = meta["board_box"]
            board_h_ratio = (by1 - by0) / 1920.0
            self.assertLess(board_h_ratio, 0.45)
            self.assertGreater(board_h_ratio, 0.15)

        findings = validate_script_quality({"scenes": [{"id": "scene_03", "layout_type": "whiteboard_side"}]})
        self.assertTrue(any(f["type"] == "empty_whiteboard" and f["scene_id"] == "scene_03" for f in findings))

    def test_smart_subtitle_safe_zone_and_digit_normalization(self):
        # Single locked SUBTITLE_Y_RATIO (0.735) across all shot types/layouts
        from stickman_layout import SUBTITLE_Y_RATIO as fixed_y
        y_close = render_short.resolve_subtitle_y_ratio({"shot_type": "close_reaction", "phase": "hook_horror"})
        self.assertEqual(y_close, fixed_y)

        y_badge = render_short.resolve_subtitle_y_ratio({"shot_type": "close_reaction", "has_counter_badge": True})
        self.assertEqual(y_badge, fixed_y)
        dialogue = {"active_speaker_id": "a", "stickman_overlay": [{"character_id": "a"}, {"character_id": "b"}]}
        self.assertEqual(render_short.resolve_subtitle_y_ratio(dialogue), fixed_y)

        # Whiteboard side also stays locked to the single SUBTITLE_Y_RATIO constant
        self.assertEqual(render_short.resolve_subtitle_y_ratio({"layout_type": "whiteboard_side"}), fixed_y)

        # Explicit override is always respected
        self.assertEqual(render_short.resolve_subtitle_y_ratio({"shot_type": "close_reaction", "subtitle_y_ratio": 0.42}), 0.42)

        # Spoken Vietnamese numbers convert to compact digits in subtitles
        self.assertEqual(normalize_vietnamese_numbers_for_subtitle("Hơn bảy mươi phần trăm người"), "Hơn 70% người")
        self.assertEqual(normalize_vietnamese_numbers_for_subtitle("chập mạch không phẩy một giây"), "chập mạch 0.1s")
        self.assertEqual(normalize_vietnamese_numbers_for_subtitle("một tích tắc thôi"), "một tích tắc thôi")

        with tempfile.TemporaryDirectory() as td:
            ass_path = Path(td) / "smart.ass"
            render_short.generate_ass_subtitles(
                [
                    {
                        "id": "scene_01",
                        "phase": "hook_horror",
                        "shot_type": "close_reaction",
                        "endSec": 2.0,
                        "words": [
                            {"text": "bảy", "startSec": 0.0, "endSec": 0.3},
                            {"text": "mươi", "startSec": 0.3, "endSec": 0.6},
                            {"text": "phần", "startSec": 0.6, "endSec": 0.9},
                            {"text": "trăm", "startSec": 0.9, "endSec": 1.2},
                        ],
                    },
                    {
                        "id": "scene_03",
                        "phase": "tension",
                        "layout_type": "whiteboard_side",
                        "startSec": 2.0,
                        "endSec": 3.5,
                        "words": [
                            {"text": "BA", "startSec": 2.0, "endSec": 2.5},
                            {"text": "BƯỚC", "startSec": 2.5, "endSec": 3.0},
                        ],
                    },
                ],
                ass_path,
            )
            dlgs = [ln for ln in ass_path.read_text(encoding="utf-8-sig").splitlines() if ln.startswith("Dialogue:")]
            self.assertEqual(len(dlgs), 2)
            self.assertIn(r"\pos(540,1411)", dlgs[0])
            self.assertIn("70%", dlgs[0])
            self.assertIn(r"\pos(540,1411)", dlgs[1])

    def test_number_sync_redundancy_and_background_diversity(self):
        # Polarity contradiction ("gần" vs "HƠN") must fail
        bad_sync = check_number_fact_sync(
            "Hiện tượng này khiến gần bảy mươi phần trăm người tin mình sống kiếp trước.",
            "HƠN 70% CON NGƯỜI TIN KIẾP TRƯỚC!",
        )
        self.assertTrue(bad_sync)
        # Matching polarity & value must pass
        good_sync = check_number_fact_sync(
            "Hơn bảy mươi phần trăm con người từng tin mình sống kiếp trước.",
            "HƠN 70% CON NGƯỜI!",
        )
        self.assertEqual(good_sync, [])

        # Hook vs body > 50% keyword overlap must trigger redundancy finding
        scenes = [
            {"id": "scene_01", "location_id": "brain_room", "narration": "Hơn bảy mươi phần trăm con người từng tin mình sống kiếp trước khi gặp hiện tượng này!"},
            {"id": "scene_02", "location_id": "cafe", "narration": "Đó gọi là Déjà vu khi não vừa lưu nhầm thư mục thôi."},
            {"id": "scene_03", "location_id": "brain_room", "narration": "Hiện tượng này từng khiến gần bảy mươi phần trăm loài người tin mình sống kiếp trước."},
            {"id": "scene_04", "location_id": "brain_room", "narration": "Khi nhìn cảnh mới thông tin đi vào ngăn hiện tại."},
            {"id": "scene_05", "location_id": "street", "narration": "Lúc bạn mệt mỏi mạch điện thái dương chập nhẹ."},
        ]
        reds = check_hook_body_redundancy(scenes, threshold=0.50)
        self.assertEqual([r["scene_id"] for r in reds], ["scene_03"])

        # Step A.5 deterministic critic must also flag both issues
        det = _deterministic_script_issues(
            {
                "scenes": [
                    {**scenes[0], "subtitle_text": "HƠN 70% TIN KIẾP TRƯỚC!"},
                    {**scenes[2], "subtitle_text": "HƠN 70% TIN KIẾP TRƯỚC!"},
                    *[
                        {
                            "id": f"scene_{i:02d}",
                            "narration": "Một câu nội dung khác biệt hoàn toàn không liên quan gì đến câu mở đầu.",
                            "subtitle_text": "KHÁC BIỆT HOÀN TOÀN",
                        }
                        for i in range(3, 9)
                    ],
                ]
            },
            duration=30,
        )
        self.assertTrue(any("Lệch từ khóa định lượng" in msg for msg in det))
        self.assertTrue(any("lặp" in msg for msg in det))

        # Background diversity: brain_room used 3 times (> 2) must be flagged
        bg_reps = check_background_diversity(scenes, max_per_location=2)
        self.assertEqual(len(bg_reps), 1)
        self.assertEqual(bg_reps[0]["location_id"], "brain_room")
        self.assertEqual(bg_reps[0]["count"], 3)

    def test_pause_padding_modern_sfx_and_shock_burst_shoulder_clean(self):
        # Transition pause_after_ms >= 150ms
        self.assertEqual(
            render_short.resolve_scene_pause_ms(
                {"narration": "Chuyển đoạn.", "beat": "setup", "pause_after_ms": 80},
                is_last=False,
                next_sc={"beat": "rising_tension"},
            ),
            150,
        )
        self.assertEqual(
            render_short.resolve_scene_pause_ms(
                {"narration": "Giải thích bảng.", "layout_type": "whiteboard_side", "pause_after_ms": 50},
                is_last=False,
                next_sc={"layout_type": "standard"},
            ),
            150,
        )
        # Same beat & standard layout preserves explicit 80ms
        self.assertEqual(
            render_short.resolve_scene_pause_ms(
                {"narration": "Đoạn giữa.", "beat": "setup", "pause_after_ms": 80},
                is_last=False,
                next_sc={"beat": "setup"},
            ),
            80,
        )

        # Modern SFX cues exist and remap harsh 8-bit/horn cues across ALL modern storytelling skills
        self.assertIsNotNone(resolve_sfx_cue("soft_pop"))
        self.assertIsNotNone(resolve_sfx_cue("ui_chime"))
        self.assertIsNotNone(resolve_sfx_cue("gavel_hit"))
        self.assertIsNotNone(resolve_sfx_cue("soft_whoosh"))
        self.assertIsNotNone(resolve_sfx_cue("paper_rustle"))
        self.assertIsNotNone(resolve_sfx_cue("low_boom"))
        self.assertIsNotNone(resolve_sfx_cue("bass_thud"))
        self.assertEqual(normalize_sfx_for_skill("success_chime", "psych_explainer"), "ui_chime")
        for sk in (
            "skill_meme_story",
            "skill_amber_retro_noir",
            "skill_paper_thriller",
            "skill_whiteboard_explainer",
            "mystery_case",
        ):
            self.assertEqual(normalize_sfx_for_skill("success_chime", sk), "ui_chime")
            self.assertEqual(normalize_sfx_for_skill("suspense_riser", sk), "whoosh_soft")
            self.assertEqual(normalize_sfx_for_skill("alarm_alert", sk), "boom_deep")
            self.assertEqual(normalize_sfx_for_skill("comic_cut", sk), "soft_pop")
        self.assertEqual(normalize_sfx_for_skill("success_chime", "retro_8bit"), "ui_chime")
        self.assertEqual(normalize_sfx_for_skill("sfx_cc0/success_chime.ogg", "skill_paper_thriller"), "ui_chime")
        self.assertEqual(normalize_sfx_for_skill("sfx_cc0/suspense_riser.ogg", None), "whoosh_soft")

        # build_sfx_filter enforces clean audible gain [0.22..0.42] and afade before adelay
        flt = render_short.build_sfx_filter(2, 1500, 0.70, 0.40, "[sfx_2]")
        self.assertIn("afade=t=in:st=0:d=0.020", flt)
        self.assertIn("afade=t=out:st=0.370:d=0.030", flt)
        self.assertLess(flt.index("afade=t=out"), flt.index("adelay=1500|1500"))
        self.assertIn("volume=0.294[sfx_2]", flt)
        flt_short = render_short.build_sfx_filter(3, 500, 1.0, 0.04, "[sfx_3]")
        self.assertIn("volume=0.420[sfx_3]", flt_short)
        self.assertIn("afade=t=out:st=0.024:d=0.016", flt_short)

        # Shock burst must have zero visible pixels in the lower shoulder cone directly below center
        burst = _render_shock_burst(size=360)
        px = burst.load()
        lower_hits = sum(
            1
            for y in range(250, 360)
            for x in range(120, 240)
            if px[x, y][3] > 0
        )
        self.assertEqual(lower_hits, 0)

    def test_bg_prompt_sanitizer_and_hard_negative(self):
        dirty = "Vertical 9:16 2D flat cartoon, close up of shop owner holding a map in front of rustic sign"
        cleaned = sanitize_background_prompt(dirty)
        self.assertNotIn("shop owner", cleaned.lower())
        self.assertNotIn("holding a map", cleaned.lower())
        self.assertIn("blank unpainted wooden board", cleaned.lower())

        enforced = enforce_stickman_bg_prompt(
            {"image_prompt": dirty, "shot_type": "medium_scene", "stickman_overlay": [{"character_id": "host"}]}
        )
        self.assertLessEqual(len(enforced), 2048)
        self.assertIn("NO gibberish words", enforced)
        self.assertIn("strictly NO people", enforced)
        self.assertEqual(merge_hard_bg_negative(""), HARD_EMPTY_BG_NEGATIVE)
        self.assertTrue(merge_hard_bg_negative("blurry").startswith(HARD_EMPTY_BG_NEGATIVE))

    def test_reuse_bg_from_location_continuity(self):
        import json
        import image_engine
        from image_adapters.cloudflare import CloudflareAdapter

        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            scenes_dir = folder / "scenes"
            scenes_dir.mkdir()
            bg_src = scenes_dir / "scene_01_bg.png"
            Image.new("RGB", (360, 640), (40, 60, 90)).save(bg_src, "PNG")
            proj_path = folder / "project.json"
            proj = {
                "style_ref": "stickman_2d_on_3d",
                "render_mode": "sprite_overlay",
                "stickman_cast": [{"id": "host", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"}],
                "scenes": [
                    {"id": "scene_01", "location_id": "courtroom", "stickman_overlay": [{"character_id": "host"}]},
                    {
                        "id": "scene_02",
                        "location_id": "courtroom",
                        "reuse_bg_from": "scene_01",
                        "stickman_overlay": [{"character_id": "host", "pose": "panicking"}],
                    },
                ],
            }
            proj_path.write_text(json.dumps(proj), encoding="utf-8")
            with patch.object(CloudflareAdapter, "generate") as mock_gen:
                manifest = image_engine.process_project(proj_path, "cloudflare", "scene_02", force=True)
                mock_gen.assert_not_called()
            self.assertTrue((scenes_dir / "scene_02_bg.png").is_file())
            self.assertTrue((scenes_dir / "scene_02.png").is_file())
            state = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(state["scenes"]["scene_02"]["reuse_bg_from"], "scene_01")
            self.assertEqual(state["scenes"]["scene_02"]["provider"], "reuse:scene_01")

    def test_ass_subtitle_min_chunk_duration_450ms(self):
        # Simulate rapid hook words where initial 3-word chunking would flash < 300ms
        words = [
            {"text": "Vẽ", "startSec": 0.00, "endSec": 0.10},
            {"text": "bịa", "startSec": 0.10, "endSec": 0.20},
            {"text": "làng", "startSec": 0.20, "endSec": 0.28},
            {"text": "giả", "startSec": 0.28, "endSec": 0.65},
            {"text": "để", "startSec": 0.65, "endSec": 1.00},
            {"text": "bẫy", "startSec": 1.00, "endSec": 1.40},
            {"text": "trộm", "startSec": 1.40, "endSec": 1.85},
        ]
        chunks = render_short._build_subtitle_chunks(
            [{"words": words, "startSec": 0.0, "endSec": 2.0}],
            min_chunk_ms=450,
        )
        self.assertGreaterEqual(len(chunks), 2)
        for i, c in enumerate(chunks):
            dur_ms = (c["end_sec"] - c["start_sec"]) * 1000.0
            self.assertGreaterEqual(dur_ms, 449.0, f"chunk {i} too short: {dur_ms:.1f}ms")
            if i + 1 < len(chunks):
                self.assertLessEqual(c["end_sec"], chunks[i + 1]["start_sec"] + 1e-6)
        flat = [w["text"] for c in chunks for w in c["words"]]
        self.assertEqual(flat, [w["text"] for w in words])


if __name__ == "__main__":
    unittest.main()
