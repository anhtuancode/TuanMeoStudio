import sys,tempfile,unittest,subprocess,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from duration_matcher import match_video
from render_short import find_binary
class DurationTests(unittest.TestCase):
    def test_all_branches(self):
        ffmpeg,ffprobe=find_binary("ffmpeg"),find_binary("ffprobe")
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            for source_duration,expected in ((6,1),(4.5,.9),(3,.85)):
                source=folder/"source.mp4"; output=folder/"out.mp4"
                subprocess.run([ffmpeg,"-v","error","-y","-f","lavfi","-i","testsrc2=s=160x288:r=30","-t",str(source_duration),"-c:v","libx264",str(source)],check=True)
                plan=match_video(ffmpeg,ffprobe,source,output,150,160,288,30)
                self.assertAlmostEqual(plan["speed"],expected,places=2)
                data=json.loads(subprocess.check_output([ffprobe,"-v","error","-show_streams","-of","json",str(output)]))
                self.assertEqual(int(data["streams"][0]["nb_frames"]),150)
                self.assertEqual(len(data["streams"]),1)
                self.assertEqual(plan["framing"],"full_bleed")

    def test_landscape_clip_uses_blur_backdrop_without_black_bars(self):
        ffmpeg, ffprobe = find_binary("ffmpeg"), find_binary("ffprobe")
        from quality_check import assess
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            src = folder / "wide_16x9.mp4"
            out_v = folder / "out_9x16.mp4"
            out_mux = folder / "out_mux.mp4"
            report = folder / "qa.json"
            subprocess.run(
                [ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30", "-t", "1.0", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src)],
                check=True,
            )
            plan = match_video(ffmpeg, ffprobe, src, out_v, 30, 1080, 1920, 30)
            self.assertEqual(plan["framing"], "landscape_blur_backdrop")
            data = json.loads(subprocess.check_output([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,nb_frames", "-of", "json", str(out_v)]))
            st = data["streams"][0]
            self.assertEqual((st["width"], st["height"], st["r_frame_rate"], int(st["nb_frames"])), (1080, 1920, "30/1", 30))
            # Mux silent AAC track and verify quality_check passes without pillarbox/letterbox error
            subprocess.run(
                [ffmpeg, "-v", "error", "-y", "-i", str(out_v), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest", "-c:v", "copy", "-c:a", "aac", str(out_mux)],
                check=True,
            )
            qa = assess(out_mux, {"total_frames": 30, "scenes": [{"id": "scene_01", "start_frame": 0, "end_frame": 30, "narration": ""}]}, report)
            issue_types = [i["type"] for i in qa["issues"]]
            self.assertNotIn("pillarbox_or_letterbox_detected", issue_types)
