import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))


def draw_views(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for index, color in enumerate(("#164759", "#a5452c", "#345b39")):
        image = Image.new("RGB", (360, 640), color)
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((30, 68, 330, 415), 24, "#fde4b3", "#502e28", 8)
        draw.rectangle((44, 90, 316, 235), "#7ccada")
        draw.polygon([(44, 235), (134, 127), (233, 235)], "#557c75")
        draw.rectangle((44, 235, 316, 380), "#b44b35")
        if index != 1:
            draw.ellipse((120, 185, 240, 305), "#fffcf0", "#242733", 5)
            draw.rounded_rectangle((135, 304, 225, 400), 22, "#fa761c", "#242733", 5)
            for x in (158, 202):
                draw.ellipse((x-5, 227, x+5, 241), "#242733")
            draw.arc((164, 247, 196, 270), 5, 175, "#242733", 4)
        x, y, size = (180, 366, 36) if index != 1 else (180, 292, 102)
        draw.ellipse((x+size-12, y-12, x+size+24, y+24), "#fff", "#242733", 5)
        draw.rounded_rectangle((x-size, y-size, x+size, y+size), 20, "#fff", "#242733", 5)
        draw.ellipse((x-size, y-size, x+size, y-size+22), "#64351c", "#242733", 4)
        if index == 2:
            draw.rectangle((0, 0, 62, 640), "#4d2924")
            draw.rectangle((298, 0, 360, 640), "#4d2924")
            draw.rectangle((0, 409, 360, 460), "#4d2924")
        image.save(folder / f"view_{index}.png")


class MultiShotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "scenes"
        draw_views(self.folder)
        self.shots = [{"id": f"s{i}", "image": f"view_{i}.png"} for i in range(3)]

    def test_vehicle_and_transfer(self):
        from stage_2d import vehicle, owner_at, effects, travel
        scene = {"vehicle":{"speed":.2,"color":"#d45c32","mode":"tracking"},
                 "transfer":{"from":"host","to":"friend","time":1.5},"effect":"steam"}
        self.assertEqual(travel({"door": 2, "speed": .2}, 360, 2.5), 0)
        self.assertGreater(travel({"door": 2, "speed": .2}, 360, 3), 0)
        self.assertEqual(owner_at(scene,1.49),"host")
        self.assertEqual(owner_at(scene,1.5),"friend")
        image = Image.new("RGB",(360,640),"white")
        a = vehicle(image,scene,0)
        b = vehicle(image,scene,.6)
        self.assertTrue(a[1].tobytes() != b[1].tobytes())
        self.assertEqual(a[2],b[2])
        image = Image.new("RGB",(360,640),"navy")
        effects(image,scene,1.5)
        self.assertTrue(image.tobytes() != Image.new("RGB",image.size,"navy").tobytes())

    def test_actions(self):
        from stage_2d import action_state, elbow, validate_tracks
        from math import dist
        tracks = [{"actor":"host","action":"walk","start":0,"end":1},
                  {"actor":"host","action":"sit_down","start":1,"end":2},
                  {"actor":"host","action":"drink","start":2,"end":4}]
        validate_tracks(tracks)
        self.assertEqual(action_state(tracks, "host", 2.9)["action"], "drink")
        self.assertTrue(action_state(tracks, "host", 2.9)["seated"])
        self.assertEqual(action_state(tracks, "host", 4)["action"], "idle")
        self.assertEqual(action_state(tracks, "host", 1)["action"], "sit_down")
        with self.assertRaises(ValueError):
            validate_tracks(tracks + [{"actor":"host","action":"run","start":1,"end":1.5}])
        for name in ("walk","run","jump","sit_down","stand_up","drink","use_phone","grab","release","point","shock","idle","stop"):
            track = {"actor":"host","action":name,"start":0,"end":1}
            validate_tracks([track])
            self.assertEqual(action_state([track], "host", .5)["action"], name)
        from stage_2d import cup_in_hand
        transfer = [{"actor":"host","action":"grab","start":0,"end":1},
                    {"actor":"host","action":"drink","start":1,"end":2},
                    {"actor":"host","action":"release","start":2,"end":3}]
        self.assertEqual([cup_in_hand(transfer, "host", t) for t in (0,.5,1.4,2.2,3)], [False,True,True,True,False])
        joint = elbow((0,0),(6,0),5)
        self.assertAlmostEqual(dist(joint,(0,0)),5)
        self.assertAlmostEqual(dist(joint,(6,0)),5)

    def test_held_prop_across_cuts(self):
        from stage_2d import action_state, shot_action_signature
        tracks = [{"actor": "host", "action": "grab", "start": 0, "end": 1},
                  {"actor": "host", "action": "idle", "start": 1, "end": 2},
                  {"actor": "host", "action": "release", "start": 2, "end": 3}]
        phone = [{**tracks[0], "prop": "phone"}, *tracks[1:]]
        self.assertEqual(action_state(phone, "host", 1.5)["prop"], "phone")
        self.assertNotEqual(shot_action_signature(tracks, 1, 2), shot_action_signature(phone, 1, 2))
        self.assertNotEqual(shot_action_signature(tracks, 2, 3), shot_action_signature(phone, 2, 3))
        self.assertEqual(shot_action_signature(tracks, 3, 4), shot_action_signature(phone, 3, 4))
        self.assertNotEqual(shot_action_signature(tracks, 3, 4, True), shot_action_signature(phone, 3, 4, True))
        from stage_2d import table_prop
        self.assertEqual(table_prop(phone, 3.5), "phone")

    def test_direct_action_from_speech(self):
        from shots import plan_actions
        scene = {"stickman_overlay": [{"character_id": "host"}],
                 "shots": [{"layered": True, "anchors": {"cup": [.6, .6]}}]}
        timing = {"duration_ms": 5000, "speech_words": [
            {"text": word, "startSec": i * .6} for i, word in enumerate("Cầm ly rồi uống và đặt xuống".split())]}
        plan_actions(scene, timing)
        self.assertEqual([t["action"] for t in scene["action_tracks"]], ["grab", "drink", "release"])
        scene.pop("action_tracks")
        scene["shots"][0]["locked"] = True
        plan_actions(scene, timing)
        self.assertNotIn("action_tracks", scene)

    def test_prepared_shots_in_auto_pipeline(self):
        from image_engine import process_project
        from shots import local_project
        project = local_project("Quầy", ["Một ly."])
        project["pipeline"].pop("local_2d")
        project["scenes"][0]["shots"] = self.shots
        path = self.root / "project.json"
        path.write_text(json.dumps(project), encoding="utf8")
        with patch("image_engine.select_provider") as provider:
            process_project(path, provider="auto", vision_qa=True)
            provider.return_value.generate.assert_not_called()

    def test_environment(self):
        from stage_2d import layers, anchor
        scene = {"anchors":{"seat":[.4,.6],"table":[.62,.64]}, "window":[.2,.1,.8,.3],
                 "mask":[.25,.68,.75,.8]}
        for w,h in [(360,640),(640,360)]:
            bg = Image.new("RGB",(w,h),"white")
            back, front = layers(bg, scene, 0)
            self.assertEqual(anchor(scene, "seat", w, h), (round(w*.4),round(h*.6)))
            self.assertEqual(front.getpixel((w//2,round(h*.71)))[3],255)
            self.assertEqual(front.getpixel((w//2,round(h*.5)))[3],0)
            self.assertTrue(back.tobytes() != layers(bg, scene, .5)[0].tobytes())
            self.assertEqual(back.getpixel((0,0)), (255,255,255))
        from shots import validate_shots
        with self.assertRaises(ValueError):
            validate_shots([{**self.shots[0], "mask":[0,0,2,1]}])

    def test_direction(self):
        from shots import direct_shots
        views = [{"id":v,"view_id":v} for v in ("wide","front","detail","side","window")]
        for text, expected in [
            ("Tôi nâng tách trà rồi giật mình vì nóng", ["wide","detail","front"]),
            ("Anh chạy qua phố rồi dừng ở cửa", ["wide","side","window"]),
            ("Bạn hỏi tôi vì sao rồi tôi mỉm cười", ["wide","front","side"]),
            ("Chào!", ["wide"]),
        ]:
            plan = direct_shots({"narration":text}, views)
            self.assertEqual([s["view_id"] for s in plan], expected)
        locked = [{**views[0], "locked":True}, views[1]]
        self.assertEqual(direct_shots({"narration":"Chào!"}, locked)[0], locked[0])
        self.assertEqual(direct_shots({"narration":""}, views[:1]), views[:1])

    def test_suggestions(self):
        from shots import suggest_shots
        scene = {"narration":"Tôi ngồi trên tàu uống trà.", "location_id": "train"}
        cards = [{"id": str(i), "location":"train", "view":v, "name":"Toa tàu",
                  "tags":"", "width":360, "height":640, "state":"approved", "uses":i}
                 for i,v in enumerate(["wide","front","detail","front"])]
        self.assertEqual(suggest_shots(scene, []), [])
        self.assertEqual(len(suggest_shots(scene, cards[:1])), 1)
        choices = suggest_shots(scene, cards)
        self.assertEqual([s["asset_id"] for s in choices], ["0","2","1"])
        scene["shots"] = [{**choices[0], "locked": True}, choices[2]]
        again = suggest_shots(scene, cards, refresh=True)
        self.assertEqual(again[0], scene["shots"][0])
        self.assertEqual(again[1]["asset_id"], "3")
        self.assertEqual(suggest_shots(scene, cards), scene["shots"])
        self.assertEqual(suggest_shots({"narration":"Trên đường phố"}, cards), [])
        self.assertEqual(suggest_shots({"narration":"Tôi nâng tách trà"}, cards), [])
        self.assertEqual(suggest_shots(scene, [{**cards[0], "state":"pending"}], refresh=True), scene["shots"])
        self.assertEqual(suggest_shots({"location_id":"train"}, cards, landscape=True), [])

    def test_cut_frames(self):
        from render_short import _sub_image_frames
        timing = {"id": "scene_01", "start_frame": 30, "end_frame": 210,
                  "speech_words": [{"text": text, "startSec": sec, "endSec": sec + .5}
                                   for text, sec in [("nâng", 0), ("tách", 2), ("trà", 2.5), ("nhìn", 4)]]}
        self.shots[1]["cut_before"] = {"phrase": "tách trà"}
        self.shots[2]["cut_before"] = {"phrase": "nhìn"}
        self.assertEqual(_sub_image_frames(timing, 3, 186, self.shots), [60, 60, 66])
        self.shots[1]["cut_before"] = {"phrase": "vắng"}
        self.assertEqual(sum(_sub_image_frames(timing, 3, 180, self.shots)), 180)
        self.assertEqual(timing["missing_shot_phrases"], ["s1"])

    def test_poses(self):
        from stickman_compositor import render_stickman_rgba
        sprites = [render_stickman_rgba({"pose": pose, "prop": "coffee"}, target_height=200)
                   for pose in ("standing", "sitting", "faceplant")]
        self.assertEqual(len({sprite.tobytes() for sprite in sprites}), 3)
        for sprite in sprites:
            x, y, radius = sprite.info["face"]
            self.assertTrue(radius < x < sprite.width - radius and radius < y < sprite.height - radius)
        self.assertGreater(sprites[-1].getbbox()[0], 0)
        self.assertLess(sprites[-1].getbbox()[2], sprites[-1].width)

    def test_sources(self):
        from render_short import scene_media
        scene = {"id": "a", "shots": self.shots, "visual": {"source": "image"}}
        self.assertEqual([p.name for p in scene_media(self.folder, scene, 0)],
                         [item["image"] for item in self.shots])
        (self.folder / "a.mp4").touch()
        scene["visual"]["source"] = "auto"
        self.assertEqual(scene_media(self.folder, scene, 0, check_video=False), [self.folder / "a.mp4"])
        scene["visual"]["source"] = "image"
        for bad in ([self.shots[0]]*2, [{"id":"x", "image":"../bad.png"}],
                    [{"id":"x", "image":"bad.png", "motion":"bad"}]):
            with self.assertRaises(ValueError):
                scene_media(self.folder, {**scene, "shots":bad}, 0)

    def test_blank_background_and_ground_contact(self):
        from image_engine import _blank_background
        from stickman_compositor import render_stickman_rgba
        from stickman_layout import Placement

        white = self.folder / "blank.png"
        Image.new("RGB", (360, 640), "#fcfcfc").save(white)
        self.assertTrue(_blank_background(white))
        self.assertFalse(_blank_background(self.folder / "view_0.png"))
        sprite = render_stickman_rgba({"pose": "lying_down", "character_archetype": "brain_staff"},
                                     target_height=500)
        left, _, right, bottom = sprite.getbbox()
        self.assertTrue(0 < left < right < sprite.width)
        self.assertAlmostEqual(bottom, 470, delta=3)
        self.assertLess(Placement(180, 480, 512, True).top(512, 640) + 512 * .345, 640 * .62)

    def test_preflight_before_render(self):
        from scene_unit_qa import preflight_2d
        from shots import local_project

        project = local_project("QR", ["Mở ví rồi thanh toán."])
        scene = project["scenes"][0]
        scene.update(shots=self.shots, required_props=["wallet"], subtitle_y_ratio=.82)
        self.shots[0].update(props=["wallet"], focus=[.2, .2, .8, .6])
        words = [{"text": w, "startSec": i * .5, "endSec": (i+1)*.5}
                 for i, w in enumerate(scene["narration"].split())]
        timeline = {"fps": 30, "scenes": [{"id": scene["id"], "start_frame": 0, "end_frame": 90,
                     "startSec": 0, "endSec": 3, "speech_words": words, "word_timestamps": words}]}
        paths = [[self.folder / s["image"] for s in self.shots]]
        def check():
            return {issue["code"] for issue in preflight_2d(project, paths, timeline)}
        self.assertEqual(check(), set())
        Image.new("RGB", (360, 640), "white").save(paths[0][0])
        self.assertEqual(check(), {"blank"})
        self.shots[0].update(allow_blank=True, props=[], focus=[.2, .7, .8, .95])
        self.shots[1]["cut_before"] = {"phrase": "không có trong thoại"}
        self.assertEqual(check(), {"props", "caption", "phrase"})

    def test_render_and_resume(self):
        from render_short import render_project, render_single_scene_preview, find_binary
        from shots import local_project
        import subprocess
        data = local_project("Tách trà", ["Tôi nâng tách trà, rồi nhìn qua cửa sổ."])
        data["meta"].update(width=360, height=640)
        scene = data["scenes"][0]
        scene.update(shots=self.shots, voice_file="voice.wav")
        layer = self.folder / "cup.png"
        Image.new("RGBA", (360, 640), "#ff000044").save(layer)
        self.shots[1]["slide"] = {"image": layer.name, "from": [0, .3], "to": [0, 0]}
        path = self.root / "project.json"
        path.write_text(json.dumps(data), encoding="utf8")
        (self.root / "audio").mkdir()
        subprocess.run([find_binary("ffmpeg"), "-v", "error", "-f", "lavfi", "-i",
                        "sine=frequency=420:duration=3.6", str(self.root / "audio/voice.wav")], check=True)
        work = self.root / ".build_tmp/vi"
        output = render_project(path, lang="vi")
        self.assertTrue(output.is_file())
        stats = json.loads((work / "qa_report.json").read_text(encoding="utf8"))["production"]
        self.assertEqual(len(stats["rendered"]), 3)
        self.assertAlmostEqual(sum(stats["seconds"].values()), stats["total_seconds"], delta=.01)
        timeline = json.loads((work / "resolved_timeline.json").read_text(encoding="utf8"))
        self.assertEqual(sum(timeline["scenes"][0]["sub_image_frames"]), timeline["total_frames"])
        preview = render_single_scene_preview(path, "scene_01")
        self.assertTrue(preview.is_file())
        self.assertIn("Dialogue:", (work / "subtitles.ass").read_text(encoding="utf8"))
        self.assertIn("Dialogue:", (work / "preview_scene_01.ass").read_text(encoding="utf8"))
        preview_timing = json.loads((work / "preview/resolved_timeline.json").read_text(encoding="utf8"))
        self.assertEqual(preview_timing["scenes"][0]["sub_image_frames"], timeline["scenes"][0]["sub_image_frames"])
        saved = output.read_bytes()
        self.shots[0]["cut_before"] = {"phrase": "không dùng ở góc đầu"}
        self.shots[1]["cut_before"] = {"phrase": "không có trong thoại"}
        path.write_text(json.dumps(data), encoding="utf8")
        with patch("render_short.build_scene_clip", side_effect=AssertionError):
            check = render_project(path, lang="vi", review_only=True)
            self.assertEqual(json.loads(check.read_text(encoding="utf8"))["issues"][0]["code"], "phrase")
            with self.assertRaisesRegex(ValueError, "cụm lời"):
                render_project(path, lang="vi")
        self.assertEqual(output.read_bytes(), saved)
        self.shots[0].pop("cut_before")
        self.shots[1].pop("cut_before")
        path.write_text(json.dumps(data), encoding="utf8")
        with patch("render_short.build_scene_clip", side_effect=AssertionError):
            review = json.loads(render_project(path, lang="vi", review_only=True).read_text(encoding="utf8"))
            samples = review["scenes"][0]["samples"]
            self.assertEqual(len(samples), 9)
            self.assertEqual(sum("motion" in item for item in samples), 1)
            self.assertTrue(all((work / item["image"]).is_file() for item in samples))
            self.assertEqual(output.read_bytes(), saved)
            self.assertEqual(render_project(path, lang="vi"), output)
        with patch("render_short.build_scene_clip", side_effect=RuntimeError("interrupted")) as mock:
            Image.new("RGB", (360, 640), "green").save(self.folder / "view_1.png")
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                render_project(path, lang="vi")
            self.assertEqual(mock.call_args.args[1].name, "view_1.png")
        self.assertEqual(output.read_bytes(), saved)
        from render_short import build_scene_clip
        with patch("render_short.build_scene_clip", wraps=build_scene_clip) as mock:
            render_project(path, lang="vi")
            self.assertEqual(mock.call_count, 1)
        stats = json.loads((work / "qa_report.json").read_text(encoding="utf8"))["production"]
        self.assertEqual(stats["rendered"], ["scene_01/s1"])
        self.assertEqual(stats["reused"], ["scene_01/s0", "scene_01/s2"])
        with patch("render_short.build_scene_clip", side_effect=RuntimeError("layer changed")) as mock:
            Image.new("RGBA", (360, 640), "#00ff0055").save(layer)
            with self.assertRaisesRegex(RuntimeError, "layer changed"):
                render_project(path, lang="vi")
            self.assertEqual(mock.call_args.args[1].name, "view_1.png")
            self.assertEqual(mock.call_args.args[1].name, "view_1.png")

    def test_local_voice(self):
        import os
        from render_short import prepare_scene_voice, find_binary
        def voice(*args, **kwargs):
            self.assertEqual(os.environ.get("HF_HUB_OFFLINE"), "1")
            raise RuntimeError("missing model")
        with patch("render_short.synthesize_vieneu", side_effect=voice), patch("edge_tts.Communicate", side_effect=AssertionError):
            with self.assertRaisesRegex(RuntimeError, "VieNeu"):
                prepare_scene_voice({"_local_2d": True, "narration": "Xin chào"}, 0, self.root,
                                    find_binary("ffmpeg"), "vieneu:Hải Đăng", "+0%")

    def test_local(self):
        from full_pipeline import run_full_auto
        from image_engine import process_project
        from i2v_engine import process_project as i2v
        from shots import local_project
        data = local_project("Cảnh thử", ["Lời thoại"])
        data["scenes"][0]["shots"] = self.shots
        path = self.root / "project.json"
        path.write_text(json.dumps(data), encoding="utf8")
        with patch("image_engine.select_provider", side_effect=AssertionError),              patch("preflight.preflight_check", side_effect=AssertionError),              patch("seo_generator.generate_seo", side_effect=AssertionError),              patch("socket.socket.connect", side_effect=AssertionError),              patch("render_short.render_project", return_value=self.root / "output.mp4"):
            process_project(path, provider="auto", vision_qa=True)
            with self.assertRaises(ValueError):
                i2v(path, animate_all=True)
            result = run_full_auto(self.root.name, projects_root=self.root.parent)
            self.assertFalse(result["seo_generated"])
