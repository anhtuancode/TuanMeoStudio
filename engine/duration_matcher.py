"""Fit source video to an exact frame count without looping."""
import json
import math
import subprocess
import tempfile
from pathlib import Path
from camera_motion import encode, render_image


def match_plan(source, target, fps):
    ratio = source / target
    speed = 1 if ratio > 1.10 else max(.85, ratio)
    main = min(round(target*fps), max(1, round(source/speed*fps)))
    return {"speed": speed, "main_frames": main, "extension_frames": max(0,round(target*fps)-main)}


def _probe_video_stream(ffprobe, source):
    probe = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,duration",
            "-of",
            "json",
            str(source),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(probe.stdout or "{}")
    stream = (data.get("streams") or [{}])[0]
    src_w = int(stream.get("width") or 0)
    src_h = int(stream.get("height") or 0)
    raw_dur = stream.get("duration")
    duration = float(raw_dur) if raw_dur not in (None, "", "N/A") else float("nan")
    return src_w, src_h, duration


def match_video(
    ffmpeg,
    ffprobe,
    source,
    output,
    frames,
    width=1080,
    height=1920,
    fps=30,
    warning_seconds=2.5,
    phase="tension",
    trim_start: float = 0.0,
    trim_end: float | None = None,
):
    from render_short import get_duration, run_cmd, write_json
    try:
        src_w, src_h, raw_duration = _probe_video_stream(ffprobe, source)
        if not math.isfinite(raw_duration) or raw_duration <= 0:
            raise ValueError("Invalid video stream duration")
    except (ValueError, KeyError, json.JSONDecodeError):
        src_w, src_h = 0, 0
        raw_duration = get_duration(ffprobe, source)

    t_start = max(0.0, min(max(0.0, raw_duration - 0.25), float(trim_start or 0.0)))
    if trim_end is not None and math.isfinite(float(trim_end)) and float(trim_end) > t_start + 0.25:
        t_end = min(raw_duration, float(trim_end))
    else:
        t_end = raw_duration
    duration = max(0.25, t_end - t_start)
    has_trim = t_start > 0.02 or (trim_end is not None and t_end < raw_duration - 0.05)

    plan = match_plan(duration, frames / fps, fps)
    extension = plan["extension_frames"]
    plan["warning"] = extension / fps > warning_seconds
    is_landscape = src_w > 0 and src_h > 0 and (src_w / src_h) > 1.25
    plan["framing"] = "landscape_blur_backdrop" if is_landscape else "full_bleed"
    if has_trim:
        plan["trim_start"] = round(t_start, 3)
        plan["trim_end"] = round(t_end, 3)

    in_args = []
    if t_start > 0.02:
        in_args.extend(["-ss", f"{t_start:.3f}"])
    in_args.extend(["-i", str(source)])
    if trim_end is not None and t_end < raw_duration - 0.05:
        in_args.extend(["-t", f"{duration:.3f}"])

    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        folder = Path(directory)
        main = folder / "main.mp4" if extension else output
        grade = ",colorbalance=rs=0.25:gs=-0.12:bs=-0.15" if phase == "hook_horror" else ""
        if phase == "flashback":
            grade = ",colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131"
        if is_landscape:
            fc = (
                f"[0:v]setpts=PTS/{plan['speed']},fps={fps},split=2[bg0][fg0];"
                f"[bg0]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height}:(iw-{width})/2:(ih-{height})/2,"
                f"boxblur=26:4,eq=brightness=-0.10:saturation=1.15[bg];"
                f"[fg0]scale={width}:-2:force_original_aspect_ratio=decrease[fg];"
                f"[bg][fg]overlay=(W-w)/2:max(120\\,(H-h)/2-120),setsar=1{grade},"
                f"tpad=stop_mode=clone:stop_duration=1,format=yuv420p[vout]"
            )
            encode(ffmpeg, [*in_args, "-filter_complex", fc, "-map", "[vout]", "-frames:v", str(plan["main_frames"]), "-an"], main)
        else:
            # 107% center-crop + targeted bottom-right delogo removes Flow/Gemini sparkle watermark on portrait clips.
            zoom_w = int(math.ceil(width * 1.07 / 2) * 2)
            zoom_h = int(math.ceil(height * 1.07 / 2) * 2)
            delogo_f = ",delogo=x=870:y=1740:w=115:h=115" if (width == 1080 and height == 1920) else ""
            vf = (
                f"setpts=PTS/{plan['speed']},"
                f"scale={zoom_w}:{zoom_h}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height}:(iw-{width})/2:(ih-{height})/2{delogo_f},"
                f"fps={fps},setsar=1{grade},tpad=stop_mode=clone:stop_duration=1,format=yuv420p"
            )
            encode(ffmpeg, [*in_args, "-vf", vf, "-frames:v", str(plan["main_frames"]), "-an"], main)
        if extension:
            last = folder / "last.png"
            run_cmd([ffmpeg, "-y", "-i", str(main), "-vf", f"select=eq(n\\,{plan['main_frames']-1})",
                     "-frames:v", "1", "-threads", "1", str(last)], "extract last frame")
            tail = folder / "tail.mp4"
            render_image(ffmpeg, last, tail, extension, "tail_zoom", "tension", width, height, fps)
            encode(ffmpeg, ["-i", str(main), "-i", str(tail), "-filter_complex",
                           "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]",
                           "-frames:v", str(frames), "-an"], output)
    write_json(output.with_suffix(".duration.json"), plan)
    return plan
