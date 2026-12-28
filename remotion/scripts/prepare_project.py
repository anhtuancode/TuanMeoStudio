"""
Prepare Edge TTS voiceover, word-level timestamps, and audio assets for Remotion.
Reads ../tests/fixtures/project.json (or path passed as argv[1]) and writes:
  - remotion/public/audio/voiceover.mp3
  - remotion/public/audio/bgm/<track>
  - remotion/public/audio/sfx/<track>
  - remotion/src/generated/timeline.json
"""

import json
import shutil
import sys
from pathlib import Path


REMOTION_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = REMOTION_DIR.parent
PUBLIC_AUDIO = REMOTION_DIR / "public" / "audio"
GENERATED_DIR = REMOTION_DIR / "src" / "generated"


sys.path.insert(0, str(ROOT_DIR / "engine"))
from render_short import concatenate_voice, find_binary, get_duration, prepare_scene_voice


def copy_audio_assets(project: dict) -> None:
    bgm_src_dir = ROOT_DIR / "assets" / "audio" / "bgm"
    sfx_src_dir = ROOT_DIR / "assets" / "audio" / "sfx"
    bgm_dst_dir = PUBLIC_AUDIO / "bgm"
    sfx_dst_dir = PUBLIC_AUDIO / "sfx"
    bgm_dst_dir.mkdir(parents=True, exist_ok=True)
    sfx_dst_dir.mkdir(parents=True, exist_ok=True)

    for seg in project.get("audio", {}).get("bgmSegments", []):
        track = seg.get("track", "")
        if track:
            src = bgm_src_dir / track
            if src.exists():
                shutil.copy2(src, bgm_dst_dir / track)

    for ev in project.get("audio", {}).get("sfxEvents", []):
        sfx_file = ev.get("file", "")
        if sfx_file:
            src = sfx_src_dir / sfx_file
            if src.exists():
                shutil.copy2(src, sfx_dst_dir / sfx_file)


def main() -> None:
    project_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else (ROOT_DIR / "tests" / "fixtures" / "project.json")
    if not project_path.exists():
        raise FileNotFoundError(f"project.json not found at {project_path}")

    with open(project_path, "r", encoding="utf-8") as f:
        project = json.load(f)

    ffmpeg_bin = find_binary("ffmpeg")
    ffprobe_bin = find_binary("ffprobe")
    work_dir = project_path.parent / ".build_tmp" / "remotion_voice"

    PUBLIC_AUDIO.mkdir(parents=True, exist_ok=True)
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    copy_audio_assets(project)

    meta = project.get("meta", {})
    voice = meta.get("voice", "en-US-AndrewNeural")
    rate = meta.get("voiceRate", "+15%")
    fps = int(meta.get("fps", 30))

    scenes_out = []
    concat_files: list[Path] = []
    current_start_sec = 0.0

    for idx, scene in enumerate(project.get("scenes", [])):
        narration = scene.get("narration", "").strip()
        trimmed_mp3, words = prepare_scene_voice(scene, idx, work_dir, ffmpeg_bin, voice, rate)
        actual_dur = get_duration(ffprobe_bin, trimmed_mp3)
        concat_files.append(trimmed_mp3)

        if narration and not words:
            raw_tokens = narration.split()
            total_chars = max(1, sum(len(t) for t in raw_tokens))
            cursor = 0.05
            usable_dur = max(0.2, actual_dur - 0.1)
            for tok in raw_tokens:
                tok_dur = usable_dur * (len(tok) / total_chars)
                words.append(
                    {
                        "text": tok,
                        "startSec": round(cursor, 3),
                        "endSec": round(cursor + tok_dur, 3),
                    }
                )
                cursor += tok_dur

        # Offset word timestamps to global timeline
        global_words = [
            {
                "text": w["text"],
                "startSec": round(current_start_sec + min(w["startSec"], actual_dur), 3),
                "endSec": round(current_start_sec + min(w["endSec"], actual_dur), 3),
            }
            for w in words
        ]

        start_frame = round(current_start_sec * fps)
        duration_frames = max(1, round((current_start_sec + actual_dur) * fps) - start_frame)

        scene_copy = dict(scene)
        scene_copy["startSec"] = round(current_start_sec, 3)
        scene_copy["durationSec"] = round(actual_dur, 3)
        scene_copy["startFrame"] = start_frame
        scene_copy["durationFrames"] = duration_frames
        scene_copy["words"] = global_words
        scenes_out.append(scene_copy)

        current_start_sec += actual_dur

    # Concatenate all scene voiceovers into remotion/public/audio/voiceover.mp3
    voiceover_out = PUBLIC_AUDIO / "voiceover.mp3"
    concatenate_voice(ffmpeg_bin, concat_files, work_dir, voiceover_out, any(scene.get("narration", "").strip() for scene in project["scenes"]))

    total_frames = max(1, round(current_start_sec * fps))
    timeline = {
        "meta": {
            "title": meta.get("title", "Roblox Story"),
            "language": meta.get("language", "en"),
            "voice": voice,
            "fps": fps,
            "width": int(meta.get("width", 1080)),
            "height": int(meta.get("height", 1920)),
            "subtitleStyle": meta.get("subtitleStyle", "phrase"),
            "totalDurationSec": round(current_start_sec, 3),
            "totalFrames": total_frames,
        },
        "audio": project.get("audio", {}),
        "characters": project.get("characters", {}),
        "scenes": scenes_out,
    }

    timeline_path = GENERATED_DIR / "timeline.json"
    with open(timeline_path, "w", encoding="utf-8") as f:
        json.dump(timeline, f, indent=2, ensure_ascii=False)

    print(f"Prepared timeline: {len(scenes_out)} scenes, {current_start_sec:.2f}s ({total_frames} frames)")


if __name__ == "__main__":
    main()
