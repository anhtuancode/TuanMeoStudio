import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_style_analyzer import style_fixture

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import phase2_common as p2
import render_short
import script_generator as generator
from style_presets import DEFAULT_STYLE_PRESETS


def storyboard():
    return {
        "title": "Test story",
        "character_profiles": [
            {"id": "boy", "appearance": "tan skin", "hair": "brown", "outfit": "yellow jacket", "proportions": "blocky"}
        ],
        "scenes": [
            {
                "id": f"scene_{i:02d}",
                "phase": "tension",
                "narration": "A new story.",
                "character_ids": ["boy"],
                "image_prompt": "wide shot",
                "motion": "zoom_in",
                "transition": "fade",
                "highlight_words": ["story"],
            }
            for i in range(1, 9)
        ],
    }


def _step_a_fixture(duration: int = 45):
    count, _, _, beats = generator.scene_plan_for_duration(duration)
    scenes = []
    for i in range(1, count + 1):
        beat = beats[i - 1]
        scenes.append(
            {
                "id": f"scene_{i:02d}",
                "phase": beat,
                "narration": (
                    "Sao lúc cãi nhau thì đứng hình mà vào tắm lại nói như luật sư?"
                    if i == 1
                    else "Cả não bạn bỗng dưng bật chế độ quay chậm làm mọi lý lẽ biến mất luôn."
                ),
                "subtitle_text": "CÃI NHAU | ĐỨNG HÌNH | 99%!" if i == 1 else "NHỚ MÃI | VÒNG LẶP",
                "highlight_words": ["99%"] if i == 1 else ["VÒNG LẶP"],
                "location_key": "loc_office",
                "cast_ids": ["nguoi_que_giai_ma"],
                "required_props": ["coffee"] if i == 1 else [],
                "visual_action": "Người que đứng đơ trước gương cầm ly cà phê",
                "is_hero_candidate": i in (1, 4, 7),
                "pause_after_ms": 280 if beat == "hook" else (100 if beat == "loop_ending" else 320 if beat == "twist" else 50),
                "bgm_mode": "comedy_silence" if i in (2, 7) else "normal",
                "sfx_cues": [{"type": "entry", "sfx": "pop", "anchor_word": "đứng"}] if i == 1 else [],
                "counter_badge": {"label": "HỘP", "start_value": 1, "end_value": 12000, "suffix": ""} if i == 1 else None,
            }
        )
    return {
        "story_blueprint": {
            "archetype": "psychology_relatable",
            "hook_paradox": "Cãi nhau đứng hình nhưng vào tắm nói như luật sư",
            "core_visual_metaphor": "Người que nhỏ trong não giật cầu dao tắt micro",
            "twist_payoff": "Dợt xong bài phản biện thì cuộc cãi nhau đã kết thúc",
            "loop_bridge_check": "Nối mượt về scene_01",
        },
        "title": "Bí mật đứng hình khi cãi nhau",
        "scenes": scenes,
    }


def _step_b_stickman_fixture(count: int = 10):
    return {
        "character_profiles": [
            {
                "id": "nguoi_que_giai_ma",
                "name": "Người Que Giải Mã",
                "role": "Chủ kênh",
                "appearance": "round white bald head",
                "hair": "none",
                "outfit": "solid bright orange hoodie",
                "accessories": "black round glasses",
                "proportions": "thin black stick limbs",
            }
        ],
        "location_bible": [
            {
                "id": "loc_office",
                "name": "Văn phòng sáng",
                "environment": "clean flat 2D office with wooden desk and window",
                "lighting": "daylight",
                "palette_notes": "warm cream, bright orange",
            },
            {
                "id": "loc_bath",
                "name": "Phòng tắm tối giản",
                "environment": "clean flat 2D minimalist bathroom with round mirror",
                "lighting": "cool_tech_clean",
                "palette_notes": "soft sky blue, pure white",
            },
        ],
        "stickman_cast": [
            {
                "id": "nguoi_que_giai_ma",
                "outfit_type": "hoodie",
                "outfit_color": "#F97316",
                "headgear": "glasses",
                "facial_hair": "none",
            }
        ],
        "scenes": [
            {
                "id": f"scene_{i:02d}",
                "character_ids": ["nguoi_que_giai_ma"],
                "location_id": "loc_office",
                "shot_type": "medium_scene",
                "camera_angle": "medium",
                "ground_level_ratio": 0.65 if i == 1 else 0.95,
                "scene_mood_light": "daylight",
                "stickman_overlay": [
                    {
                        "character_id": "nguoi_que_giai_ma",
                        "expression": "shocked",
                        "pose": "standing",
                        "position": "center",
                        "facing": "front",
                        "prop": "coffee",
                    }
                ],
                "image_prompt": "bright office with #F97316 chair and #38BDF8 lamp",
                "video_prompt": "Vertical 9:16 push-in from exact first frame with #F97316 highlight",
                "motion": "zoom_in",
                "transition": "cut",
                "sfx": "none",
                "animate": i in (1, 4, 7),
                "hero_reason": "",
                "reaction_icon": "exclamation",
                # Deliberate tamper attempt: Step B must NOT overwrite Step A narration/subtitle/bgm_mode
                "narration": "BỊ BƯỚC B SỬA",
                "subtitle_text": "SAI",
                "bgm_mode": "build_tension",
            }
            for i in range(1, count + 1)
        ],
    }


class ScriptTests(unittest.TestCase):
    def test_angle_selection_and_critic_feedback(self):
        draft = _step_a_fixture()
        draft["angle_options"] = [
            dict(angle=f"Góc {i}", audience="Học sinh", payoff="Ví dụ", reason="Dễ minh họa", score=i)
            for i in range(5)
        ]
        draft["content_analysis"] = {"core_angle": "Góc 0"}
        issues = generator._deterministic_script_issues(draft, 45)
        self.assertTrue(any("Góc 4" in issue for issue in issues))
        self.assertTrue(any("lặp nguyên lời" in issue for issue in issues))
        draft["angle_options"][1]["angle"] = " GÓC 0 "
        self.assertEqual(len(generator._rank_angles(draft["angle_options"])), 4)
        with patch.object(generator, "_deterministic_script_issues", return_value=[]), \
             patch.object(generator, "gemini_json", return_value={"passed": True, "issues": ["Thiếu câu chốt"]}):
            verdict, _ = generator._critique_vietnamese_script(draft, 45)
            self.assertFalse(verdict["passed"])

    def test_valid_storyboard_renderer_and_locked_profiles(self):
        project = generator.normalize(storyboard(), style_fixture(), "sample", "vi", 45)
        self.assertEqual(project["meta"]["language"], "vi")
        self.assertTrue(project["meta"]["voice"].startswith(("vi-", "vieneu:")))
        self.assertIn("vi", project["localizations"])
        self.assertNotIn("en", project["localizations"])
        with self.assertRaises(ValueError):
            generator.normalize(storyboard(), style_fixture(), "sample", "en", 45)
        self.assertTrue(project["character_profiles"]["boy"]["locked"])
        self.assertIn("yellow jacket", project["scenes"][0]["image_prompt"])
        self.assertEqual(
            project["character_profiles"]["boy"]["seed"],
            generator.normalize(storyboard(), style_fixture(), "sample", "vi", 45)["character_profiles"]["boy"]["seed"],
        )
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "scenes").mkdir()
            sample_png = folder / "sample.png"
            subprocess.run(
                [
                    render_short.find_binary("ffmpeg"),
                    "-v",
                    "error",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=royalblue:s=360x640",
                    "-frames:v",
                    "1",
                    str(sample_png),
                ],
                check=True,
            )
            png_bytes = sample_png.read_bytes()
            for scene in project["scenes"]:
                (folder / "scenes" / f"{scene['id']}.png").write_bytes(png_bytes)
            self.assertEqual(len(render_short.validate_project(project, folder, render_short.find_binary("ffprobe"))), 8)

    def test_clean_schemas_and_word_budget_not_overridden(self):
        for schema in (generator.SCENE, generator.STICKMAN_SCENE):
            for removed in ("diagram_type", "diagram_items", "scene_style"):
                self.assertNotIn(removed, schema["properties"])
        # Step A schema MUST place story_blueprint BEFORE scenes
        keys = list(generator.STEP_A_SCHEMA["properties"].keys())
        self.assertLess(keys.index("story_blueprint"), keys.index("scenes"))

        # Word budget tuned for vieneu:Thiện Minh (+12%), never overridden to 10-15
        self.assertEqual(generator.word_budget_for_duration(30), (13, 17, 19))
        self.assertEqual(generator.word_budget_for_duration(45), (15, 18, 22))
        self.assertEqual(generator.word_budget_for_duration(60), (17, 20, 24))
        count45, tmin45, tmax45, beats45 = generator.scene_plan_for_duration(45)
        self.assertEqual(count45, 10)
        self.assertEqual((tmin45, tmax45), (155, 180))
        self.assertEqual(beats45.count("hook"), 1)
        self.assertEqual(beats45.count("setup"), 2)
        self.assertEqual(beats45.count("rising_tension"), 3)
        self.assertEqual(beats45.count("twist"), 3)
        self.assertEqual(beats45.count("loop_ending"), 1)

    def test_sanitize_visual_prompt_removes_hex_and_appends_tail(self):
        raw = "Cozy room with #F97316 hoodie, #38BDF8 sky, and #123456 accent"
        cleaned = generator._sanitize_visual_prompt(raw)
        self.assertNotIn("#F97316", cleaned)
        self.assertNotIn("#38BDF8", cleaned)
        self.assertNotIn("#123456", cleaned)
        self.assertIn("bright orange", cleaned)
        self.assertIn("bright cyan", cleaned)
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,6}\b", cleaned))
        self.assertTrue(cleaned.endswith(generator.SHORT_NO_TEXT_TAIL))

    def test_normalize_guardrails_ground_highlight_antimonotony_audio_loop(self):
        style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
        step_a = _step_a_fixture(45)
        # Force invalid highlight on scene_02 to test auto-pick fallback
        step_a["scenes"][1]["highlight_words"] = ["KHÔNG TỒN TẠI"]
        step_b = _step_b_stickman_fixture(10)
        merged = generator._merge_step_a_and_b(step_a, step_b, style, "stickman_2d_on_3d")

        proj = generator.normalize(merged, style, "stickman_2d_on_3d", "vi", duration=45, motion_mode="hybrid")

        # 1) Single clamp [0.78, 0.81] (0.65 -> 0.78, 0.95 -> 0.81)
        self.assertEqual(proj["scenes"][0]["ground_level_ratio"], 0.78)
        self.assertEqual(proj["scenes"][1]["ground_level_ratio"], 0.81)
        for sc in proj["scenes"]:
            self.assertGreaterEqual(sc["ground_level_ratio"], 0.78)
            self.assertLessEqual(sc["ground_level_ratio"], 0.81)
            # Zero HEX codes left in image_prompt or video_prompt
            self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,6}\b", sc["image_prompt"]))
            self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,6}\b", sc["video_prompt"]))
            # Step B could NOT overwrite Step A narration/subtitle
            self.assertNotEqual(sc["narration"], "BỊ BƯỚC B SỬA")
            self.assertNotEqual(sc["subtitle_text"], "SAI")

        # 2) highlight_words always substrings of subtitle_text (ignoring '|' and case)
        for sc in proj["scenes"]:
            sub_key = generator._norm_subtitle_match_key(sc["subtitle_text"])
            self.assertTrue(sc["highlight_words"])
            for hw in sc["highlight_words"]:
                self.assertIn(generator._norm_subtitle_match_key(hw), sub_key)

        # 3) Anti-monotony: >= 2 distinct location_id & no adjacent duplicate (loc, shot, pose, expr)
        distinct_locs = {sc["location_id"] for sc in proj["scenes"]}
        self.assertGreaterEqual(len(distinct_locs), 2)
        for idx in range(1, len(proj["scenes"])):
            p, c = proj["scenes"][idx - 1], proj["scenes"][idx]
            p_ov, c_ov = p["stickman_overlay"][0], c["stickman_overlay"][0]
            self.assertNotEqual(
                (p["location_id"], p["shot_type"], p_ov["pose"], p_ov["expression"]),
                (c["location_id"], c["shot_type"], c_ov["pose"], c_ov["expression"]),
            )

        # 4) Audio & Loop locks: max 1 comedy_silence (prefers twist), loop_ending >= 350ms, sfx synced
        silence_indices = [i for i, sc in enumerate(proj["scenes"]) if sc["bgm_mode"] == "comedy_silence"]
        self.assertEqual(silence_indices, [6])  # scene_07 is twist (kept over scene_02)
        self.assertGreaterEqual(proj["scenes"][-1]["pause_after_ms"], 350)
        self.assertEqual(proj["scenes"][0]["sfx"], "pop")
        self.assertEqual(proj["story_blueprint"]["archetype"], "psychology_relatable")
        self.assertEqual(proj["scenes"][0]["counter_badge"]["end_value"], 12000)

        # 5) stickman_cast normalizes invalid outfit_type/color names cleanly
        step_b_bad_cast = _step_b_stickman_fixture(10)
        step_b_bad_cast["stickman_cast"].append(
            {"id": "acct", "outfit_type": "shirt", "outfit_color": "white", "headgear": "headphones", "facial_hair": "none"}
        )
        merged_cast = generator._merge_step_a_and_b(step_a, step_b_bad_cast, style, "stickman_2d_on_3d")
        proj_cast = generator.normalize(merged_cast, style, "stickman_2d_on_3d", "vi", duration=45, motion_mode="hybrid")
        acct_entry = next(c for c in proj_cast["stickman_cast"] if c["id"] == "acct")
        self.assertEqual(acct_entry["outfit_type"], "suit")
        self.assertEqual(acct_entry["outfit_color"], "#F8FAFC")

    def test_subtitle_pipe_split_prop_aliases_and_bulb_dedup(self):
        from audio_pipeline import _proportional_word_timings
        from stickman_compositor import resolve_prop_name
        from stickman_animator import _resolve_auto_reaction_icon

        # 1) Pipe '|' splits phrases cleanly and never appears as a token
        sub = "QUEN TÊN ĐỐI TÁC | DẬP DẤU ĐỎ | DUYỆT CÁI RỤP!"
        timings = _proportional_word_timings(sub, 3.0)
        self.assertTrue(all("|" not in t["text"] for t in timings))
        chunks = render_short._build_subtitle_chunks(
            [{"words": timings, "highlight_words": ["DẬP DẤU ĐỎ"], "phase": "twist", "endSec": 3.0}]
        )
        joined_chunks = [" ".join(w["text"] for w in c["words"]) for c in chunks]
        self.assertEqual(joined_chunks, ["QUEN TÊN ĐỐI TÁC", "DẬP DẤU ĐỎ", "DUYỆT CÁI RỤP!"])

        # Legacy cached standalone '|' token is also stripped and treated as a break
        legacy_words = [
            {"text": "PHẢI", "startSec": 0.0, "endSec": 0.2},
            {"text": "HACKER", "startSec": 0.2, "endSec": 0.5},
            {"text": "|", "startSec": 0.5, "endSec": 0.55},
            {"text": "XUYÊN", "startSec": 0.55, "endSec": 0.8},
            {"text": "ĐÊM", "startSec": 0.8, "endSec": 1.1},
        ]
        legacy_chunks = render_short._build_subtitle_chunks(
            [{"words": legacy_words, "highlight_words": ["XUYÊN ĐÊM"], "phase": "tension", "endSec": 1.1}]
        )
        legacy_joined = [" ".join(w["text"] for w in c["words"]) for c in legacy_chunks]
        self.assertEqual(legacy_joined, ["PHẢI HACKER", "XUYÊN ĐÊM"])

        # 2) Prop alias resolution maps stamp/invoice and avoids random fallbacks
        self.assertEqual(resolve_prop_name("con_dau_do"), "stamp")
        self.assertEqual(resolve_prop_name("to_hoa_don_gia"), "invoice")
        self.assertEqual(resolve_prop_name("unknown_prop_xyz"), "none")

        # 3) Deduplicate bulb reaction icon when character holds bulb prop
        self.assertEqual(
            _resolve_auto_reaction_icon({"reaction_icon": "bulb"}, [{"prop": "bulb", "expression": "happy"}]),
            "none",
        )

    def test_walkie_talkie_root_fixes(self):
        from audio_pipeline import _proportional_word_timings
        from localization import apply_tts_phonetics
        from stickman_compositor import composite_scene
        from PIL import Image

        # 1) Long phrase "THỦ PHẠM: | TÒA NHÀ BỘ ĐÀM" keeps every character including "ĐÀM" and respects scene_end
        sub = "THỦ PHẠM: | TÒA NHÀ BỘ ĐÀM | VÁCH KÍNH CONG LÕM"
        timings = _proportional_word_timings(sub, 3.0)
        chunks = render_short._build_subtitle_chunks(
            [{"words": timings, "highlight_words": ["TÒA NHÀ BỘ ĐÀM"], "phase": "tension", "startSec": 0.0, "endSec": 3.0}]
        )
        all_text = "".join(w["text"] for c in chunks for w in c["words"])
        self.assertEqual(all_text, sub.replace("|", "").replace(" ", ""))
        self.assertIn("ĐÀM", all_text)
        self.assertLessEqual(chunks[-1]["end_sec"], 3.0 - 0.03 + 1e-6)
        self.assertGreaterEqual(chunks[0]["start_sec"], 0.0)

        # 2) All characters (including character #2) share ground_level_ratio (no floating -0.025 lift)
        with tempfile.TemporaryDirectory() as td:
            bg = Path(td) / "bg.png"
            out = Path(td) / "out.png"
            Image.new("RGB", (1080, 1920), (200, 220, 240)).save(bg)
            res = composite_scene(
                bg,
                out,
                [
                    {"id": "a", "position": "left", "pose": "standing", "facing": "right"},
                    {"id": "b", "position": "right", "pose": "faceplant", "facing": "left"},
                ],
                shot_type="medium_scene",
                ground_level_ratio=0.80,
            )
            self.assertEqual(len(res["placements"]), 2)
            # Both share exact same y_anchor ground line
            y0 = res["placements"][0]["foot_y"]
            y1 = res["placements"][1]["foot_y"]
            self.assertEqual(y0, y1)

        # 3) architect NEVER maps to security_cap / uniform
        style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
        step_a = _step_a_fixture(45)
        step_b = _step_b_stickman_fixture(10)
        step_b["character_profiles"].append(
            {"id": "architect", "name": "Kiến trúc sư", "role": "architect", "appearance": "white head", "hair": "none", "outfit": "suit", "proportions": "stickman"}
        )
        step_b["stickman_cast"].append(
            {"id": "architect", "outfit_type": "uniform", "outfit_color": "#38BDF8", "headgear": "security_cap", "facial_hair": "none"}
        )
        merged = generator._merge_step_a_and_b(step_a, step_b, style, "stickman_2d_on_3d")
        proj = generator.normalize(merged, style, "stickman_2d_on_3d", "vi", duration=45)
        arch = next(c for c in proj["stickman_cast"] if c["id"] == "architect")
        self.assertNotEqual(arch["outfit_type"], "uniform")
        self.assertNotEqual(arch["headgear"], "security_cap")
        self.assertEqual(arch["outfit_type"], "suit")

        # 4) _sanitize_visual_prompt forbids rubber stamp lettering and signs
        san = generator._sanitize_visual_prompt("Scene with #F97316 wall and #38BDF8 sky")
        self.assertIn("no rubber stamp lettering", san.lower())
        self.assertIn("no signs", san.lower())
        self.assertNotIn("#F97316", san)

        # 5) TTS_PHONETIC_MAP transforms Las Vegas -> Lát Vê-gát for TTS without altering subtitles
        self.assertIn("Lát Vê-gát", apply_tts_phonetics("Ở Las Vegas có tòa nhà"))
        self.assertIn("Da-gua", apply_tts_phonetics("chiếc xe Jaguar đen"))
        self.assertIn("Luân Đôn", apply_tts_phonetics("tại London"))

    def test_three_phase_create_project_with_critic_retry_and_models(self):
        step_a_bad = _step_a_fixture(45)
        step_a_good = _step_a_fixture(45)
        hook = "Tại sao soi gương rõ đẹp, mà mở cam thường chụp phát nhìn như người lạ?"
        step_a_good["scenes"][0].update(narration="Xin chào bạn", subtitle_text="Xin chào | bạn",
                                          highlight_words=["bạn"])
        step_a_good["hook_candidates"] = [hook]
        step_b_good = _step_b_stickman_fixture(10)

        calls: list[dict] = []

        def fake_gemini(
            parts,
            schema,
            system_instruction=None,
            temperature=None,
            model=None,
            model_candidates=None,
            exclude_models=None,
            used_model_out=None,
        ):
            chosen = (model_candidates[0] if model_candidates else model) or p2.DEFAULT_SCRIPT_WRITER_MODEL
            if exclude_models and model_candidates:
                non_excl = [m for m in model_candidates if m not in exclude_models]
                if non_excl:
                    chosen = non_excl[0]
            if isinstance(used_model_out, dict):
                used_model_out["model"] = chosen
            calls.append(
                {
                    "text": parts[0]["text"],
                    "schema": schema,
                    "system_instruction": system_instruction,
                    "temperature": temperature,
                    "model": chosen,
                    "model_candidates": model_candidates,
                    "exclude_models": exclude_models,
                }
            )
            idx = len(calls)
            if idx == 1:
                return step_a_bad
            if idx == 2:
                return {"passed": False, "issues": ["Loop chưa mượt"]}
            if idx == 3:
                return step_a_good
            return step_b_good

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(generator, "ROOT", Path(directory)),
            patch.object(generator, "gemini_json", side_effect=fake_gemini),
        ):
            (Path(directory) / "styles").mkdir()
            (Path(directory) / "styles/stickman_2d_on_3d.json").write_text(
                json.dumps(DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"], ensure_ascii=False),
                encoding="utf-8",
            )
            history = [{"style": "stickman_2d_on_3d", "duration_sec": 45, "channel_id": "test",
                        "hook_retention_3s": 65, "end_pct": 40} for _ in range(3)]
            target = generator.create_project("Cãi nhau đứng hình", "stickman_2d_on_3d", "test_3phase", duration=45, recent_projects=history)
            self.assertIn("Giữ chân trung vị trên 3 video", calls[0]["text"])
            self.assertTrue(target.exists())
            saved = json.loads(target.read_text(encoding="utf-8"))
            self.assertIn("story_blueprint", saved)
            self.assertIn("vi", saved["localizations"])
            self.assertIn(hook, calls[3]["text"])
            first = saved["scenes"][0]
            self.assertEqual(first["narration"], hook)
            self.assertEqual(first["subtitle_text"], hook)
            self.assertNotIn("bạn", first["highlight_words"])
            self.assertEqual(saved["localizations"]["vi"]["scenes_text"]["scene_01"]["subtitle_text"], hook)
            gm = saved["generation_meta"]
            self.assertEqual(gm["retention_feedback"]["sample_size"], 3)
            expected_critic_models = p2.get_script_critic_models()
            self.assertEqual(
                {k: gm[k] for k in ("writer_model", "critic_model", "storyboard_model", "render_mode")},
                {
                    "writer_model": p2.DEFAULT_SCRIPT_WRITER_MODELS[0],
                    "critic_model": expected_critic_models[0],
                    "storyboard_model": p2.DEFAULT_STORYBOARD_MODELS[0],
                    "render_mode": "sprite_overlay",
                },
            )
            self.assertIn("hook_score", gm)
            self.assertIn("score", gm["hook_score"])
            self.assertIn("passed", gm["hook_score"])

        # Step A -> Critic (fail, excludes writer) -> Step A retry -> Step B
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[0]["model_candidates"], list(p2.DEFAULT_SCRIPT_WRITER_MODELS))
        self.assertEqual(calls[0]["temperature"], 0.78)
        self.assertIn("Người Que Giải Mã", calls[0]["system_instruction"])
        self.assertEqual(calls[1]["model_candidates"], expected_critic_models)
        self.assertEqual(calls[1]["exclude_models"], [p2.DEFAULT_SCRIPT_WRITER_MODELS[0]])
        self.assertEqual(calls[1]["temperature"], 0.1)
        self.assertEqual(calls[2]["model_candidates"], list(p2.DEFAULT_SCRIPT_WRITER_MODELS))
        self.assertIn("Loop chưa mượt", calls[2]["text"])
        self.assertEqual(calls[3]["model_candidates"], list(p2.DEFAULT_STORYBOARD_MODELS))
        self.assertEqual(calls[3]["temperature"], 0.25)

    def test_step_b_retry_limit(self):
        step_a_good = _step_a_fixture(45)
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(generator, "ROOT", Path(directory)),
            patch.object(
                generator,
                "gemini_json",
                side_effect=[step_a_good, {"passed": True, "issues": []}, {}, {}],
            ) as mock,
        ):
            (Path(directory) / "styles").mkdir()
            (Path(directory) / "styles/stickman_2d_on_3d.json").write_text(
                json.dumps(DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"], ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                generator.create_project("idea", "stickman_2d_on_3d", "test_fail", duration=45)
            # 1 Step A + 1 Critic + 2 Step B attempts
            self.assertEqual(mock.call_count, 4)
            self.assertFalse((Path(directory) / "projects/test_fail/project.json").exists())

    def test_gemini_json_forwards_system_instruction_temperature_and_model(self):
        captured: list[tuple[str, dict]] = []

        def fake_post(url, payload, headers):
            captured.append((url, payload))
            return {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}

        with patch.object(p2, "env", return_value="fake-key"), patch.object(p2, "post_json", side_effect=fake_post):
            out = p2.gemini_json(
                [{"text": "hello"}],
                {"type": "object"},
                system_instruction="Be concise",
                temperature=0.78,
                model="gemini-3.5-flash",
            )
        self.assertEqual(out, {"ok": True})
        url, payload = captured[0]
        self.assertIn("gemini-3.5-flash:generateContent", url)
        self.assertEqual(payload["systemInstruction"], {"parts": [{"text": "Be concise"}]})
        self.assertEqual(payload["generationConfig"]["temperature"], 0.78)

    def test_critic_and_retry_transient_failures_preserve_initial_draft(self):
        step_a_good = _step_a_fixture(45)
        step_b_good = _step_b_stickman_fixture(10)

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(generator, "ROOT", Path(directory)),
            patch.object(
                generator,
                "gemini_json",
                side_effect=[
                    step_a_good,
                    TimeoutError("The read operation timed out"),
                    step_b_good,
                ],
            ),
        ):
            (Path(directory) / "styles").mkdir()
            (Path(directory) / "styles/stickman_2d_on_3d.json").write_text(
                json.dumps(DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"], ensure_ascii=False),
                encoding="utf-8",
            )
            target = generator.create_project("idea", "stickman_2d_on_3d", "test_critic_fb", duration=45)
            saved = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(saved["generation_meta"]["critic_model"], "deterministic_fallback")

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(generator, "ROOT", Path(directory)),
            patch.object(
                generator,
                "gemini_json",
                side_effect=[
                    step_a_good,
                    {"passed": False, "issues": ["Loop chưa mượt"]},
                    p2.HttpJsonError(503, "Service Unavailable", body="overloaded"),
                    step_b_good,
                ],
            ),
        ):
            (Path(directory) / "styles").mkdir()
            (Path(directory) / "styles/stickman_2d_on_3d.json").write_text(
                json.dumps(DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"], ensure_ascii=False),
                encoding="utf-8",
            )
            target = generator.create_project("idea", "stickman_2d_on_3d", "test_retry_fb", duration=45)
            saved = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(len(saved["scenes"]), 10)

    def test_word_limit_grace_and_fast_critic_and_no_redundant_step_b_retry(self):
        # 1) 30s script with a 20-word scene (1 over hard_max=19, within +4 grace) normalizes cleanly
        style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
        step_a_30 = _step_a_fixture(30)
        step_a_30["scenes"][3]["narration"] = " ".join(["từ"] * 20)
        step_b_30 = _step_b_stickman_fixture(8)
        merged_30 = generator._merge_step_a_and_b(step_a_30, step_b_30, style, "stickman_2d_on_3d")
        proj_30 = generator.normalize(merged_30, style, "stickman_2d_on_3d", "vi", duration=30)
        self.assertEqual(len(proj_30["scenes"]), 8)

        # 2) Deterministic critic failure skips LLM critic call
        with patch.object(generator, "gemini_json") as mock_llm:
            verdict, model_used = generator._critique_vietnamese_script(step_a_30, 30, writer_model_used="gemini-3.6-flash")
        self.assertFalse(verdict["passed"])
        self.assertEqual(model_used, "deterministic_fast")
        mock_llm.assert_not_called()

        # 3) Runaway 25-word scene for 30s raises ValueError immediately WITHOUT re-running Step B
        step_a_too_long = _step_a_fixture(30)
        step_a_too_long["scenes"][3]["narration"] = " ".join(["từ"] * 25)
        step_b_calls = {"n": 0}

        def fake_llm(parts, schema, **kwargs):
            if schema is generator.STEP_A_SCHEMA:
                return step_a_too_long
            step_b_calls["n"] += 1
            return step_b_30

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(generator, "ROOT", Path(directory)),
            patch.object(generator, "gemini_json", side_effect=fake_llm),
        ):
            (Path(directory) / "styles").mkdir()
            (Path(directory) / "styles/stickman_2d_on_3d.json").write_text(
                json.dumps(style, ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "narration has 25 words"):
                generator.create_project("idea", "stickman_2d_on_3d", "test_no_stepb_retry", duration=30)
        self.assertEqual(step_b_calls["n"], 1)

    def test_auto_pick_hook_syncs_subtitle_and_normalize_strips_title_pipe(self):
        style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
        step_a = _step_a_fixture(45)
        step_a["title"] = "Vì Sao Càng Lớn Thời Gian Trôi Càng Nhanh? | Người Que Giải Mã"
        step_a["scenes"][0]["narration"] = "Chào bạn hôm nay mình kể chuyện"
        step_a["scenes"][0]["subtitle_text"] = "PHỤ ĐỀ CŨ | LỆCH THOẠI"
        better_hook = "Tại sao càng lớn, cả một năm lại trôi qua nhanh như chớp mắt?"
        step_a["hook_candidates"] = [better_hook]
        step_b = _step_b_stickman_fixture(10)

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(generator, "ROOT", Path(directory)),
            patch.object(
                generator,
                "gemini_json",
                side_effect=[step_a, step_a, step_b],
            ),
        ):
            (Path(directory) / "styles").mkdir()
            (Path(directory) / "styles/stickman_2d_on_3d.json").write_text(
                json.dumps(style, ensure_ascii=False),
                encoding="utf-8",
            )
            target = generator.create_project("idea", "stickman_2d_on_3d", "test_sync_hook", duration=45)
            saved = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(saved["meta"]["title"], "Vì Sao Càng Lớn Thời Gian Trôi Càng Nhanh?")
        self.assertEqual(saved["scenes"][0]["narration"], better_hook)
        self.assertEqual(saved["scenes"][0]["subtitle_text"], better_hook)
