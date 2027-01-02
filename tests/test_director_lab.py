from contextlib import closing
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from director_lab import direct, motion_detail, profile, tune, repair_cameras, preview_cameras
from stage3d import stage_project
from stage3d_plan import plan_stage
from stage_cache import shot_segments
from stage_qa import validate_plan, validate_scene
import phase2_common
import vision_qa


class DirectorLab(unittest.TestCase):
    def test_token_usage(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, STUDIO_DB_PATH=d+"/stats.db", STUDIO_PROJECT_SLUG="demo"):
            result = {"usageMetadata":{"promptTokenCount":30,"candidatesTokenCount":5,"totalTokenCount":35}}
            phase2_common.record_usage("test",result,"qa")
            phase2_common.record_usage("test",{},"qa")
            with closing(sqlite3.connect(os.environ["STUDIO_DB_PATH"])) as db:
                self.assertEqual(db.execute("SELECT project,step,input,output,cached,total FROM token_usage").fetchall(),
                                 [("demo","qa",30,5,None,35)])

    def test_vision_cache(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d, patch.object(vision_qa,"gemini_json",return_value={"score":9,"passed":True}) as model:
            path = Path(d)/"sample.png"
            Image.new("RGB",(40,60),"red").save(path)
            for text in ("Ví","Ví","Điện thoại"):
                self.assertTrue(vision_qa.inspect_scene_image(path,{"narration":text},render_mode="integrated_ai",cache_dir=Path(d))["passed"])
            self.assertEqual(model.call_count,2)
            # In sprite_overlay mode, changing only narration reuses the empty-background cache; changing location misses.
            self.assertTrue(vision_qa.inspect_scene_image(path,{"narration":"Ví","location_key":"cafe"},render_mode="sprite_overlay",cache_dir=Path(d))["passed"])
            self.assertTrue(vision_qa.inspect_scene_image(path,{"narration":"Khác","location_key":"cafe"},render_mode="sprite_overlay",cache_dir=Path(d))["passed"])
            self.assertEqual(model.call_count,3)
            self.assertTrue(vision_qa.inspect_scene_image(path,{"narration":"Khác","location_key":"office"},render_mode="sprite_overlay",cache_dir=Path(d))["passed"])
            self.assertEqual(model.call_count,4)
            Image.new("RGB",(40,60),"blue").save(path)
            vision_qa.inspect_scene_image(path,{"narration":"Ví"},render_mode="integrated_ai",cache_dir=Path(d))
            self.assertEqual(model.call_count,5)

    def test_director(self):
        style = profile({"shots":[{"start":0,"end":1.5,"camera":"wide"},{"start":1.5,"end":3,"camera":"reaction"}]})
        p = stage_project("Nam bước vào quán cà phê. Nam mở ví trống. Anh quét mã QR. Anh bật cười.")
        direct(p,style)
        scenes = p["scenes"]
        clips,_,_,timeline = plan_stage(scenes,[2]*4)
        validate_plan(clips,timeline)
        self.assertEqual(len(clips),8)
        self.assertGreaterEqual(len(set(c["camera"] for c in clips)),5)
        self.assertEqual(clips[0]["camera"],14)
        self.assertEqual(clips[1]["camera"],3)
        self.assertEqual(preview_cameras(scenes[0]["stage3d"],"Nam bước vào quán cà phê vào sáng sớm"),[14,3])
        before = list(shot_segments({"clips":clips,"voice":[]},"rev"))
        scenes[0]["stage3d"]["shot_cameras"]={"1":5}
        new = plan_stage(scenes,[2]*4)[0]
        after = list(shot_segments({"clips":new,"voice":[]},"rev"))
        self.assertEqual([i for i,(a,b) in enumerate(zip(before,after)) if a!=b],[1])
        with self.assertRaises(ValueError):
            validate_scene({**scenes[0]["stage3d"],"shot_cameras":{"1":6}})

    def test_tune_requires_relevant_data(self):
        style = {"shot_sec":1.5,"reaction":False,"wide":True}
        report = {"features":{"director_ref":"a"},"metrics":{"views":150},"hook_drop_3s":24}
        self.assertEqual(tune(style,[report]*2,"a"),style)
        self.assertEqual(tune(style,[report]*3,"b"),style)
        self.assertEqual(tune(style,[report]*3,"a")["shot_sec"],1.35)
        self.assertEqual(tune(style,[{**report,"estimated":True}]*3,"a"),style)

    def test_motion(self):
        import numpy as np
        frames = np.random.default_rng(42).integers(0,255,(1,100,100),dtype="uint8")
        results = motion_detail(np.vstack([frames,np.roll(frames,2,axis=2)]))
        if results:
            self.assertAlmostEqual(results["shift_px"][0],2,delta=.25)
            self.assertLess(results["local_px"],1)

    def test_repair_and_receipt(self):
        project = stage_project("Anh lấy ví để cất hóa đơn. Anh bật cười.")
        direct(project, {"shot_sec":1.5,"wide":True,"reaction":True})
        first,last = [scene["stage3d"] for scene in project["scenes"]]
        self.assertEqual(first["actions"][0]["label"],"Hóa đơn")
        self.assertEqual(last["camera"],5)
        clips = [dict(first) for _ in range(3)]
        repair_cameras(clips)
        self.assertNotEqual(clips[1]["camera"],clips[2]["camera"])
        clips[2].update(camera=clips[1]["camera"],manual_camera=True)
        repair_cameras(clips)
        self.assertEqual(clips[1]["camera"],clips[2]["camera"])
