import sys,tempfile,unittest,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from quality_check import assess
from render_short import find_binary
class QATests(unittest.TestCase):
    def test_wrong_video_with_correct_format_and_volume(self):
        scene = {"id": "s", "start_frame": 0, "end_frame": 60, "narration": "Đây là lời thoại."}
        timeline = {"fps": 30, "total_frames": 60, "scenes": [scene], "target_lufs": -14}
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "wrong.mp4"
            for source, reason in (("color=white:", "blank_white"), ("testsrc2=", "steady_tone")):
                subprocess.run([find_binary("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i",
                                f"{source}s=160x288:r=30", "-f", "lavfi", "-i",
                                "sine=frequency=420:sample_rate=48000,volume=7dB", "-t", "2",
                                "-c:v", "libx264", "-c:a", "aac", str(video)], check=True)
                report = assess(video, timeline, video.with_suffix(".json"), 160, 288, project={"scenes": [scene]})
                self.assertEqual([i for i in report["issues"] if i["type"] != "stuttering_or_frozen_frames"], [])
                self.assertFalse(report["release_gate"]["passed"])
                self.assertIn("s:" + reason, report["release_gate"]["reasons"])

    def test_oversized_subtitle_reports_time_range(self):
        from render_short import generate_ass_subtitles
        with tempfile.TemporaryDirectory() as d:
            scenes = [{"id": "x", "words": [{"text": "X" * 150, "startSec": 0.2, "endSec": 1.0}], "endSec": 2}]
            self.assertEqual(generate_ass_subtitles(scenes, Path(d) / "demo.ass"), [(0.0, 1.05)])

    def test_black_and_silence(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d); video=folder/"bad.mp4"
            subprocess.run([find_binary("ffmpeg"),"-v","error","-y","-f","lavfi","-i","color=red:s=160x288:r=30:d=1.8",
                            "-f","lavfi","-i","sine=frequency=440:sample_rate=44100:duration=1.8",
                            "-vf","drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(t,0.6,1.0999)'",
                            "-af","volume=0:enable='between(t,0.60,1.18)'","-c:v","libx264","-c:a","aac",str(video)],check=True)
            timeline={"scenes":[{"id":f"scene_{i+1:02d}","start_frame":i*18,"end_frame":(i+1)*18,"narration":"test"} for i in range(3)]}
            timeline["scenes"][0]["narration"] = "Một đoạn lời thoại rất dài trong thời gian ngắn"
            timeline["subtitle_overflow"] = [(1.3, 1.7)]
            report=assess(video,timeline,folder/"qa.json",160,288)
            self.assertIn("integrated_lufs", report["loudness"])
            self.assertIn("true_peak_dbtp", report["loudness"])
            self.assertEqual(report["status"],"failed")
            kinds={i["type"] for i in report["issues"] if i["scene_id"]=="scene_02"}
            self.assertTrue({"black","silence"}<=kinds)
            self.assertIn("fast_narration", [i["type"] for i in report["issues"] if i["scene_id"] == "scene_01"])
            self.assertIn("subtitle_overflow", [i["type"] for i in report["issues"] if i["scene_id"] == "scene_03"])

    def test_intentional_ending_pause_and_comedy_silence_do_not_fail_qa(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            video = folder / "intentional.mp4"
            # 3.0s clip with 0.55s dip at 1.0-1.55 (comedy_silence) and 0.65s tail silence at 2.35-3.0 (pause_after_ms=400)
            subprocess.run(
                [
                    find_binary("ffmpeg"), "-v", "error", "-y",
                    "-f", "lavfi", "-i", "color=blue:s=160x288:r=30:d=3.0",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=3.0",
                    "-af", "volume=0:enable='between(t,1.0,1.55)+between(t,2.35,3.0)'",
                    "-c:v", "libx264", "-c:a", "aac", str(video),
                ],
                check=True,
            )
            tl_ok = {
                "scenes": [
                    {"id": "scene_01", "start_frame": 0, "end_frame": 90, "narration": "Câu thử", "pause_after_ms": 400}
                ],
                "comedy_silence_windows": [[1.0, 1.55]],
            }
            rep_ok = assess(video, tl_ok, folder / "qa_ok.json", 160, 288)
            self.assertEqual([i for i in rep_ok["issues"] if i["type"] != "stuttering_or_frozen_frames"], [], rep_ok)

            # Without comedy_silence_windows declared, the mid-scene 1.0-1.55 silence MUST still fail QA
            tl_bad = {
                "scenes": [
                    {"id": "scene_01", "start_frame": 0, "end_frame": 90, "narration": "Câu thử", "pause_after_ms": 400}
                ],
                "comedy_silence_windows": [],
            }
            rep_bad = assess(video, tl_bad, folder / "qa_bad.json", 160, 288)
            self.assertEqual(rep_bad["status"], "failed", rep_bad)
            self.assertTrue(any(i["type"] == "silence" for i in rep_bad["issues"]))
