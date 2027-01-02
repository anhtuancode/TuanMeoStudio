"""Render a CafeShort from a prepared Vietnamese media project, entirely offline."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REMOTION = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REMOTION.parent / "engine"))
from phase2_common import safe_replace_file
from render_short import find_binary, render_lock, subtitle_filter, media_signature
from quality_check import assess


def check_plan(plan, timeline):
    shots = plan["shots"]
    if not shots or any(type(s["frames"]) is not int or s["frames"] < 1 for s in shots):
        raise ValueError("Cần số khung dương cho từng góc.")
    if timeline["fps"] != 30 or sum(s["frames"] for s in shots) != timeline["total_frames"]:
        raise ValueError("Thời lượng góc 3D phải khớp lời thoại ở 30 fps.")
    if any(s["action"] == "drink" and s.get("empty") for s in shots):
        raise ValueError("Không thể uống từ ly đã hết.")
    if any(s.get("view") == "shoulder" and s.get("label") for s in shots):
        raise ValueError("Chọn góc thấy bảng giá.")


def render(project_path, props, preview=False):
    project_path, props = project_path.resolve(), props.resolve()
    folder = project_path.parent
    work = folder / ".build_tmp" / "vi"
    with render_lock(folder):
        project = json.loads(project_path.read_text(encoding="utf-8-sig"))
        timeline = json.loads((work / "resolved_timeline.json").read_text(encoding="utf8"))
        plan = json.loads(props.read_text(encoding="utf8"))
        check_plan(plan, timeline)
        original = folder / "output_vi.mp4"
        qa = json.loads((work / "qa_report.json").read_text(encoding="utf8"))
        if qa.get("video_sha256") != media_signature(original):
            raise ValueError("Bản âm thanh nguồn đã thay đổi. Kiểm tra lại video nguồn.")
        cmd = [find_binary("node"), str(REMOTION / "node_modules/@remotion/cli/remotion-cli.js"),
               "render", "src/index.ts", "CafeShort", str(work / "cafe.mp4"),
               f"--props={props}", "--gl=angle", "--muted", "--log=error"]
        if preview:
            cmd.extend(["--scale=.5", "--every-nth-frame=10"])
            cmd[5] = str(work / "cafe_preview.mp4")
            subprocess.run(cmd, cwd=REMOTION, check=True)
            return work / "cafe_preview.mp4"
        start = time.perf_counter()
        subprocess.run(cmd, cwd=REMOTION, check=True)
        picture = work / "cafe.mp4"
        pending = work / "cafe.pending.mp4"
        subtitles = subtitle_filter(work / "subtitles.ass")
        subprocess.run([find_binary("ffmpeg"), "-v", "error", "-y", "-i", str(picture), "-i", str(original),
                        "-vf", subtitles, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset",
                        "veryfast", "-crf", "17", "-c:a", "copy", str(pending)], check=True)
        report = assess(pending, timeline, work / "cafe_qa.json", project=project,
                        reference=(picture, work / "voice_full.mp3", subtitles))
        if report["status"] == "failed":
            raise RuntimeError("Lỗi kỹ thuật. Xem cafe_qa.json.")
        output = folder / "cafe_vi.mp4"
        safe_replace_file(pending, output)
        print("3D", round(time.perf_counter() - start, 2), "s", report.get("release_gate"))
        return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path)
    parser.add_argument("props", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    print(render(args.project, args.props, args.preview))
