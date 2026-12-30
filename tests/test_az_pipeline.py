import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from az_director import locked_project, plan, prepare
from az_graphics import graphic
from az_review import ai_review, calibration, compare_card, criteria, repair_plan
from localization import output_paths
from quality_check import check_number_fact_sync
from youtube_publisher import PublishError, check_qa_gate


class TestAZPipeline(unittest.TestCase):
    def test_source_and_prices(self):
        text = "Cảnh 1 | Mở đầu\nnarration: Áo giảm nửa giá còn ba trăm nghìn\n"
        text += "subtitle_text: Áo giảm 50% còn 300K\noverlay_labels: 600K, 300K"
        project = locked_project(text)
        scene = project["scenes"][0]
        self.assertEqual(project["source_script"], text)
        self.assertEqual(project["pipeline"]["budget"]["max_project_cost"], 0)
        self.assertFalse(check_number_fact_sync(scene["narration"], scene["subtitle_text"]))
        cfg = plan(project)[0]
        self.assertEqual(cfg["values"], [600, 300])
        scene["shots"] = [{"card_anim": dict(cfg, values=[800, 400])}]
        self.assertEqual(len(repair_plan(project)), 1)
        self.assertFalse(repair_plan(project))
        with self.assertRaises(ValueError):
            criteria(project, {"scenes": []})
        scene["subtitle_text"] = "Áo giảm 40% còn 300K"
        with self.assertRaises(ValueError):
            plan(project)

    def test_wrong_digit(self):
        cfg = plan(locked_project("Áo 600K còn 300K"))[0]
        img = Image.new("RGB", (540, 960))
        graphic(ImageDraw.Draw(img), cfg, .85)
        self.assertEqual(compare_card(img, cfg), 1)
        self.assertLess(compare_card(img, dict(cfg, values=[600, 390])), .9)

    def test_generic_cards(self):
        cases = [
            ("Miễn phí vận chuyển có thật sự miễn phí?", "bill"),
            ("Mua hai tặng một, bạn cần mấy ly?", "cup_price"),
            ("Trả góp mỗi tháng nhỏ, tính tổng tiền", None),
        ]
        with tempfile.TemporaryDirectory() as folder:
            for line, field in cases:
                project = locked_project(line)
                prepare(project, folder)
                shot = project["scenes"][0]["shots"][0]
                if field:
                    self.assertEqual(shot["card_anim"][field], "₫")
                else:
                    self.assertNotIn("card_anim", shot)

    def test_ai_must_review_each_scene(self):
        project = locked_project("Mở đầu\nKết")
        rows = [{"id": sc["id"], "times": [0, 1, 2]} for sc in project["scenes"]]
        frames = [(0, Image.new("RGB", (54, 96)))] * 6
        result = [
            {"id": r["id"], "defects": [], "critical": False, "score": 9.5} for r in rows
        ]
        with patch.dict(os.environ, STUDIO_VISION_MODEL="test"), patch("urllib.request.urlopen") as call:
            for score, status in [(9.5, "passed"), (8.9, "review"), (False, "unverified")]:
                result[1]["score"] = score
                call.side_effect = [io.BytesIO(json.dumps({"response": json.dumps(item)}).encode())
                                    for item in result]
                self.assertEqual(ai_review(project, rows, frames)["status"], status)
                self.assertEqual(len(json.loads(call.call_args.args[0].data)["images"]), 3)
        with patch.dict(os.environ, STUDIO_VISION_MODEL=""):
            self.assertEqual(ai_review(project, rows, frames)["status"], "unverified")

    def test_publish_and_calibration(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = output_paths(root, "vi")["qa_report"]
            path.parent.mkdir(parents=True, exist_ok=True)
            report = {"status": "passed", "video_sha256": "test", "az_review": {
                "passed": False, "ai": {"status": "review", "score": 8.5}
            }}
            path.write_text(json.dumps(report), encoding="utf8")
            with self.assertRaises(PublishError):
                check_qa_gate(root, True, "vi")
            self.assertIsNone(calibration(report, {"video_sha256": "other", "score": 7}))
            self.assertTrue(calibration(report, {"video_sha256": "test", "score": 7})["disagreement"])
