import sys, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from camera_motion import camera_filter,encode
class CameraTests(unittest.TestCase):
    def test_motion(self):
        for mode in ("zoom_in","zoom_out","pan_left","pan_right","shake","static"):
            self.assertIn("clip(",camera_filter(1080,1920,30,100,mode))
    def test_encoder_fallback(self):
        with patch("camera_motion.nvenc_available",return_value=True),patch("render_short.run_cmd",side_effect=[RuntimeError("unsupported"),None]) as run:
            encode("ffmpeg",[],Path("output"))
            self.assertIn("libx264",run.call_args.args[0])
