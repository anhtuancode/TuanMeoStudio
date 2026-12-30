import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from director_2d import direct, plan
from shots import local_project, shot_paths, validate_shots


class OfficeDirection(unittest.TestCase):
    def test_local_story(self):
        lines = ["Họp năm phút, mất cả tiếng!", "Tôi nhìn đồng hồ. Đúng năm phút.",
                 "Sếp nhắn, họp thôi.", "Tôi hỏi, mình nhắn một dòng được không?",
                 "Sếp gật đầu. Rồi đặt lịch họp."]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"scenes"
            p = local_project("Họp", lines)
            direct(p, folder)
            scenes = p["scenes"]
            self.assertEqual([s["narration"] for s in scenes], lines)
            self.assertEqual(p["pipeline"]["budget"]["max_project_cost"], 0)
            self.assertEqual(sum(len(shot_paths(folder,s["shots"])) for s in scenes), 8)
            self.assertTrue((Path(tmp)/"audio"/"office_tap_440.wav").exists())
            original = scenes[0]["shots"][0]
            original["locked"] = True
            direct(p, folder)
            self.assertIs(scenes[0]["shots"][0],original)
            self.assertEqual(len(p["stickman_cast"]),2)

    def test_fallback_and_acting(self):
        self.assertEqual(plan(["Mười hai người nhân năm phút, bằng sáu mươi phút."]), [[("math","")]])
        self.assertEqual(plan(["Có 7 người", "Cộng lại là hai phút"]), [[("wide","")],[("host","")]])
        with self.assertRaises(ValueError):
            validate_shots([dict(id="a",image="a.png",layered=True,acting={"from":"neutral","at":1.3})])
