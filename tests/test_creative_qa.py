import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import render_short
from creative_qa import evaluate, better_candidate
from retention_analyzer import feedback_for_script


class CreativeTests(unittest.TestCase):
    def test_action_and_spoken_cues_are_independent_of_caption(self):
        from director_skill_router import direct_scene
        from stickman_compositor import resolve_prop_name

        words = [{"text": t, "startSec": i*.3, "endSec": (i+1)*.3} for i, t in enumerate("Ông chủ cầm bản đồ".split())]
        sc = {"id": "a", "visual_action": "Ông chủ cầm bản đồ", "required_props": ["paper map"],
              "stickman_overlay": [{"character_id": "a", "prop": "none"}], "highlight_words": ["TẤM BẢN ĐỒ"],
              "sfx_cues": [{"type": "entry", "sfx": "paper_flip", "anchor_word": "cầm"},
                           {"type": "beat", "sfx": "soft_pop", "anchor_word": "bản đồ"}]}
        timing = {"id": "a", "start_frame": 0, "end_frame": 60, "still_source": True,
                  "narration": "Ông chủ cầm bản đồ", "word_timestamps": words, "speech_words": words}
        result = evaluate({"scenes": [sc]}, {"scenes": [timing]}, {"issues": []},
                          [{"samples": 10, "motion": 3, "rms_db": -16}])
        changes = result["scenes"][0]["changes"]
        self.assertEqual(changes["speech_highlights"], ["bản đồ"])
        self.assertEqual(changes["sfx_cues"][0]["type"], "beat")
        self.assertEqual(resolve_prop_name(changes["stickman_overlay"][0]["prop"]), "map")
        self.assertEqual(direct_scene({**sc, **changes}, words, 60, 30)["marks"], [27])
        self.assertEqual(sc["highlight_words"], ["TẤM BẢN ĐỒ"])

    def test_local_scoring_and_rejection(self):
        project = {"scenes": [{"id": "a", "motion": "zoom_in"}]}
        timing = {"id": "a", "start_frame": 0, "end_frame": 90, "narration": "Vì sao chiếc hộp lại trống?",
                  "still_source": True, "direction": {"motion": "zoom_in", "marks": [20]},
                  "word_timestamps": [{"text": "Vì"}], "speech_words": [{"startSec": 0}]}
        timeline = {"fps": 30, "scenes": [timing]}
        technical = {"status": "passed", "issues": []}
        old = evaluate(project, timeline, technical, [{"samples": 15, "motion": .2, "rms_db": -16}])
        self.assertEqual(old["scenes"][0]["changes"], {"motion": "punch_in"})
        new = evaluate(project, timeline, technical, [{"samples": 15, "motion": 2, "rms_db": -16}])
        self.assertTrue(better_candidate({**technical, "creative": old}, {**technical, "creative": new}, {"a": {}}))
        self.assertFalse(better_candidate({**technical, "creative": old}, {**technical, "creative": new, "status": "failed"}, {"a": {}}))
        timing["still_source"] = False
        self.assertFalse(evaluate(project, timeline, technical, [{"samples": 15, "motion": .2, "rms_db": -16}])["scenes"][0]["changes"])

    def test_repair_reuses_other_clips_and_voice_and_resumes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scenes").mkdir()
            (root / "audio").mkdir()
            ff = render_short.find_binary("ffmpeg")
            subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.2",
                            str(root / "audio/voice.wav")], check=True)
            scenes = []
            for i in range(3):
                sid = f"s{i}"
                Image.new("RGB", (360, 640), (45, 100, 160 + i*15)).save(root / "scenes" / f"{sid}.png")
                scenes.append({"id": sid, "narration": "Câu chuyện nhỏ", "voice_file": "voice.wav",
                               "motion": "zoom_in", "pause_after_ms": 0, "transition": "cut"})
            path = root / "project.json"
            path.write_text(json.dumps({"meta": {"width": 360, "height": 640}, "scenes": scenes,
                                       "audio": {"bgm_intro": None, "bgm_twist": None}}), encoding="utf-8")
            with patch.object(render_short, "build_scene_clip", wraps=render_short.build_scene_clip) as render, \
                 patch.object(render_short, "synthesize_tts") as tts:
                output = render_short.render_project(path, lang="vi")
                qa = render_short.cached_json(root / ".build_tmp/vi/qa_report.json")
                self.assertEqual(qa["video_sha256"], render_short.media_signature(output))
                self.assertTrue(qa["creative"]["repair"]["applied"])
                self.assertEqual(qa["creative"]["repair"]["scene_ids"], ["s2"])
                self.assertEqual(render.call_count, 4)
                render_short.render_project(path, lang="vi")
                self.assertEqual(render.call_count, 4)
                tts.assert_not_called()

    def test_feedback_needs_comparable_samples(self):
        row = {"style": "test", "channel_id": "UC1", "duration_sec": 40,
               "hook_retention_3s": 70, "end_pct": 35, "estimated": False}
        self.assertFalse(feedback_for_script([row]*2, "test", 40, "idea"))
        self.assertFalse(feedback_for_script([row]*3 + [{**row, "channel_id": "UC2"}], "test", 40, "idea"))
        self.assertFalse(feedback_for_script([row]*3, "test", 60, "idea"))
        self.assertEqual(feedback_for_script([row]*3, "test", 40, "idea")["sample_size"], 3)
        groups = [{**row, "features": {"hook_type": key}, "metrics": {"views": 300, "chose_to_view": pct}}
                  for key, pct in [("a", 65), ("b", 80)] for _ in range(3)]
        self.assertEqual(feedback_for_script(groups, "test", 40, "idea")["hook_type"], "b")
