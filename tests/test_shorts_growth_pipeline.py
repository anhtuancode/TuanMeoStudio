"""Comprehensive $0 unit tests for Que Xuong Phim 9:16 Shorts growth pipeline (Checklist 1–11)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import phase2_common
import render_short
from card_animator_2d import card_content_box, render_card_template
from expressions_2d import enforce_beat_expression_and_icon
from script_generator import (
    BG_HARD_EMPTY_TAIL,
    _FORBIDDEN_HOOK_RE,
    fallback_close_sentence,
    is_grammatical_loop,
    sanitize_bg_image_prompt,
    scene_plan_for_duration,
    word_budget_for_duration,
)
from seo_generator import (
    BLOCKED_JUNK_HASHTAGS,
    MAX_TITLE_LEN,
    _format_hashtag_line,
    build_offline_seo_fallback,
    normalize_seo,
)
from stickman_animator import compute_rms_mouth_states
from stickman_archetypes import resolve_archetype_strict
from stickman_compositor import (
    PROP_REGISTRY,
    SCALE_BY_SHOT,
    compose_layered_frame,
    compute_glasses_geometry,
    crop_close_reaction_sprite,
    render_stickman_rgba,
    resolve_prop_strict,
)
from stickman_layout import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    REACTION_ICON_SUBTITLE_GAP_PX,
    SUBTITLE_Y_RATIO,
    box_overlap_px,
    graphic_safe_box,
    is_duplicate_graphic_text,
    subtitle_safe_box,
)
from vision_qa import build_contact_sheet, render_procedural_cool_fallback_bg, validate_anti_repeat_backgrounds


class ShortsGrowthPipelineTests(unittest.TestCase):
    def test_01_zorder_rig_white_neck_orange_sleeves_glasses_and_close_crop(self):
        bg = Image.new("RGBA", (360, 640), (30, 50, 80, 255))
        sp = render_stickman_rgba(
            {"character_archetype": "host_cam", "pose": "standing", "expression": "neutral", "facing": "front"},
            target_height=340, supersample=2,
        )
        composed = compose_layered_frame(bg, ambient_tint=(0, 0, 0, 180), mascot_layers=[(sp, 40, 180)])
        arr = np.asarray(composed)
        orange = (arr[:, :, 0] > 220) & (arr[:, :, 1] > 95) & (arr[:, :, 1] < 145) & (arr[:, :, 2] < 60)
        self.assertGreater(int(orange.sum()), 1200)
        white = (arr[:, :, 0] > 240) & (arr[:, :, 1] > 240) & (arr[:, :, 2] > 240)
        self.assertGreater(int(white.sum()), 2000)

        # Long orange sleeves span arms to wrists
        sp_arr = np.asarray(sp)
        sh_y0, sh_y1 = int(sp_arr.shape[0] * 0.50), int(sp_arr.shape[0] * 0.72)
        arm_orange = (sp_arr[sh_y0:sh_y1, :, 0] > 220) & (sp_arr[sh_y0:sh_y1, :, 1] > 95) & (sp_arr[sh_y0:sh_y1, :, 1] < 145)
        _, xs = np.where(arm_orange)
        self.assertGreater((xs.max() - xs.min()) / float(sp_arr.shape[1]), 0.38)

        sp_shrug = render_stickman_rgba(
            {"character_archetype": "host_cam", "pose": "shrug", "expression": "neutral", "facing": "front"},
            target_height=340, supersample=2,
        )
        sr_arr = np.asarray(sp_shrug)
        sr_band = sr_arr[int(sr_arr.shape[0] * 0.45) : int(sr_arr.shape[0] * 0.72), :, :]
        _, sxs = np.where((sr_band[:, :, 0] > 220) & (sr_band[:, :, 1] > 95) & (sr_band[:, :, 1] < 145))
        self.assertGreater((sxs.max() - sxs.min()) / float(sr_arr.shape[1]), 0.50)

        # Explicit white neck connecting chin to hoodie collar
        neck_band = sp_arr[int(sp_arr.shape[0] * 0.49) : int(sp_arr.shape[0] * 0.55),
                           int(sp_arr.shape[1] * 0.43) : int(sp_arr.shape[1] * 0.57)]
        neck_white = (neck_band[:, :, 3] > 200) & (neck_band[:, :, 0] > 240) & (neck_band[:, :, 1] > 240) & (neck_band[:, :, 2] > 240)
        self.assertGreater(int(neck_white.sum()), 30)

        # Glasses lock across all head turns
        for facing in ("front", "left", "right", "profile", "side_left", "side_right", "top_down", "low_angle"):
            g = compute_glasses_geometry(300, 300, 120, facing, stroke=6, supersample=1)
            self.assertGreaterEqual(g["bridge_width"], 4.0)
            self.assertGreaterEqual(g["eye_spacing"], 2.0 * g["lens_radius"] + g["bridge_width"] - 1e-6)

        # True close_reaction waist crop + SCALE_BY_SHOT
        self.assertEqual(SCALE_BY_SHOT["wide"], 0.36)
        self.assertEqual(SCALE_BY_SHOT["medium"], 0.44)
        self.assertEqual(SCALE_BY_SHOT["close_reaction"], 0.68)
        cropped = crop_close_reaction_sprite(sp, waist_ratio=0.68)
        self.assertTrue(cropped.info["waist_cropped"])
        self.assertEqual(cropped.height, round(sp.height * 0.68))

    def test_02_zero_silent_fallback_for_prop_and_cast(self):
        self.assertNotIn("none", PROP_REGISTRY)
        self.assertIsNone(resolve_prop_strict("magic_wand_xyz"))
        self.assertIsNone(resolve_prop_strict(""))
        self.assertEqual(resolve_prop_strict("phone"), "phone")
        self.assertIsNone(resolve_archetype_strict("unknown_npc_xyz"))
        self.assertIsNotNone(resolve_archetype_strict("host_cam"))

    def test_03_layout_zero_collision_and_card_templates(self):
        self.assertEqual(SUBTITLE_Y_RATIO, 0.735)
        gx0, gy0, gx1, gy1 = graphic_safe_box(CANVAS_WIDTH, CANVAS_HEIGHT)
        sx0, sy0, sx1, sy1 = subtitle_safe_box(CANVAS_WIDTH, CANVAS_HEIGHT)
        self.assertEqual(box_overlap_px((gx0, gy0, gx1, gy1), (sx0, sy0, sx1, sy1)), 0)
        self.assertGreaterEqual(sy0 - gy1, REACTION_ICON_SUBTITLE_GAP_PX)

        for shot in ("wide_world", "medium_scene", "close_reaction", "macro_object_only"):
            self.assertEqual(render_short.resolve_subtitle_y_ratio({"shot_type": shot}), SUBTITLE_Y_RATIO)

        backdrop = Image.new("RGBA", (360, 640), (15, 28, 44, 255))
        for tpl in ("price_compare_3", "badge_callout", "strike_reveal", "number_counter", "chat_mockup", "calendar_card"):
            out = render_card_template(tpl, {"label": "5 PHÚT", "header": "SẾP", "message": "HỌP 5'"}, backdrop, 10, 30, 30)
            self.assertEqual(out.size, (360, 640))
            box = card_content_box(tpl, CANVAS_WIDTH, CANVAS_HEIGHT)
            self.assertEqual(box_overlap_px(box, (sx0, sy0, sx1, sy1)), 0)

        self.assertTrue(is_duplicate_graphic_text(["Bạn vừa mất 100 nghìn vì miễn phí vận chuyển"], "Bạn vừa mất 100 nghìn vì miễn phí vận chuyển"))
        self.assertFalse(is_duplicate_graphic_text(["199K + 15K"], "Giỏ hàng của bạn đang một trăm chín mươi chín nghìn"))

    def test_04_subtitle_invariant_and_ffprobe_timing(self):
        chunks = [
            {"start_sec": 0.1, "end_sec": 0.8, "words": [{"text": "GIÁ"}, {"text": "30K"}]},
            {"start_sec": 0.8, "end_sec": 1.95, "words": [{"text": "MẤT"}, {"text": "100K!"}]},
        ]
        render_short.assert_subtitle_invariant(
            "GIÁ 30K | MẤT 100K!", chunks,
            narration="Giá 30K mà mất 100K!", audio_duration_sec=1.97, scene_start=0.0, scene_end=2.0,
        )
        with self.assertRaises(ValueError):
            render_short.assert_subtitle_invariant("GIÁ 30K | MẤT 100K!", chunks[:1])
        with self.assertRaises(ValueError):
            render_short.assert_subtitle_invariant("GIÁ 30K", [{"start_sec": 0.0, "end_sec": 1.0, "words": [{"text": "GIÁ|30K"}]}])
        with self.assertRaises(ValueError):
            render_short.assert_subtitle_invariant("GIÁ RẺ", [{"start_sec": 0.0, "end_sec": 1.0, "words": [{"text": "GIÁ"}, {"text": "RẺ"}]}], narration="Giá chỉ 30K thôi")
        with self.assertRaises(ValueError):
            render_short.assert_subtitle_invariant(
                "GIÁ 30K | MẤT 100K!", [{**chunks[0]}, {**chunks[1], "end_sec": 1.99}],
                audio_duration_sec=2.0, scene_start=0.0, scene_end=2.0, is_loop_ending=False,
            )

    def test_05_prompt_sanitizer_and_anti_hex(self):
        dirty = "Modern office #F97316 wall with orange hoodie stickman wearing glasses, person hand silhouette, neon pink #ff00aa desk"
        clean = sanitize_bg_image_prompt(dirty)
        self.assertTrue(clean.endswith(BG_HARD_EMPTY_TAIL))
        body = clean.replace(BG_HARD_EMPTY_TAIL, "").lower()
        self.assertNotIn("#", body)
        for leak in ("orange", "cam", "hoodie", "stickman", "glasses", "person", "hand", "silhouette", "neon pink"):
            self.assertNotIn(leak, body, f"Leaked token {leak!r} in BG body: {body!r}")

    def test_06_vision_qa_procedural_fallback_and_anti_repeat(self):
        with tempfile.TemporaryDirectory() as td:
            fb = render_procedural_cool_fallback_bg(Path(td) / "fb.png", width=270, height=480, seed_idx=1)
            self.assertTrue(fb.is_file())
            arr = np.asarray(Image.open(fb))
            # Cool palette: mean blue > mean red (no orange/pink neon)
            self.assertGreater(float(arr[:, :, 2].mean()), float(arr[:, :, 0].mean()))

            # Contact sheet supports [PASS] / [FALLBACK] / [FAIL]
            scenes = [{"id": "scene_01"}, {"id": "scene_02"}, {"id": "scene_03"}]
            cs = build_contact_sheet(Path(td), scenes, {
                "scene_01": {"passed": True},
                "scene_02": {"passed": False, "fallback": True},
                "scene_03": {"passed": False},
            }, cols=3, cell_size=(180, 320))
            self.assertTrue(cs.is_file())

        # Anti-repeat validator catches consecutive duplicate, >2 location run, and >30% usage
        bad = validate_anti_repeat_backgrounds(
            [{"location_key": "cafe"}, {"location_key": "cafe"}, {"location_key": "cafe"}, {"location_key": "bank"}],
            ["a.png", "a.png", "a.png", "b.png"],
        )
        self.assertFalse(bad["passed"])
        self.assertTrue(any("consecutive_duplicate_bg" in v for v in bad["violations"]))
        self.assertTrue(any("max_consecutive_location_run" in v for v in bad["violations"]))
        self.assertTrue(any("bg_usage_ratio" in v for v in bad["violations"]))

        good = validate_anti_repeat_backgrounds(
            [{"location_key": "a"}, {"location_key": "b"}, {"location_key": "c"}, {"location_key": "d"}],
            ["1.png", "2.png", "3.png", "4.png"],
        )
        self.assertTrue(good["passed"])

    def test_07_beat_expression_and_icon_whitelist(self):
        self.assertNotEqual(enforce_beat_expression_and_icon("tip", "shocked", "exclamation")[0], "shocked")
        self.assertNotEqual(enforce_beat_expression_and_icon("tip", "shocked", "exclamation")[1], "exclamation")
        self.assertNotEqual(enforce_beat_expression_and_icon("outro", "shocked", "exclamation")[0], "shocked")
        self.assertNotEqual(enforce_beat_expression_and_icon("loop_ending", "shocked", "exclamation")[1], "exclamation")
        # Hard guard: smile forbidden on panicking
        self.assertEqual(enforce_beat_expression_and_icon("twist", "happy", "exclamation", pose="panicking")[0], "shocked")

    def test_08_audio_rms_lipsync_and_hard_cut(self):
        sr = 16000
        # Silence -> loud -> silence -> loud (independent of pose)
        wav = np.concatenate([
            np.zeros(int(sr * 0.2)),
            np.full(int(sr * 0.2), 0.35),
            np.zeros(int(sr * 0.2)),
            np.full(int(sr * 0.2), 0.40),
        ])
        states = compute_rms_mouth_states(wav, sample_rate=sr, fps=30, window_ms=90, threshold=0.05)
        self.assertTrue(any(states))
        self.assertTrue(any(not s for s in states))
        self.assertGreater(sum(1 for a, b in zip(states, states[1:]) if a != b), 2)
        self.assertEqual(render_short.resolve_scene_transition({}, {"transition": "hard_cut"}), "cut")

    def test_09_audio_padding_comedy_silence_and_no_bgm_fade_out(self):
        graph = render_short.build_audio_filter_graph_summary([(12.0, 12.38)], is_loop_ending=True, total_dur=15.0, bgm_volume_db=-23.5)
        self.assertIn("volume=enable='between(t,12.000,12.380)':volume=0.001", graph)
        self.assertNotIn("afade=t=out", graph)

        src = (ROOT / "engine" / "render_short.py").read_text(encoding="utf-8")
        self.assertIn("adelay=130|130", src)
        self.assertIn("apad=pad_dur=0.140", src)

    def test_10_script_budgets_critic_tiering_and_loop_grammar(self):
        self.assertEqual(word_budget_for_duration(30), (13, 17, 19))
        self.assertEqual(scene_plan_for_duration(30)[0], 8)
        self.assertEqual(scene_plan_for_duration(30)[2], 150)
        self.assertEqual(scene_plan_for_duration(45)[0], 10)
        self.assertEqual(scene_plan_for_duration(60)[0], 12)
        self.assertIsNotNone(_FORBIDDEN_HOOK_RE.search("Có bao giờ bạn mua thêm hàng?"))

        self.assertFalse(is_grammatical_loop("đúng kiểu vì sao", "Vì sao bạn lại mất tiền?"))
        self.assertTrue(is_grammatical_loop("Rồi lại đặt lịch họp, đúng kiểu", "Họp năm phút mất cả tiếng!"))
        self.assertTrue(fallback_close_sentence("Rồi lại đặt lịch, vì sao...").endswith("."))

        # Critic pool defaults to reversed writer pool when unset
        with patch.dict("os.environ", {"SCRIPT_WRITER_MODELS": "model-a,model-b", "CRITIC_MODELS": "", "SCRIPT_CRITIC_MODELS": ""}, clear=False):
            self.assertEqual(phase2_common.get_script_critic_models(), ["model-b", "model-a"])

    def test_11_seo_brand_spelling_title_len_5_clean_hashtags_and_comment(self):
        line = _format_hashtag_line(["#playtogethervng", "#memes", "#TamLyHoc", "#TaiChinh", "#TienBac", "#ExtraTag"])
        tags = line.split()
        self.assertEqual(len(tags), 5)
        self.assertEqual(tags[0], "#Shorts")
        self.assertEqual(tags[1], "#QueXuongPhim")
        for t in tags:
            self.assertNotIn(t.lower(), BLOCKED_JUNK_HASHTAGS)

        off = build_offline_seo_fallback([{"narration": "Họp 5 phút mất cả tiếng"}], "Họp 5 phút")
        self.assertIn("Que Xưởng Phim", off["description"])
        self.assertNotIn("Que Xưởng Phím", off["description"])
        self.assertTrue(off["pinned_comment"])

        norm = normalize_seo(
            {"title_options": ["Đây là một tiêu đề YouTube Shorts cực kỳ dài vượt quá năm mươi lăm ký tự để kiểm tra"]},
            [{"id": "scene_01", "narration": "Hook"}],
            "Test",
        )
        self.assertEqual(MAX_TITLE_LEN, 55)
        self.assertLessEqual(len(norm["selected_title"]), 55)


if __name__ == "__main__":
    unittest.main()
