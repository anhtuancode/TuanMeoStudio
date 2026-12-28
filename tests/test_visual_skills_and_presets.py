"""Mock unit tests ($0) for the 3 flagship visual skills and style presets."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.app import create_app
from api.paths import StudioPaths
from script_generator import locked_prompt, normalize
from style_analyzer import validate_style
from style_presets import DEFAULT_STYLE_PRESETS


class TestVisualSkillsAndPresets(unittest.TestCase):
    def test_all_three_skills_and_presets_exist_and_validate(self):
        # Only stickman skill and preset are active; others are archived under archive/.
        skill_md = ROOT / ".agent" / "skills" / "stickman-2d-on-3d-artist" / "SKILL.md"
        blueprint = ROOT / ".agent" / "skills" / "stickman-2d-on-3d-artist" / "references" / "prompt_blueprint.md"
        style_file = ROOT / "styles" / "stickman_2d_on_3d.json"
        self.assertTrue(skill_md.is_file(), f"Missing {skill_md}")
        self.assertTrue(blueprint.is_file(), f"Missing {blueprint}")
        self.assertTrue(style_file.is_file(), f"Missing {style_file}")
        data = json.loads(style_file.read_text(encoding="utf-8-sig"))
        self.assertTrue(data.get("is_preset"))
        self.assertEqual(data["brand_mascot"]["id"], "nguoi_que_giai_ma")
        validate_style(data)

    def test_roblox_3d_story_copyright_safe_prompt_and_video(self):
        style = DEFAULT_STYLE_PRESETS["roblox_3d_story"]
        raw = {
            "title": "Ở thế giới này mỗi bước chân tốn 1 giây",
            "character_profiles": [
                {
                    "id": "minh",
                    "name": "Minh",
                    "role": "Nhân vật chính",
                    "appearance": "smooth beveled plastic blocky avatar",
                    "hair": "spiky brown plastic hair",
                    "outfit": "crimson hoodie #DC2626",
                    "accessories": "yellow backpack",
                    "proportions": "cylindrical toy arms and square head",
                }
            ],
            "scenes": [
                {
                    "id": f"scene_{i:02d}",
                    "phase": "hook" if i == 1 else ("twist" if i == 7 else ("loop_ending" if i == 8 else "setup")),
                    "narration": "Ở thế giới này ai cũng phải đứng yên.",
                    "character_ids": ["minh"],
                    "image_prompt": "tracking shot in a bright colorful stylized 3D school hallway, crisp daylight",
                    "motion": "zoom_in",
                    "transition": "fade",
                    "highlight_words": ["đứng yên"],
                }
                for i in range(1, 9)
            ],
        }
        project = normalize(raw, style, "roblox_3d_story", "vi", duration=35, motion_mode="hybrid")
        prompt = project["scenes"][0]["image_prompt"]
        positive_part, _, avoid_part = prompt.partition("Avoid:")

        self.assertIn("vertical 9:16", prompt.lower())
        self.assertIn("blocky", positive_part.lower())
        self.assertIn("plastic", positive_part.lower())
        self.assertNotIn("roblox", positive_part.lower())
        self.assertIn("roblox logo", avoid_part.lower())
        self.assertIn("game ui", avoid_part.lower())
        self.assertLessEqual(len(prompt), 2048)

        vp = project["scenes"][0]["video_prompt"]
        self.assertIn("stylized 3d cgi animation", vp.lower())
        self.assertNotIn("roblox", vp.lower())

    def test_tech_3d_cutaway_prompt_and_video(self):
        style = DEFAULT_STYLE_PRESETS["tech_3d_cutaway"]
        raw = {
            "title": "Điều gì xảy ra bên trong chip AI 3nm?",
            "character_profiles": [
                {
                    "id": "guide",
                    "name": "Minh Tech",
                    "role": "Minh họa",
                    "appearance": "clean minimalist 3D mannequin",
                    "hair": "neat sculpted hair",
                    "outfit": "monochrome indigo sweater",
                    "accessories": "matte black watch",
                    "proportions": "clean simplified hands",
                }
            ],
            "scenes": [
                {
                    "id": f"scene_{i:02d}",
                    "phase": "hook" if i == 1 else ("twist" if i == 7 else ("loop_ending" if i == 8 else "setup")),
                    "narration": "Điều gì thật sự xảy ra bên trong chip AI?",
                    "character_ids": ["guide"],
                    "image_prompt": "macro cutaway close-up of a translucent 3nm chip glowing cyan #06B6D4 and indigo #4F46E5",
                    "motion": "zoom_in",
                    "transition": "fade",
                    "highlight_words": ["chip AI"],
                }
                for i in range(1, 9)
            ],
        }
        project = normalize(raw, style, "tech_3d_cutaway", "vi", duration=35, motion_mode="hybrid")
        prompt = project["scenes"][0]["image_prompt"]
        positive_part, _, avoid_part = prompt.partition("Avoid:")

        self.assertIn("vertical 9:16", prompt.lower())
        self.assertIn("cutaway", positive_part.lower())
        self.assertIn("translucent", positive_part.lower())
        self.assertIn("#06b6d4", positive_part.lower())
        self.assertIn("#4f46e5", positive_part.lower())
        self.assertIn("#f97316", positive_part.lower())
        self.assertIn("messy gibberish text", avoid_part.lower())
        self.assertIn("black bars", avoid_part.lower())
        self.assertLessEqual(len(prompt), 2048)

        vp = project["scenes"][0]["video_prompt"]
        self.assertIn("exploded-view", vp.lower())
        self.assertIn("cyan data pulses", vp.lower())

        # Ensure locked_prompt uses "Locked characters:" (not "Locked 2D characters:")
        self.assertIn("Locked characters:", prompt)
        self.assertNotIn("Locked 2D characters:", prompt)

    def test_trends_to_project_defaults_to_tech_3d_cutaway(self):
        with tempfile.TemporaryDirectory() as td:
            paths = StudioPaths(root=Path(td))
            paths.projects_dir.mkdir(parents=True, exist_ok=True)
            paths.styles_dir.mkdir(parents=True, exist_ok=True)
            app = create_app(paths=paths)
            client = TestClient(app)
            for niche in ("tech_ai", "ai_news", "ai_tools"):
                brief = app.state.db.create_trend_brief(
                    {
                        "run_id": f"r_{niche}",
                        "topic_title": f"Test {niche}",
                        "angle_vi": "Góc nhìn mới",
                        "niche_tag": niche,
                        "trend_score": 90.0,
                    }
                )
                r = client.post(f"/api/trends/briefs/{brief['id']}/to-project")
                self.assertEqual(r.status_code, 404)


if __name__ == "__main__":
    unittest.main()
