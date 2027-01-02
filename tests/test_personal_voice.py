import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import soundfile as sf
from api import paths
from api.routes import voice
import personal_voice as pv
import voice_director as vd


class PersonalVoiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bank = Path(tmp.name)
        patcher = patch.object(pv, "BANK", self.bank)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_reference_and_revision(self):
        self.assertNotIn(pv.NAME, voice.catalog()["voices"])
        clip = self.bank / "clip.wav"
        sf.write(clip,np.sin(np.arange(240000)*.03)*.2,24000)
        with patch("render_short._get_vieneu_tts") as model:
            model.return_value.encode_reference.return_value = (np.ones(192),np.ones((60,16)))
            pv.enroll(clip,"Kể chuyện")
            self.assertIn(pv.NAME,voice.catalog()["voices"])
            self.assertEqual(pv.reference("Buồn")["speaker_emb"].shape,(192,))
            revision = pv.revision()
            pv.enroll(clip,"Bí ẩn")
            self.assertNotEqual(revision,pv.revision())
            with self.assertRaises(ValueError):
                pv.enroll(clip,"../bad")

    def test_context_and_manual_override(self):
        p = vd.Profile(voice=pv.NAME,style="Điện ảnh")
        rows = vd.plan("Tin dữ được giữ kín. Cả đoàn chiến thuyền tiến vào.",p)
        self.assertEqual([r["emotion"] for r in rows],["Bí ẩn","Cao trào"])
        p.edits[":0"] = vd.Direction(emotion="Buồn",speed=80,pause=500)
        row = vd.plan("Tin dữ được giữ kín.",p)[0]
        self.assertEqual((row["emotion"],row["speed"],row["pause"]),("Buồn",80,500))
        self.assertEqual(vd.plan("Tin dữ được giữ kín.",vd.Profile())[0]["emotion"],"Buồn")

    def test_audit_and_spelling(self):
        with patch.object(pv,"transcribe",return_value="Nguyễn Trãi năm 1441"),patch.object(pv,"similarity",return_value=.88):
            data = pv.audit(np.zeros(100),44100,"Nguyễn Trãi năm 1442")
            self.assertEqual(data["review"],["1442"])

    def test_missing_reference(self):
        with self.assertRaises(ValueError):
            pv.reference("Kể chuyện")

