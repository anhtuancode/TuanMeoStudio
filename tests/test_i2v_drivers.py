import sys,tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from i2v_engine import process_project
from i2v_drivers.comfyui import ComfyUIDriver
from render_short import scene_media
class DriversTests(unittest.TestCase):
    def test_web_and_budget(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d); project=folder/"project.json"
            scene={"id":"scene_01","animate":True}
            project.write_text(json.dumps({"scenes":[scene]}))
            process_project(project)
            self.assertIn("scene_01",(folder/"video_prompts.txt").read_text())
            (folder/"scenes/scene_01.png").write_bytes(b"image")
            self.assertEqual(scene_media(folder/"scenes",scene,0),[folder/"scenes/scene_01.png"])
            project.write_text(json.dumps({"scenes":[scene],"pipeline":{"i2v":{"driver":"fal","estimated_cost":1}}}))
            with patch("i2v_engine.FalDriver.submit") as submit:
                with self.assertRaises(ValueError): process_project(project)
                submit.assert_not_called()
    def test_resume_job(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d); project=folder/"project.json"; (folder/"scenes").mkdir()
            (folder/"scenes/scene_01.png").write_bytes(b"image")
            project.write_text(json.dumps({"scenes":[{"id":"scene_01","animate":True}],"pipeline":{"i2v":{"driver":"fal","estimated_cost":1},"budget":{"max_project_cost":2}}}))
            with patch("i2v_engine.FalDriver.submit",return_value={"task_id":"abc"}) as submit,patch("i2v_engine.FalDriver.poll",side_effect=RuntimeError("interrupted")):
                with self.assertRaises(RuntimeError): process_project(project)
                submit.assert_called_once()
            self.assertEqual(json.loads((folder/".build_tmp/state.json").read_text())["i2v"]["scene_01"]["task_id"],"abc")
            with patch("i2v_engine.FalDriver.submit") as submit,patch("i2v_engine.FalDriver.poll",return_value="completed"),patch("i2v_engine.FalDriver.download",side_effect=lambda j,p:p.write_bytes(b"video")),patch("i2v_engine.valid_clip",return_value=True):
                process_project(project)
                submit.assert_not_called()
            config=json.loads(project.read_text())
            config["pipeline"]["i2v"]["driver"]="web_dropin"
            project.write_text(json.dumps(config))
            process_project(project)
            state=json.loads((folder/".build_tmp/state.json").read_text())["i2v"]
            self.assertEqual(state["scene_01"]["actual_cost"],"1")
            config["pipeline"]["i2v"]["driver"]="fal"
            config["pipeline"]["budget"]["max_project_cost"]=1
            project.write_text(json.dumps(config))
            with patch("i2v_engine.FalDriver.submit") as submit:
                with self.assertRaises(ValueError): process_project(project,force=True)
                submit.assert_not_called()

    def test_comfyui_submit_poll_download(self):
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            workflow=folder/"workflow.json"
            workflow.write_text(json.dumps({"1":{"inputs":{"image":""}},"2":{"inputs":{"text":""}}}))
            image=folder/"source.png"; image.write_bytes(b"image")
            config={"workflow":str(workflow),"image_node":"1","prompt_node":"2"}
            adapter=ComfyUIDriver(config)
            response=MagicMock(); response.__enter__.return_value=response
            response.read.return_value=json.dumps({"name":"source.png"})
            with patch("urllib.request.urlopen",return_value=response),patch("i2v_drivers.comfyui.post_json",return_value={"prompt_id":"job"}) as submit:
                job=adapter.submit(image,"motion")
                self.assertEqual(job["prompt_id"],"job")
                self.assertEqual(submit.call_args.args[1]["prompt"]["2"]["inputs"]["text"],"motion")
            with patch.object(adapter,"history",return_value={"outputs":{"3":{"videos":[{"filename":"video.mp4","type":"output"}]}}}),patch("urllib.request.urlretrieve") as download:
                self.assertEqual(adapter.poll(job),"completed")
                adapter.download(job,folder/"output.mp4")
                download.assert_called_once()
