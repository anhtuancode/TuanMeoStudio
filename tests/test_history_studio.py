import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from api.paths import StudioPaths
from api.routes import history as route
from fastapi import FastAPI
from fastapi.testclient import TestClient
import history_studio as h


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.text=h.SAMPLE.read_text(encoding="utf8")
        self.scene="# Hồi một\ngarden day host think Q|Đoạn thử hôm nay."
        self.rows=h.plan(self.text)

    def test_phase0_isolated(self):
        from survival import plan_images
        self.assertTrue(callable(plan_images))
        self.assertNotIn("survival",h.__dict__)
        self.assertNotIn("image_engine",h.__dict__)
        self.assertNotIn("i2v_engine",h.__dict__)

    def test_phase1_two_columns_and_sources(self):
        self.assertEqual(len(self.rows),168)
        self.assertEqual(len(set(s["chapter"] for s in self.rows)),10)
        self.assertTrue(all(s["source"] in h.SOURCES for s in self.rows))
        for bad in ["", "no columns", self.scene.replace(" Q|"," XX|"),self.scene.replace("host","missing"),
                    self.scene.replace("think","move=xyz think"), self.scene.replace("think","shot=oops think")]:
            with self.assertRaises(ValueError):
                h.plan(bad)

    def test_phase2_poses_blink_alpha(self):
        for who in h.art.CAST:
            for pose in h.art.POSES:
                p=h.art.puppet(who,pose)
                self.assertIsNotNone(p.getbbox())
                self.assertGreater(p.getpixel((175,242))[3],200)
                self.assertEqual(p.getpixel((0,0))[3],0)
        self.assertNotEqual(h.art.puppet("host","think",True).tobytes(),h.art.puppet("host","think").tobytes())

    def test_phase3_locations(self):
        self.assertEqual(len(h.art.LOCATIONS),24)
        for bg in h.art.LOCATIONS:
            day=h.art.backdrop(bg,"day")
            self.assertEqual(day.size,(1280,720))
            if bg!="paper":
                self.assertNotEqual(day.getpixel((600,410)),h.art.backdrop(bg,"night").getpixel((600,410)))

    def test_phase4_directions(self):
        for i,shot in enumerate(h.SHOTS):
            move=h.MOVES[i%len(h.MOVES)]
            s=h.plan(self.scene.replace("think",f"shot={shot} move={move} think"))[0]
            self.assertEqual(s["shot"],shot)
            self.assertEqual(h.frame(dict(s,duration=6),1,h.art.backdrop("garden","day")).size,(1280,720))

    def test_phase5_prop_and_actions(self):
        text="# Hồi\ncourt day trai guard prop=Tin give Q|Đưa thư.\nroad day guard prop=Tin hold Q|Nhận thư."
        self.assertEqual(h.plan(text)[-1]["held"],{"Tin":"guard"})
        with self.assertRaises(ValueError):
            h.plan(text.replace("road day guard","road day trai"))
        for action in h.art.ACTIONS:
            self.assertTrue(h.art.actor("trai",action,.7,351,-1,"night",1)[0].getbbox())

    def test_phase6_board_reveal(self):
        s=dict(next(r for r in self.rows if r.get("insert")=="map"),duration=6)
        bg=h.art.backdrop("paper","day")
        self.assertNotEqual(h.frame(s,.1,bg).crop((420,200,1150,500)).tobytes(),
                            h.frame(s,2,bg).crop((420,200,1150,500)).tobytes())

    def test_phase7_subtitle_parity(self):
        self.assertEqual(h.clock(3599.9999,True),"01:00:00,000")
        for row in self.rows:
            subs=list(h.chunks(row))
            self.assertEqual(" ".join(x[2] for x in subs),row["narration"])
            self.assertEqual(subs[-1][1],1)
            self.assertTrue(all(a<b for a,b,_ in subs))

    def test_phase8_web(self):
        with tempfile.TemporaryDirectory() as temp:
            app=FastAPI()
            app.state.paths=StudioPaths(Path(temp))
            app.include_router(route.router)
            client=TestClient(app)
            sample=client.get("/api/history/sample").json()
            payload=dict(title=sample["title"],script=sample["script"],sources=sample["sources"])
            for minutes in [20,25,30]:
                reply=client.post("/api/history/plan",json=dict(payload,minutes=minutes)).json()
                self.assertEqual(reply["requests"],0)
                self.assertEqual(reply["cost"],0)
            self.assertEqual(client.post("/api/history/frame?index=999",json=payload).status_code,422)
            self.assertEqual(client.post("/api/history/frame",json=payload).headers["content-type"],"image/jpeg")
            self.assertEqual(client.post("/api/history/render",json=payload).status_code,422)
            self.assertEqual(client.post("/api/history/plan",json=dict(payload,minutes=15)).status_code,422)
            self.assertEqual(client.get("/api/history/bad/status").status_code,404)
            with patch.object(route,"_active",None),patch.object(route.subprocess,"Popen") as proc:
                first=client.post("/api/history/render",json=dict(payload,approved=True))
                self.assertEqual(first.status_code,200)
                proc.return_value.poll.return_value=None
                self.assertEqual(client.post("/api/history/render",json=dict(payload,approved=True)).status_code,409)
                key=first.json()["job"]
                root=Path(temp)/"exports"/"history"/key
                (root/"film").mkdir()
                h.dump(root/"state.json",dict(state="done",folder="film"))
                (root/"film"/"film.mp4").write_bytes(b"123456")
                self.assertEqual(client.get(f"/api/history/{key}/file/film.mp4",headers={"range":"bytes=1-2"}).content,b"23")
                self.assertEqual(client.get(f"/api/history/{key}/file/draft.json").status_code,404)

    def test_phase9_all_scenes(self):
        extra=h.SAMPLE.with_name("le_chi_vien_extra.txt").read_text(encoding="utf8")
        for s in h.plan(self.text+extra):
            self.assertTrue(h.frame(dict(s,duration=6),1.5,h.art.backdrop(s["bg"],s["light"]),1).getbbox())


    def test_profile_catalog(self):
        for i in range(1,26):
            key=f"Người_đưa_thư:{min(20,i)}:{i}"
            self.assertIsNotNone(h.art.puppet(key,"give").getbbox())
        with self.assertRaises(ValueError):
            h.plan(self.scene.replace("host","Sứ_giả:1:20")+"\nroad day Sứ_giả:2:20 walk Q|Cùng một người.")
        with self.assertRaises(ValueError):
            h.plan(self.scene.replace("host","Sứ_giả:21:4"))

    def test_explanatory_cards(self):
        for code in h.history_inserts.TYPES:
            row=h.plan(f"# Chuyện\npaper day insert={code} note=A~B look Q|Ví dụ.")[0]
            self.assertFalse(row["cast"])
            self.assertIsNotNone(h.frame(dict(row,duration=5),2,h.art.backdrop("paper","day")))
        for opt in ["note=A~~B","note=~","note="]:
            with self.assertRaises(ValueError):
                h.plan(f"# Sai\npaper day insert=book {opt} look Q|Nhãn trống.")

    def test_outline_and_annotate(self):
        from history_outline import STYLES,annotate,outline
        for genre in STYLES:
            for minutes in [20,25,30]:
                draft=outline("Lệ Chi Viên","Lê sơ",genre,minutes)
                self.assertEqual(len(draft["parts"]),6)
                self.assertTrue(set(draft["locations"])<=set(h.art.LOCATIONS))
                text="# Chương\nTương truyền có một con thuyền. Sự việc xảy ra vào ban đêm?"
                s=h.plan(annotate(text,genre,"A"))
                self.assertEqual(s[0]["source"],"G")
                self.assertEqual(s[1]["light"],"night")

    def test_local_preview_does_not_synthesize_unused_scenes(self):
        import numpy as np
        import quality_check
        def fake_encode(s,levels,part,encoder):
            part.write_bytes(b"clip")
        def fake_ff(*args,**opts):
            if "cwd" in opts:
                (opts["cwd"]/"pending.mp4").write_bytes(b"video")
        def sound(s,p,rate):
            s.update(duration=10,pause_after_ms=200)
            return np.zeros(441000),[0]*100
        with tempfile.TemporaryDirectory() as temp, patch.object(h,"speak",return_value=[Path("mock.mp3")]) as voice, patch.object(h,"encode",side_effect=fake_encode) as enc, patch.object(h,"sound",side_effect=sound), patch.object(h,"ff",side_effect=fake_ff), patch.object(quality_check,"assess",return_value={"status":"passed"}):
            out=h.produce(temp,self.text,seconds=30)
            self.assertEqual(voice.call_count,3)
            self.assertEqual(enc.call_count,3)
            h.produce(temp,self.text,seconds=30)
            self.assertEqual(enc.call_count,3)
            self.assertTrue((out/"captions.vtt").read_text(encoding="utf8").startswith("WEBVTT"))


    def test_skill_libraries(self):
        from api.routes import library
        from survival_art import PLACES
        app=FastAPI()
        app.include_router(route.router)
        app.include_router(library.router)
        client=TestClient(app)
        for code in PLACES:
            self.assertEqual(client.get("/api/library/assets/survival/background/"+code).status_code,200)
        for kind,codes in [("background",h.art.LOCATIONS),("character",h.art.CAST),
                           ("pose",h.art.POSES),("insert",h.history_inserts.TYPES)]:
            for code in codes:
                self.assertEqual(client.get(f"/api/history/art/{kind}/{code}?light=night").headers["content-type"],"image/png")
        self.assertEqual(client.get("/api/history/art/character/unknown").status_code,404)
        self.assertEqual(client.get("/api/history/art/background/room?light=other").status_code,422)
        self.assertEqual(client.get("/api/library/assets/survival/background/unknown").status_code,404)

    def test_source_error_has_scene(self):
        with self.assertRaisesRegex(ValueError,"Cảnh 1 thiếu nguồn"):
            h.plan(self.scene.replace(" Q|"," G|"),{"Q":"Bình luận"})

