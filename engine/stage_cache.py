"""Reuse unchanged ranges of a silent Remotion render, including across cuts."""
import json
import subprocess
from pathlib import Path

from phase2_common import atomic_json, digest, safe_replace_file
from render_short import get_duration, media_signature


def segments(data, timeline, revision):
    clips = iter(data["clips"])
    for scene in timeline["scenes"]:
        start = scene["start_frame"] - 5
        end = scene["end_frame"] - 5
        group = []
        remaining = end-start
        while remaining:
            clip = next(clips)
            group.append(clip)
            remaining -= clip["frames"]
            if remaining < 0:
                raise ValueError("Góc máy vượt ranh giới cảnh.")
        # Blink and head movement depend on absolute frame number.
        sound = data["voice"][start:end] if any(a.get("voice") for a in group[0]["acting"]) else []
        yield start, end, digest([revision, start, group, sound])


def valid(path, key, duration, probe):
    try:
        record = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
        return (record["key"] == key and record["sha256"] == media_signature(path)
                and abs(get_duration(probe, path) - duration) < 1/30)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
        return False


def store(path, key):
    atomic_json(path.with_suffix(".json"), {"key":key,"sha256":media_signature(path)})


def build_picture(work, data, timeline, revision, ffmpeg, probe, render, force=False):
    parts = list(segments(data, timeline, revision))
    output = work / "stage.mp4"
    full = digest(parts)
    frames = timeline["total_frames"]-5
    if not force and valid(output, full, frames/30, probe):
        return output, len(parts)
    files = [work / ("stage-"+key+".mp4") for _,_,key in parts]
    cached = [not force and valid(path,key,(b-a)/30,probe) for path,(a,b,key) in zip(files,parts)]
    if not any(cached):
        temp = work / "stage.pending.mp4"
        render(temp, 0, frames)
        safe_replace_file(temp, output)
        # Extract frame-exact independent segments for later edits.
        for path,(a,b,key) in zip(files,parts):
            subprocess.run([ffmpeg,"-v","error","-y","-ss",str(a/30),"-i",str(output),
                            "-frames:v",str(b-a),"-an","-c:v","libx264","-crf","12",
                            "-preset","veryfast",str(path)],check=True)
            store(path,key)
    else:
        for hit,path,(a,b,key) in zip(cached,files,parts):
            if not hit:
                temp = path.with_suffix(".pending.mp4")
                render(temp,a,b)
                safe_replace_file(temp,path)
                store(path,key)
        # Normalize timestamps before joining independently encoded pictures.
        temp = work / "stage.pending.mp4"
        inputs = [value for path in files for value in ("-i",str(path))]
        subprocess.run([ffmpeg,"-v","error","-y",*inputs,"-filter_complex",
                        f"concat=n={len(files)}:v=1:a=0","-c:v","libx264","-crf","14",
                        "-preset","veryfast",str(temp)],check=True)
        safe_replace_file(temp,output)
    if abs(get_duration(probe, output)-frames/30) >= 1/30:
        raise ValueError("Cache hình 3D sai thời lượng.")
    store(output,full)
    return output,sum(cached)
