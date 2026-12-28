"""Analyze video samples using local FFmpeg and multimodal Gemini."""
import argparse
import base64
import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path

from phase2_common import ROOT, MOTIONS, STRING, STRINGS, NUMBER, object_schema, gemini_json, safe_name, atomic_json
from render_short import find_binary

STYLE_SCHEMA = object_schema({
    "visual_style": object_schema({"graphics": STRING, "lighting": STRING, "palette": STRINGS, "negative_prompt": STRING}),
    "pacing": object_schema({"scene_count": NUMBER, "average_scene_seconds": NUMBER, "motions": STRINGS}),
    "storytelling": object_schema({"hook": STRING, "structure": STRING, "twist": STRING, "tone": STRING}),
    "audio_subtitle": object_schema({"voiceRate": STRING, "voice": STRING, "subtitle_style": STRING, "highlight_groups": STRINGS}),
})


def run(args):
    return subprocess.run(args, capture_output=True, check=True)


def probe_video(path):
    result = run([find_binary("ffprobe"), "-v", "error", "-select_streams", "v:0",
                  "-show_entries", "stream=width,height,avg_frame_rate:format=duration", "-of", "json", str(path)])
    data = json.loads(result.stdout)
    stream = data["streams"][0]
    duration = float(data["format"]["duration"])
    fps = float(Fraction(stream["avg_frame_rate"]))
    if duration <= 0 or fps <= 0:
        raise ValueError(f"Invalid video timing: {path}")
    detection = run([find_binary("ffmpeg"), "-hide_banner", "-i", str(path), "-an",
                     "-vf", "select=gt(scene\\,0.30),showinfo", "-f", "null", "-"])
    cuts = sorted(set(float(x) for x in re.findall(r"pts_time:([0-9.]+)", detection.stderr.decode(errors="replace"))
                      if 0 < float(x) < duration))
    return {"file": path.name, "width": stream["width"], "height": stream["height"], "fps": fps,
            "duration_seconds": duration, "scene_changes": len(cuts),
            "average_scene_seconds": duration / (len(cuts) + 1), "cut_times": cuts}


def keyframes(path, metadata):
    duration = metadata["duration_seconds"]
    bounds = [0, *metadata["cut_times"], duration]
    points = [(a+b)/2 for a,b in zip(bounds, bounds[1:])]
    if len(points) < 4:
        points = [duration * (i+.5)/4 for i in range(4)]
    if len(points) > 8:
        points = [points[round(i*(len(points)-1)/7)] for i in range(8)]
    for point in points:
        result = run([find_binary("ffmpeg"), "-v", "error", "-ss", str(point), "-i", str(path),
                      "-frames:v", "1", "-vf", "scale=640:640:force_original_aspect_ratio=decrease",
                      "-c:v", "mjpeg", "-f", "image2pipe", "-"])
        if result.stdout:
            yield {"text": f"{path.name} at {point:.2f}s"}
            yield {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(result.stdout).decode()}}


def validate_style(profile):
    for section, schema in STYLE_SCHEMA["properties"].items():
        value = profile.get(section) if isinstance(profile, dict) else None
        if not isinstance(value, dict):
            raise ValueError(f"Invalid style section: {section}")
        for field, spec in schema["properties"].items():
            item = value.get(field)
            kind = spec["type"]
            valid = (isinstance(item, str) and bool(item.strip()) if kind == "string" else
                     isinstance(item, list) and bool(item) and all(isinstance(x, str) and x.strip() for x in item)
                     if kind == "array" else isinstance(item, (int, float)) and not isinstance(item, bool) and item > 0)
            if not valid:
                raise ValueError(f"Invalid style field: {section}.{field}")
    if any(m not in MOTIONS for m in profile["pacing"]["motions"]):
        raise ValueError("Invalid preferred motion")
    if not re.fullmatch(r"[+-]\d+%", profile["audio_subtitle"]["voiceRate"]):
        raise ValueError("Invalid voiceRate")
    return profile


def analyze(source, style_name):
    safe_name(style_name)
    source = Path(source)
    videos = sorted(p for p in source.iterdir() if p.is_file() and p.suffix.lower() in {".mp4", ".mov", ".webm", ".mkv", ".avi"}) if source.is_dir() else [source]
    if not videos or not all(p.is_file() for p in videos):
        raise ValueError("No sample videos found")
    metadata = [probe_video(p) for p in videos]
    parts = [{"text": "Analyze these representative frames and measured video data for a reusable original storytelling style. "
                       "Suggest scene count for 30–55 seconds, hook within 3 seconds, five allowed camera motions "
                       f"{MOTIONS}. Infer storytelling, voice and subtitles as recommendations; audio was not supplied. "
                       + json.dumps(metadata)}]
    for path, info in zip(videos, metadata):
        parts.extend(keyframes(path, info))
    profile = validate_style(gemini_json(parts, STYLE_SCHEMA))
    profile["source_metadata"] = metadata
    target = ROOT / "styles" / f"{style_name}.json"
    atomic_json(target, profile)
    print(f"[DONE] {target}")
    return target


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--style-name", required=True)
    args = parser.parse_args()
    analyze(args.source, args.style_name)


if __name__ == "__main__":
    main()
