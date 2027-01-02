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
    def test_01_zorder_rig_orange_sleeves_glasses_and_close_crop(self):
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

        # Glasses lock across all head turns
        for facing in ("front", "left", "right", "profile", "side_left", "side_right", "top_down", "low_angle"):
            g = compute_glasses_geometry(300, 300, 120, facing, stroke=6, supersample=1)
            self.assertGreaterEqual(g["bridge_width"], 4.0)
            self.assertGreaterEqual(g["eye_spacing"], 2.0 * g["lens_radius"] + g["bridge_width"] - 1e-6)

        # True close_reaction waist crop + SCALE_BY_SHOT
        self.assertEqual(SCALE_BY_SHOT["wide"], 0.28)
        self.assertEqual(SCALE_BY_SHOT["medium"], 0.31)
        self.assertEqual(SCALE_BY_SHOT["close_reaction"], 0.44)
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
            narration="Giá 30K mất 100K!", audio_duration_sec=1.97, scene_start=0.0, scene_end=2.0,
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
        self.assertIn(enforce_beat_expression_and_icon("twist", "happy", "exclamation", pose="panicking")[0], ("shocked", "angry_purple"))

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

    def test_12_vision_qa_sprite_overlay_prompt_excludes_ui_mockups_and_handheld_props(self):
        from vision_qa import inspect_scene_image

        captured: list[str] = []

        def _fake_llm(parts, schema):
            captured.append(parts[-1]["text"])
            return {"passed": True, "score": 9, "defects": [], "fix_instruction_en": ""}

        with tempfile.TemporaryDirectory() as td:
            img_p = Path(td) / "scene_02_bg.png"
            render_procedural_cool_fallback_bg(img_p, width=270, height=480, seed_idx=1)
            res = inspect_scene_image(
                img_p,
                {
                    "id": "scene_02",
                    "location_key": "cool_tech_studio",
                    "required_props": ["mockup_san_tmđt"],
                    "visual_action": "Người que chỉ tay vào bảng giá 600K gạch đỏ trên màn hình giả lập.",
                    "image_prompt_context": {"description": "A clean modern blue studio with empty floor space."},
                },
                llm_fn=_fake_llm,
                render_mode="sprite_overlay",
            )
        self.assertTrue(res["passed"])
        self.assertEqual(len(captured), 1)
        prompt_txt = captured[0]
        self.assertIn("NEVER fail an empty background", prompt_txt)
        self.assertIn("mockup_*", prompt_txt)
        self.assertIn("smartphone", prompt_txt)
        self.assertNotIn("600K", prompt_txt.split("Background scene requirements:")[-1])

    def test_13_full_pipeline_allows_procedural_fallback_and_blocks_raw_fail(self):
        import audio_pipeline
        import full_pipeline
        import image_engine
        import preflight
        import render_short

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj_dir = root / "demo_slug"
            proj_dir.mkdir(parents=True, exist_ok=True)
            (proj_dir / "project.json").write_text(
                json.dumps({"meta": {"title": "Demo"}, "scenes": [{"id": "scene_01", "narration": "Xin"}]}),
                encoding="utf-8",
            )
            fake_tl = {"total_frames": 24, "fps": 24, "scenes": [{"id": "scene_01", "duration_ms": 1000}]}

            with patch.object(preflight, "preflight_check", return_value={"ok": True, "errors": []}), \
                 patch.object(image_engine, "process_project", return_value=None), \
                 patch.object(audio_pipeline, "resolve_timeline", return_value=(fake_tl, None)), \
                 patch.object(render_short, "render_project", side_effect=RuntimeError("STOP_AT_RENDER")):
                # Fallback=True must NOT raise VISION_QA_BLOCKED (reaches render step)
                (proj_dir / "qa_report.json").write_text(
                    json.dumps({"scenes": {"scene_02": {"passed": False, "fallback": True, "defects": ["missing mockup"]}}}),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(RuntimeError, "STOP_AT_RENDER"):
                    full_pipeline.run_full_auto("demo_slug", vision_qa=True, projects_root=root)

                # Raw fail (fallback=False, qa_skipped=False) MUST raise VISION_QA_BLOCKED
                (proj_dir / "qa_report.json").write_text(
                    json.dumps({"scenes": {"scene_02": {"passed": False, "fallback": False, "defects": ["person leaked"]}}}),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "VISION_QA_BLOCKED scene_02 person leaked"):
                    full_pipeline.run_full_auto("demo_slug", vision_qa=True, projects_root=root)

    def test_14_image_engine_reuse_skips_fallback_source(self):
        from image_engine import _find_reuse_bg_source

        with tempfile.TemporaryDirectory() as td:
            sdir = Path(td)
            render_procedural_cool_fallback_bg(sdir / "scene_02_bg.png", width=270, height=480, seed_idx=0)
            render_procedural_cool_fallback_bg(sdir / "scene_04_bg.png", width=270, height=480, seed_idx=1)
            scenes = [
                {"id": "scene_02", "location_id": "studio"},
                {"id": "scene_04", "location_id": "studio"},
                {"id": "scene_05", "location_id": "studio", "reuse_same_location_bg": True},
            ]
            ids = ["scene_02", "scene_04", "scene_05"]
            qa_results = {
                "scene_02": {"passed": False, "fallback": True},
                "scene_04": {"passed": True, "score": 9},
            }
            res = _find_reuse_bg_source(scenes[2], scenes, ids, 2, sdir, {}, qa_results=qa_results)
            self.assertIsNotNone(res)
            self.assertEqual(res[0], "scene_04")

    def test_15_card_overlay_no_pointer_stick_untinted_mascot_and_wrap_guards(self):
        from card_animator_2d import render_card_overlay_rgba, validate_scene_card_binding
        from image_engine import _find_reuse_bg_source
        from stickman_compositor import composite_scene, resolve_prop_name
        from stickman_layout import placements

        # 1. card_rendered_count >= 4, 0px overlap with SUBTITLE_SAFE_ZONE
        sub_box = subtitle_safe_box(CANVAS_WIDTH, CANVAS_HEIGHT)
        gx0, gy0, gx1, gy1 = graphic_safe_box(CANVAS_WIDTH, CANVAS_HEIGHT)
        rendered_cards = 0
        for tpl, labels in (
            ("price_compare_3", ["SHOP A · 280K", "SHOP B · 290K", "SALE · 300K"]),
            ("badge_callout", ["600K → 300K", "GIẢM NỬA GIÁ"]),
            ("strike_reveal", ["600K", "300K"]),
            ("number_counter", ["TUẦN TRƯỚC", "280K"]),
        ):
            ov = render_card_overlay_rgba({"card_template": tpl, "overlay_labels": labels}, None, CANVAS_WIDTH, CANVAS_HEIGHT, 10, 30, 30)
            self.assertIsNotNone(ov)
            bb = ov.getbbox()
            self.assertIsNotNone(bb)
            self.assertEqual(box_overlap_px(bb, sub_box), 0)
            self.assertGreaterEqual(bb[0], gx0 - 2)
            self.assertLessEqual(bb[2], gx1 + 2)
            rendered_cards += 1
        self.assertGreaterEqual(rendered_cards, 4)
        self.assertTrue(validate_scene_card_binding({"id": "s2", "required_props": ["mockup_san_tmđt"], "card_template": "none"}))

        # 2. no_pointer_stick_fallback == True
        self.assertIsNone(resolve_prop_strict("pointer_stick"))
        self.assertEqual(resolve_prop_name("pointer_stick"), "none")
        self.assertEqual(resolve_prop_name("que_chi"), "none")

        # 3. mascot_tint_after_sprite == False (orange hoodie RGB identical across night_blue vs cool_tech_clean)
        with tempfile.TemporaryDirectory() as td:
            bg1 = Path(td) / "bg1.png"
            bg2 = Path(td) / "bg2.png"
            Image.new("RGB", (540, 960), (10, 22, 42)).save(bg1)
            Image.new("RGB", (540, 960), (220, 240, 250)).save(bg2)
            out1, out2 = Path(td) / "o1.png", Path(td) / "o2.png"
            fg1, fg2 = Path(td) / "f1.png", Path(td) / "f2.png"
            char = [{"character_archetype": "host_cam", "pose": "standing", "expression": "neutral", "position": "center", "facing": "front", "prop": "none"}]
            composite_scene(bg1, out1, char, fg_path=fg1, width=540, height=960, shot_type="medium_scene", ground_level_ratio=0.81, scene_mood_light="night_blue")
            composite_scene(bg2, out2, char, fg_path=fg2, width=540, height=960, shot_type="medium_scene", ground_level_ratio=0.81, scene_mood_light="cool_tech_clean")
            f1_arr, f2_arr = np.asarray(Image.open(fg1)), np.asarray(Image.open(fg2))
            mask1 = (f1_arr[:, :, 3] > 230) & (f1_arr[:, :, 0] > 200) & (f1_arr[:, :, 1] > 80) & (f1_arr[:, :, 1] < 140)
            mask2 = (f2_arr[:, :, 3] > 230) & (f2_arr[:, :, 0] > 200) & (f2_arr[:, :, 1] > 80) & (f2_arr[:, :, 1] < 140)
            self.assertGreater(int(mask1.sum()), 100)
            np.testing.assert_allclose(f1_arr[mask1][:, :3].mean(axis=0), f2_arr[mask2][:, :3].mean(axis=0), atol=2.0)

        # 4. overlap_sub_vs_body == 0px on legacy ground_level_ratio=0.81 (medium_scene) & close_reaction bust ABOVE SUB_BOX
        p_med = list(placements([{"position": "center"}], "medium_scene", 0.81, 1080, 1920))[0]
        self.assertLessEqual(p_med.foot_y, round(1920 * 0.655))
        sp_med = render_stickman_rgba({"character_archetype": "host_cam", "pose": "standing", "expression": "neutral"}, target_height=p_med.height, supersample=2)
        mbb = sp_med.getbbox()
        my = p_med.top(sp_med.height, 1920)
        self.assertEqual(box_overlap_px((p_med.x - sp_med.width // 2 + mbb[0], my + mbb[1], p_med.x - sp_med.width // 2 + mbb[2], my + mbb[3]), sub_box), 0)

        p_cls = list(placements([{"position": "center"}], "close_reaction", 0.81, 1080, 1920))[0]
        sp_cls = crop_close_reaction_sprite(render_stickman_rgba({"character_archetype": "host_cam", "pose": "panicking", "expression": "shocked"}, target_height=p_cls.height, supersample=2), waist_ratio=0.64)
        top_cls = p_cls.top(sp_cls.height, 1920, waist_cropped=True)
        cls_box = (p_cls.x - sp_cls.width // 2, top_cls, p_cls.x + sp_cls.width // 2, top_cls + sp_cls.height)
        self.assertEqual(box_overlap_px(cls_box, sub_box), 0)
        self.assertLessEqual(cls_box[3], sub_box[1])  # rescued ABOVE subtitles & Shorts bottom UI (y > 80%)

        # 5. Distinct talk_open mouth pixels on shocked, angry_purple, wink, bliss_smile
        for expr in ("shocked", "angry_purple", "wink", "bliss_smile"):
            c_sp = np.asarray(render_stickman_rgba({"character_archetype": "host_cam", "expression": expr, "pose": "standing"}, target_height=360, supersample=2, talk_open=False))
            o_sp = np.asarray(render_stickman_rgba({"character_archetype": "host_cam", "expression": expr, "pose": "standing"}, target_height=360, supersample=2, talk_open=True))
            diff_px = int(np.any(c_sp != o_sp, axis=2).sum())
            self.assertGreater(diff_px, 60, f"talk_open mouth barely changed for {expr}: {diff_px}")

        # 6. Vietnamese compound + number+unit wrap never splits
        for phrase in ("300 NGHÌN", "GIÁ TRỊ", "TÂM LÝ", "CHỐT ĐƠN", "MỎ NEO", "GIẢM SỐC"):
            a, b = phrase.split()
            self.assertTrue(render_short._splits_compound_phrase(["X", a, b, "Y"], 2), f"Should protect {phrase}")

        # 7. Anti-repeat reuse budget enforces max_consecutive_bg_run <= 2
        with tempfile.TemporaryDirectory() as td:
            sdir = Path(td)
            render_procedural_cool_fallback_bg(sdir / "scene_01_bg.png", width=270, height=480, seed_idx=0)
            scs = [
                {"id": "scene_01", "location_id": "ocean"},
                {"id": "scene_02", "location_id": "ocean", "reuse_bg_from": "scene_01"},
                {"id": "scene_03", "location_id": "ocean", "reuse_bg_from": "scene_01"},
                {"id": "scene_04", "location_id": "ocean", "reuse_same_location_bg": True},
            ]
            ids = [s["id"] for s in scs]
            self.assertIsNone(_find_reuse_bg_source(scs[3], scs, ids, 3, sdir, {}))

    def test_16_v3_layout_cards_anchor_wrap_and_location_guards(self):
        from card_animator_2d import anchor_safe_bbox, render_card_overlay_rgba
        from locations_2d import sanitize_location_for_script

        # 1. hospital_bg_in_non_medical == False
        self.assertEqual(sanitize_location_for_script("clinic", "Bẫy giảm giá 50%"), "library")
        self.assertEqual(sanitize_location_for_script("hospital_hall", "Chiêu trò mỏ neo"), "library")
        self.assertEqual(sanitize_location_for_script("clinic", "Bác sĩ tư vấn sức khỏe"), "clinic")

        # 2. anchor_bbox_in_safe_box == True
        ax0, ay0, ax1, ay1 = anchor_safe_bbox(CANVAS_WIDTH, CANVAS_HEIGHT)
        self.assertGreaterEqual(ax0, round(CANVAS_WIDTH * 0.08))
        self.assertLessEqual(ax1, round(CANVAS_WIDTH * 0.92))
        self.assertGreaterEqual(ay0, round(CANVAS_HEIGHT * 0.14))
        self.assertLessEqual(ay1, round(CANVAS_HEIGHT * 0.66))

        # 3. compare_card_highlights_lowest_price == True (280K emerald, 300K muted gray, NOT gold!)
        cmp_im = render_card_overlay_rgba(
            {"card_template": "price_compare_3", "overlay_labels": ["SHOP A · 280K", "SHOP B · 290K", "SALE · 300K"]},
            None, CANVAS_WIDTH, CANVAS_HEIGHT, 24, 60, 30,
        )
        cmp_arr = np.asarray(cmp_im)
        emerald_px = (cmp_arr[:, :, 3] > 200) & (cmp_arr[:, :, 0] < 40) & (cmp_arr[:, :, 1] > 165) & (cmp_arr[:, :, 2] > 110)
        # Left column holds SHOP A (280K); emerald highlight/check must concentrate on the left half!
        left_em = int(emerald_px[:, :CANVAS_WIDTH // 2].sum())
        right_em = int(emerald_px[:, CANVAS_WIDTH // 2:].sum())
        self.assertGreater(left_em, right_em + 50)

        # 4. price_trap & price_history_chart render non-empty RGBA inside GRAPHIC_SAFE_BOX
        for sc in (
            {"card_template": "price_trap", "card_config": {"old_price": "600K", "new_price": "300K", "discount": "-50%"}},
            {"card_template": "price_history_chart", "card_config": {"points": [["TUẦN TRƯỚC", 280, "280K"], ["KÊ GIÁ", 600, "600K"], ["SALE", 300, "300K"]]}},
        ):
            im = render_card_overlay_rgba(sc, None, CANVAS_WIDTH, CANVAS_HEIGHT, 24, 60, 30)
            self.assertIsNotNone(im.getbbox())
            self.assertEqual(box_overlap_px(im.getbbox(), subtitle_safe_box(CANVAS_WIDTH, CANVAS_HEIGHT)), 0)

        # 5. Vietnamese word-wrap: no orphan "50%", break after comma before "NAY", break before "KẺO"
        w1 = ["NAY", "GIẢM", "SỐC", "50%"]
        out1, _ = render_short.fit_subtitle_lines(w1, w1, target_font_size=82, max_line_chars=14)
        self.assertFalse(out1.endswith(r"\N50%"), f"Orphan 50%: {out1}")

        w2 = ["TUẦN", "TRƯỚC", "280K,", "NAY", "KÊ", "600K", "GIẢM", "NỬA!"]
        out2, _ = render_short.fit_subtitle_lines(w2, w2, target_font_size=82, max_line_chars=20)
        self.assertIn(r"280K,\NNAY", out2, f"Expected break after comma before NAY: {out2}")

        w3 = ["NHỚ", "SOI", "GIÁ", "GỐC", "KẺO", "LẠI", "DÍNH", "CHIÊU..."]
        out3, _ = render_short.fit_subtitle_lines(w3, w3, target_font_size=82, max_line_chars=20)
        self.assertIn(r"GỐC\NKẺO", out3, f"Expected break before KẺO: {out3}")

        # 6. is_last trims raw TTS trailing silence
        rs_src = (ROOT / "engine" / "render_short.py").read_text(encoding="utf-8")
        self.assertIn("areverse,silenceremove=start_periods=1:start_duration=0.06:start_threshold=-55dB,areverse", rs_src)


if __name__ == "__main__":
    unittest.main()
