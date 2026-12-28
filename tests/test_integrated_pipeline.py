"""Unit tests ($0 mocked) for Path A integrated_ai full-frame pipeline, Vision QA, phonetics, and locked_script."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from audio_pipeline import _proportional_word_timings
import image_engine as images
from localization import apply_tts_phonetics
import render_short
import script_generator as sg
from style_presets import DEFAULT_STYLE_PRESETS
import vision_qa


def _sample_png_bytes(color: tuple[int, int, int] = (240, 140, 40)) -> bytes:
    from io import BytesIO

    buf = BytesIO()
    Image.new("RGB", (360, 640), color).save(buf, format="PNG")
    return buf.getvalue()


class TestIntegratedPipeline(unittest.TestCase):
    def test_subtitle_invariant_and_scene_end_clamp(self) -> None:
        sub = "THỦ PHẠM: | TÒA NHÀ BỘ ĐÀM | VÁCH KÍNH CONG LÕM"
        timings = _proportional_word_timings(sub, 3.0)
        chunks = render_short._build_subtitle_chunks(
            [{"words": timings, "highlight_words": ["TÒA NHÀ BỘ ĐÀM"], "phase": "tension", "startSec": 0.0, "endSec": 3.0}]
        )
        self.assertTrue(render_short.verify_subtitle_invariant(sub, chunks))
        for ch in chunks:
            self.assertGreaterEqual(ch["start_sec"], 0.0)
            self.assertLessEqual(ch["end_sec"], 3.0 - 0.03 + 1e-6)
            for w in ch["words"]:
                self.assertNotIn("|", w["text"])
        self.assertIn("ĐÀM", "".join(w["text"] for c in chunks for w in c["words"]))

    def test_tts_phonetics_preserves_subtitles(self) -> None:
        raw = "Sự cố ở Las Vegas với chiếc Jaguar tại London và Google, Facebook, YouTube, iPhone, Hacker"
        spoken = apply_tts_phonetics(raw)
        for expected in ("Lát Vê-gát", "Da-gua", "Luân Đôn", "Gu-gồ", "Phây-búc", "Du-túp", "Ai-phôn", "Hách-cơ"):
            self.assertIn(expected, spoken)
        # Original subtitle string stays untouched
        self.assertIn("Las Vegas", raw)
        self.assertIn("Jaguar", raw)

    def test_comedy_silence_ffmpeg_filter_builder(self) -> None:
        flt = render_short.build_comedy_silence_filter([(22.5, 22.9)])
        self.assertIn("between(t,22.500,22.900)", flt)
        self.assertIn(",0.001,", flt)  # Existing -60 dB dip
        self.assertIn("eval=frame", flt)
        self.assertEqual(render_short.build_comedy_silence_filter([]), "[bgm_ducked_pre]anull[bgm_ducked]")

    def test_vision_qa_self_healing_retry_and_contact_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            (pdir / "scenes").mkdir()
            proj = {
                "engine": "media",
                "style_ref": "stickman_2d_on_3d",
                "render_mode": "integrated_ai",
                "character_profiles": {},
                "scenes": [
                    {
                        "id": "scene_01",
                        "phase": "hook",
                        "narration": "Rán trứng trong chảo giữa phố!",
                        "character_ids": ["nguoi_que_giai_ma"],
                        "cast_ids": ["nguoi_que_giai_ma"],
                        "required_props": ["frying_pan", "egg"],
                        "visual_action": "Chảo rán có trứng ốp la chín vàng",
                        "image_prompt": "Orange hoodie stickman beside a black frying pan on sunny sidewalk. Strictly no text.",
                    }
                ],
            }
            proj_path = pdir / "project.json"
            proj_path.write_text(json.dumps(proj, ensure_ascii=False), encoding="utf-8")

            seen_prompts: list[str] = []

            class FakeAdapter:
                name = "fake"
                model = "fake-v1"
                last_used_provider = "fake"
                last_used_model = "fake-v1"

                def generate(self, prompt, seed, negative_prompt=None):
                    seen_prompts.append(prompt)
                    return _sample_png_bytes((250, 120, 30) if len(seen_prompts) == 1 else (30, 180, 90))

            qa_calls = {"n": 0}

            def fake_qa(_parts, _schema):
                qa_calls["n"] += 1
                if qa_calls["n"] == 1:
                    return {
                        "passed": False,
                        "score": 4,
                        "defects": ["2E10 text on stamp", "empty frying pan"],
                        "fix_instruction_en": "Remove all stamp text and clearly show a fried egg inside the black pan",
                    }
                return {"passed": True, "score": 9, "defects": [], "fix_instruction_en": ""}

            def fake_inspect(img_path, scene, mascot_ref_path=None, llm_fn=None):
                return vision_qa.inspect_scene_image(img_path, scene, mascot_ref_path=mascot_ref_path, llm_fn=fake_qa)

            with patch.object(images, "select_provider", return_value=FakeAdapter()):
                images.process_project(
                    proj_path,
                    vision_qa=True,
                    max_qa_retries=2,
                    vision_qa_fn=fake_qa,
                )

            self.assertEqual(len(seen_prompts), 2)
            self.assertIn("CRITICAL FIX: Remove all stamp text", seen_prompts[1])
            self.assertTrue((pdir / "qa_report.json").is_file())
            self.assertTrue((pdir / "contact_sheet.jpg").is_file())
            report = json.loads((pdir / "qa_report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["retried_scenes"], ["scene_01"])
            self.assertEqual(report["passed_count"], 1)
            # Integrated mode MUST NOT leave _bg.png / _fg.png sprite layers
            self.assertFalse((pdir / "scenes" / "scene_01_bg.png").exists())
            self.assertFalse((pdir / "scenes" / "scene_01_fg.png").exists())

    def test_locked_script_preserves_verbatim_lines_and_integrated_prompt(self) -> None:
        style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
        beats = ["hook", "setup", "setup", "rising_tension", "rising_tension", "rising_tension", "twist", "twist", "twist", "loop_ending"]
        locked = [
            {
                "id": f"scene_{i:02d}",
                "beat": beats[i - 1],
                "narration": (
                    "Gương chảy méo xệch như sáp nến!" if i == 3
                    else ("Biệt danh đổi thành Chảo Rán Chọc Trời!" if i == 9 else f"Câu chốt cảnh {i} rất rõ ràng.")
                ),
                "subtitle_text": "CHẢY MÉO XỆCH" if i == 3 else ("CHẢO RÁN CHỌC TRỜI!" if i == 9 else f"CẢNH {i}"),
                "highlight_words": ["CHẢY MÉO XỆCH"] if i == 3 else (["CHẢO RÁN CHỌC TRỜI"] if i == 9 else [f"CẢNH {i}"]),
                "cast_ids": ["nguoi_que_giai_ma"],
                "required_props": [],
                "visual_action": "Người que áo cam đứng trước phố London",
                "pause_after_ms": 400 if i == 10 else 0,
                "bgm_mode": "comedy_silence" if i == 7 else "normal",
            }
            for i in range(1, 11)
        ]
        step_b_out = {
            "character_profiles": [
                {
                    "id": "nguoi_que_giai_ma",
                    "name": "Người Que Giải Mã",
                    "role": "main",
                    "appearance": "round white head",
                    "hair": "none",
                    "outfit": "orange hoodie",
                    "proportions": "stickman",
                }
            ],
            "location_bible": [
                {"id": "loc_a", "name": "London", "environment": "sunny street", "lighting": "daylight", "palette_notes": "warm"},
                {"id": "loc_b", "name": "Studio", "environment": "dark navy studio", "lighting": "cool_tech_clean", "palette_notes": "navy"},
            ],
            "stickman_cast": [{"id": "nguoi_que_giai_ma", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses"}],
            "scenes": [
                {
                    "id": f"scene_{i:02d}",
                    "character_ids": ["nguoi_que_giai_ma"],
                    "location_id": "loc_a" if i < 6 else "loc_b",
                    "shot_type": "medium_scene",
                    "camera_angle": "medium",
                    "scene_mood_light": "daylight",
                    "stickman_overlay": [],
                    "image_prompt": f"Full-frame 2D orange hoodie stickman scene {i} on London street.",
                    "video_prompt": f"Vertical 9:16 push-in from first frame scene {i}.",
                    "motion": "zoom_in",
                    "transition": "cut",
                    "sfx": "none",
                }
                for i in range(1, 11)
            ],
        }
        calls = []

        def fake_gemini(parts, schema, **kwargs):
            calls.append(kwargs.get("temperature"))
            return step_b_out

        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(sg, "ROOT", Path(td)),
            patch.object(sg, "gemini_json", side_effect=fake_gemini),
        ):
            (Path(td) / "styles").mkdir()
            (Path(td) / "styles/stickman_2d_on_3d.json").write_text(json.dumps(style, ensure_ascii=False), encoding="utf-8")
            out = sg.create_project(
                "Tòa nhà 200 triệu bảng",
                "stickman_2d_on_3d",
                "walkie_locked",
                duration=45,
                render_mode="integrated_ai",
                locked_scenes=locked,
            )
            proj = json.loads(out.read_text(encoding="utf-8"))

        # Only Step B called (Step A skipped!)
        self.assertEqual(len(calls), 1)
        self.assertEqual(proj["render_mode"], "integrated_ai")
        self.assertEqual(proj["scenes"][2]["narration"], "Gương chảy méo xệch như sáp nến!")
        self.assertEqual(proj["scenes"][8]["narration"], "Biệt danh đổi thành Chảo Rán Chọc Trời!")
        self.assertNotIn("zero people", proj["scenes"][0]["image_prompt"].lower())
        self.assertIn("bright orange pullover hoodie", proj["scenes"][0]["image_prompt"].lower())

    def test_sprite_overlay_default_empty_bg_vision_qa_and_close_reaction_crop(self) -> None:
        from stickman_compositor import composite_scene

        # 1) Default render_mode is strictly sprite_overlay
        self.assertEqual(sg.DEFAULT_RENDER_MODE, "sprite_overlay")

        # 2) Background prompt ALWAYS includes EMPTY SCENE WITHOUT CHARACTERS + Strictly NO people, NO stickmen
        style = DEFAULT_STYLE_PRESETS["stickman_2d_on_3d"]
        p = sg.locked_prompt(
            style,
            {},
            {"shot_type": "medium_scene", "scene_mood_light": "daylight", "stickman_overlay": [{"character_id": "nguoi_que_giai_ma"}], "image_prompt": "Sunny London sidewalk."},
            render_mode="sprite_overlay",
        )
        self.assertIn("EMPTY SCENE WITHOUT CHARACTERS", p)
        self.assertIn("Strictly NO people, NO stickmen", p)

        # 3) Vision QA in sprite_overlay mode instructs rejecting ANY people inside background
        with tempfile.TemporaryDirectory() as td:
            img_p = Path(td) / "bg.png"
            out_p = Path(td) / "out.png"
            Image.new("RGB", (1080, 1920), (180, 200, 220)).save(img_p)
            captured_prompt = {"text": ""}

            def capture_qa(parts, _schema):
                captured_prompt["text"] = parts[-1]["text"]
                return {"passed": False, "score": 2, "defects": ["person leaked in background"], "fix_instruction_en": "Remove ALL people"}

            res_qa = vision_qa.inspect_scene_image(img_p, {"id": "scene_01"}, llm_fn=capture_qa, render_mode="sprite_overlay")
            self.assertFalse(res_qa["passed"])
            self.assertIn("ZERO PEOPLE / ZERO STICKMEN", captured_prompt["text"])

            # 4) close_reaction crops waist-up anchored to bottom (feet pushed below frame edge)
            comp = composite_scene(
                img_p,
                out_p,
                [{"id": "nguoi_que_giai_ma", "outfit_type": "hoodie", "outfit_color": "#F97316", "headgear": "glasses", "expression": "happy", "pose": "standing", "position": "center", "facing": "front", "prop": "frying_pan"}],
                shot_type="close_reaction",
                ground_level_ratio=0.80,
            )
            self.assertEqual(comp["characters_rendered"], 1)
            self.assertGreater(comp["placements"][0]["paste_y"] + int(1920 * 0.80 * 0.90), 1920)


if __name__ == "__main__":
    unittest.main()
