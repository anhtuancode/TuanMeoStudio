import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from stage3d import analyze, stage_project


class StoryTest(unittest.TestCase):
    def test_location_and_action(self):
        rows = analyze("Nam vào quán cà phê rồi trả tiền mặt. Anh uống cà phê. Về nhà, anh mở hộp.")
        self.assertEqual([r["stage"]["location"] for r in rows], ["cafe","cafe","cafe","living","living"])
        self.assertEqual(rows[1]["stage"]["actors"], [0,1])
        self.assertEqual(rows[2]["stage"]["actions"][0]["interaction"], "drink")

    def test_phone_and_money(self):
        rows = analyze("Ngồi trên sofa. Mở điện thoại rồi lướt xem số dư. Tôi sốc vì hết tiền.")
        self.assertTrue(rows[1]["stage"]["actions"][0]["seated"])
        self.assertEqual(rows[2]["stage"]["actions"][0]["interaction"], "scroll")
        self.assertEqual(rows[-1]["stage"]["acting"][0]["mood"], 10)

    def test_unsupported(self):
        with self.assertRaises(ValueError):
            analyze("Tôi lái phi thuyền trên sao Hỏa.")
        with self.assertRaises(ValueError):
            analyze("Tôi đang ngồi.", 16)

    def test_clips(self):
        from stage3d_plan import plan_stage
        project = stage_project("Nam quét mã QR. Anh trả tiền mặt.")
        clips, _, _, timeline = plan_stage(project["scenes"], [2.1, 2.3])
        self.assertEqual(sum(c["frames"] for c in clips), timeline["total_frames"]-5)
        self.assertEqual([c["camera"] for c in clips[:3]], [3,6,3])
        self.assertTrue(all(c["from"]<=c["to"] for c in clips))
        self.assertEqual(clips[2]["to"], 1)

    def test_reject_invalid_stage(self):
        from stage_qa import validate_scene, validate_plan
        from stage3d_plan import plan_stage
        scene = analyze("Nam uống nước.")[0]["stage"]
        for bad in [{"actors":[0,0]}, {"camera":16}, {"location":"moon"},
                    {"actions":[{"interaction":"drink","empty":True}]}, {"camera":6}]:
            with self.assertRaises(ValueError):
                validate_scene({**scene,**bad})
        clips, _, _, timeline = plan_stage(stage_project("Nam quét mã QR.")["scenes"], [2.2])
        validate_plan(clips,timeline)
        clips[1]["from"] = .1
        with self.assertRaises(ValueError):
            validate_plan(clips,timeline)

    def test_laptop(self):
        rows = analyze("Nữ nhân viên văn phòng mở laptop. Cô gõ phím.")
        self.assertTrue(rows[0]["stage"]["actions"][0]["opening"])
        self.assertNotIn("opening", rows[1]["stage"]["actions"][0])

    def test_usage_history(self):
        import json
        import tempfile
        from api.paths import StudioPaths
        from api.db import JobDB
        from api.job_manager import JobManager
        with tempfile.TemporaryDirectory() as directory:
            paths = StudioPaths(Path(directory))
            db = JobDB(paths.db_path)
            manager = JobManager(db, paths)
            folder = paths.projects_dir / "demo"
            folder.mkdir(parents=True)
            project = stage_project("Nam quét mã QR.")
            (folder / "project.json").write_text(json.dumps(project),encoding="utf8")
            manager._post_success_hook({"stage":"render","project_slug":"demo","kind":"stage"})
            with db._connect() as connection:
                keys = {row[0] for row in connection.execute("select asset from stage_usage")}
            self.assertIn("interactions:5",keys)
            self.assertIn("locations:13",keys)

    def test_shipping_comparison(self):
        from stage3d import shopping_context
        self.assertEqual(shopping_context("Chi thêm trăm nghìn hay trả mười lăm nghìn tiền ship?"), (15000, 100000))
        self.assertEqual(shopping_context("Chi thêm hai trăm nghìn hay trả mười lăm nghìn tiền ship?"), (15000, 200000))
        self.assertEqual(shopping_context("Phí ship là 40.000, mua thêm 60.000 để tiết kiệm 20.000."), (40000, 60000))
        self.assertIsNone(shopping_context("Phí ship 40.000, mua thêm 20.000."))
        scenes = analyze("Chi thêm 60.000 hay trả 12.000 tiền ship? Tôi tiết kiệm 48.000.")
        card = scenes[1]["stage"]["comparison"]
        self.assertEqual((card["left"],card["right"],card["note"]),("60.000đ","12.000đ","Tiết kiệm 48.000đ"))
        self.assertNotIn("comparison",analyze("Hôm nay tôi mua đồ.")[0]["stage"])

    def test_picture_cache_keeps_other_scenes(self):
        from stage_cache import segments
        from stage3d_plan import plan_stage
        scenes = stage_project("Nam quét mã QR. Anh mở ví. Cô Mai vẫy tay.")["scenes"]
        clips,_,_,timeline = plan_stage(scenes,[2,2,2])
        data = {"clips":clips,"voice":[]}
        original = list(segments(data,timeline,"one"))
        clips[-1]["light"] = "sunset"
        updated = list(segments(data,timeline,"one"))
        self.assertEqual(original[:2],updated[:2])
        self.assertNotEqual(original[2],updated[2])
        self.assertNotEqual(updated,list(segments(data,timeline,"two")))

    def test_project(self):
        project = stage_project("Tài xế lên xe hơi. Anh lái xe.")
        self.assertEqual(project["pipeline"]["budget"]["max_project_cost"], 0)
        self.assertEqual(project["scenes"][0]["stage3d"]["actors"], [12])
        self.assertEqual(project["scenes"][1]["stage3d"]["location"], "car")
