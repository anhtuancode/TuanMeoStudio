import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import soundfile as sf
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api import paths
from api.routes import voice
import voice_director as director


class VoiceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name)
        self.profile = director.Profile()

    def test_styles(self):
        lines = ["Trời tối.", "Ai đó?", "Bí mật.", "Tôi tự hỏi.", "Vui vẻ.", "Bật cười.",
                 "Hay thật.", "Lo lắng.", "Chạy mau!", "Qua đời.", "Bản án.", "Bất ngờ."]
        self.assertEqual([r["emotion"] for r in director.plan(" ".join(lines), self.profile)], list(director.STYLES))

    def test_edits_and_cache(self):
        def synth(text, voice, rate, path):
            sf.write(path, np.sin(np.arange(44100)*.04)*.1, 44100)
        with patch.object(director,"synthesize_vieneu",side_effect=synth) as tts:
            text = "Đêm ấy. Tôi tự hỏi."
            rows = director.plan(text,self.profile)
            first = director.render(self.cache, rows, self.profile)
            self.profile.edits["a:1"] = director.Direction(pause=800, speed=100)
            second = director.render(self.cache,director.plan(text,self.profile,"a"),self.profile)
            self.assertEqual(tts.call_count,2)
            self.assertGreater(len(second),len(first))
            self.profile.names["Đêm"] = "Đêm mờ"
            director.render(self.cache,rows,self.profile)
            self.assertEqual(tts.call_count,3)
            self.assertEqual(rows[0]["text"],"Đêm ấy.")
            next(self.cache.glob("*.mp3")).write_bytes(b"corrupt")
            director.render(self.cache,rows,self.profile)
            director.render(self.cache,director.plan("Đêm ấy.",director.Profile()),director.Profile())
            self.assertEqual(tts.call_count,4)

    def test_api(self):
        app = FastAPI()
        app.include_router(voice.router)
        with TestClient(app) as client, patch.object(voice,"render",return_value=np.zeros(44100)):
            body = {"text":"Thử giọng.","profile":{}}
            self.assertEqual(client.post("/api/voice/listen",json=body).content[:4],b"RIFF")
            self.assertEqual(client.post("/api/voice/listen?mp3=true",json=body).headers["content-type"],"audio/mpeg")
            self.assertEqual(client.post("/api/voice/plan",json={**body,"profile":{"voice":"cloud"}}).status_code,422)
            self.assertEqual(client.post("/api/voice/plan",json={**body,"profile":{"edits":{":0":{"speed":0}}}}).status_code,422)

    def test_speaker_and_legacy_paths(self):
        from audio_pipeline import resolve_timeline
        from render_short import find_binary
        def saved(*args, **kwargs):
            path = self.cache/"old.wav"
            sf.write(path,np.ones(44100)*.1,44100)
            return path, []
        data = {"meta":{"preset":"survival","voice_profile":self.profile.model_dump()},
                "stickman_cast":[{"id":"mai","voice":"vieneu:Ngọc Linh"}],
                "scenes":[{"id":"one","narration":"Tôi tự hỏi.","active_speaker_id":"host","chapter":1},
                          {"id":"two","narration":"Em đây.","active_speaker_id":"mai","chapter":1},
                          {"id":"three","narration":"Tôi đi.","active_speaker_id":"host","chapter":1,"voice_profile":None}]}
        with patch("render_short.prepare_scene_voice",side_effect=saved) as legacy, \
             patch.object(director,"render",return_value=np.ones(44100)*.1) as voice:
            timeline, files = resolve_timeline(data,self.cache,find_binary("ffmpeg"),find_binary("ffprobe"))
            self.assertEqual(legacy.call_count,2)
            self.assertEqual(legacy.call_args_list[0].args[4],"vieneu:Ngọc Linh")
            self.assertEqual(voice.call_count,1)
            self.assertEqual(timeline["scenes"][0]["pause_after_ms"],550)
            self.assertEqual([s["narration"] for s in timeline["scenes"]],[s["narration"] for s in data["scenes"]])
            resolve_timeline(data,self.cache,find_binary("ffmpeg"),find_binary("ffprobe"))
            self.assertEqual(voice.call_count,1)

    def test_cue_and_word(self):
        self.profile.edits[":0"] = director.Direction(cue="cười",emphasis="tôi",before=300)
        rows = director.plan("Tôi đi.",self.profile)
        with patch.object(director,"raw",return_value=np.ones(44100,dtype="float32")*.1) as raw:
            result = director.render(self.cache,rows,self.profile)
            self.assertEqual(raw.call_args_list[0].args[1],"[cười] Tôi")
            self.assertEqual(rows[0]["text"],"Tôi đi.")
            self.assertEqual(result[:13230].max(),0)
        with self.assertRaises(ValueError):
            director.spoken("[cười] Sai",{})

