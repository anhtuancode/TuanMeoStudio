"""Local production for the editable 2D-on-3D cafe template."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

from localization import ensure_localizations, output_paths, render_inputs, resolve_localized_project
from phase2_common import atomic_json, digest, safe_replace_file
from quality_check import assess
from render_short import (concatenate_voice, find_binary, get_duration, subtitle_filter,
                          synthesize_vieneu)
from shots import local_project

REMOTION = Path(__file__).resolve().parents[1] / "remotion"
BEATS = ("hook", "react", "walk", "offer", "pay", "receive", "drink", "finish")
FPS = 30


def idea_to_cafe_lines(idea: str, price: int = 30000) -> list[str]:
    """Expand a 1-2 sentence idea (or pass through 8 explicit lines) into 8 cafe beats ($0 local)."""
    unit_k = str(price // 1000)
    total_k = str(price // 500)
    replaced = str(idea or "").replace("{giá}", unit_k).replace("{tổng}", total_k)
    explicit = [ln.strip()[:180] for ln in replaced.splitlines() if ln.strip()]
    if len(explicit) == len(BEATS):
        return explicit

    parts = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"[.!?;:\n]+", replaced)]
    parts = [p for p in parts if p]
    if not parts:
        raise ValueError("Hãy nhập ý tưởng câu chuyện trước khi tạo video 3D.")

    hook = parts[0][:160].rstrip(".,!?")
    follow = parts[1][:160].rstrip(".,!?") if len(parts) > 1 else ""
    lead_subject = hook[:110]
    if len(parts) >= 3:
        lines = [
            f"{hook}.",
            f"{follow}!" if follow else f"Nghe thì tưởng lời, ai ngờ {unit_k} nghìn vẫn bay!",
            parts[2][:180],
            parts[3][:180] if len(parts) > 3 else "Mình chỉ định thử cho biết, nhưng ưu đãi bảo mua hai tặng một.",
            parts[4][:180] if len(parts) > 4 else f"Thế là mình quẹt luôn {total_k} nghìn.",
            parts[5][:180] if len(parts) > 5 else "Rồi ôm về tận ba ly trên tay.",
            parts[6][:180] if len(parts) > 6 else "Uống hết phần đầu, nhìn lại vẫn còn thừa hai phần.",
            parts[7][:180] if len(parts) > 7 else "Ủa, nếu không giảm giá mình có mua nhiều vậy không?",
        ]
    else:
        lines = [
            f"{hook}.",
            f"{follow}!" if follow else f"Chuyện bắt đầu từ đúng {unit_k} nghìn.",
            f"Ban đầu mình chỉ nghĩ về {lead_subject}.",
            "Nhưng ưu đãi bày ngay trước mặt: mua hai tặng một.",
            f"Chưa kịp nghĩ kỹ, mình trả luôn {total_k} nghìn.",
            "Cầm khay ba ly về bàn mà vẫn thấy hời.",
            "Đến khi dùng xong ly đầu tiên, hai ly còn lại cứ nằm đó.",
            "Ủa, mình thật sự cần hết chỗ này, hay chỉ sợ bỏ lỡ?",
        ]
    return [re.sub(r"\s+", " ", line).strip()[:180] for line in lines]


def cafe_project(lines, price):
    if len(lines) != len(BEATS) or any(not line or len(line) > 180 for line in lines):
        raise ValueError("Cần 8 lời thoại, mỗi cảnh từ 1 đến 180 ký tự.")
    project = local_project(lines[0][:100], lines)
    project["engine"] = "remotion"
    project["director_skill"] = "que-cafe-2d-on-3d"
    project["pipeline"].pop("local_2d")
    project["pipeline"]["cafe"] = {"unit_price": price}
    for scene, action in zip(project["scenes"], BEATS):
        scene["cafe_action"] = action
        scene["unit_price"] = price
        scene.pop("stickman_overlay")
    return project


def caption_groups(words):
    groups = []
    for word in words:
        if not groups or len(groups[-1]) == 4 or groups[-1][-1].endswith((".", "?", "!", ",")):
            groups.append([])
        groups[-1].append(word)
    for index in range(1, len(groups)):
        previous, current = groups[index-1], groups[index]
        if len(current) == 1 and len(previous) >= 3 and not previous[-1].endswith((".", "?", "!", ",")):
            current.insert(0, previous.pop())
    return groups


def timecode(frame):
    cs = round(frame * 100 / FPS)
    return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"


def plan(scenes, durations):
    shots, events, captions, timeline = [], [], [], []
    start = 0
    for scene, action, duration in zip(scenes, BEATS, durations, strict=True):
        frames = max(2, round(duration * FPS))
        if action == "offer":
            split = frames // 2
            shots.extend([{"action": action, "frames": split, "camera": 1},
                          {"action": action, "frames": frames - split, "camera": 7}])
        else:
            shots.append({"action": action, "frames": frames})
        for moment, pitch in {"hook": [(10/46,145)], "react": [(.25,350)],
                              "pay": [(18/35,1040)], "receive": [(20/29,185)],
                              "drink": [(37/65,260), (64/65,160)], "finish": [(.85,455)]}.get(action, []):
            events.append((start + round(moment * frames), pitch, .1))
        words = (scene.get("subtitle_text") or scene["narration"]).split()
        i = 0
        for group in caption_groups(words):
            a = start + round(frames * i / len(words))
            i += len(group)
            b = start + round(frames * i / len(words))
            captions.append((a+5, b+5, " ".join(group)))
        timeline.append({"id": scene["id"], "start_frame": start+5, "end_frame": start+frames+5,
                         "narration": scene["narration"], "subtitle_text": " ".join(words)})
        start += frames
    return shots, events, captions, {"fps": FPS, "total_frames": start+5, "scenes": timeline}


def subtitle_file(path, cues, offer_start):
    lines = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920",
             "WrapStyle: 0", "ScaledBorderAndShadow: yes", "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             "Style: Default,Be Vietnam Pro,60,&H00FFFFFF,&H000000FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,1,6,3,2,97,97,346,1",
             "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for a, b, text in cues:
        clean = text.replace("\\", "／").replace("{", "(").replace("}", ")")
        if offer_start == -1:
            clean = r"{\an2\pos(540,1660)}" + clean
        if a == offer_start:
            clean = r"{\an3\pos(1000,1574)}" + clean
        lines.append(f"Dialogue: 0,{timecode(a)},{timecode(b)},Default,,0,0,0,,{clean}")
    path.write_text("\n".join(lines), encoding="utf8")


def render_cafe(project_path, force=False):
    from sys import path as imports
    imports.insert(0, str(REMOTION / "scripts"))
    from mix_cafe import effects, voice_curve
    started = time.perf_counter()
    project = json.loads(project_path.read_text(encoding="utf-8-sig"))
    ensure_localizations(project)
    resolved = resolve_localized_project(project, "vi")
    scenes = resolved["scenes"]
    voice = resolved["meta"]["voice"]
    rate = resolved["meta"]["voiceRate"]
    multi = bool(project["pipeline"].get("stage3d"))
    if not voice.startswith("vieneu:") or not scenes or (not multi and len(scenes) != len(BEATS)):
        raise ValueError("Cần giọng VieNeu và số cảnh phù hợp với skill.")
    if multi:
        from stage_qa import validate_scene, validate_plan
        for scene in scenes:
            validate_scene(scene["stage3d"])
    if multi and project["pipeline"].get("budget", {}).get("max_project_cost") != 0:
        raise ValueError("Skill 3D yêu cầu ngân sách 0đ.")
    os.environ["HF_HUB_OFFLINE"] = os.environ["TRANSFORMERS_OFFLINE"] = "1"
    paths = output_paths(project_path.parent, "vi")
    work = paths["work_dir"]
    work.mkdir(parents=True, exist_ok=True)
    ffmpeg, probe = find_binary("ffmpeg"), find_binary("ffprobe")
    files, durations, rendered, reused = [], [], [], []
    fast = False
    from render_short import media_signature
    if multi:
        inputs = [*sorted((REMOTION / "src/stage3d").glob("*.ts*")), REMOTION/"scripts/stage_render.mjs",
                  Path(__file__), Path(__file__).with_name("stage3d_plan.py"),Path(__file__).with_name("stage_cache.py")]
        revision = [media_signature(path) for path in inputs]
        signature = digest([render_inputs(project, project_path.parent), revision])
    if multi and not force:
        cached = paths["qa_report"]
        if cached.is_file() and paths["timeline"].is_file():
            try:
                report = json.loads(cached.read_text(encoding="utf8"))
                timeline = json.loads(paths["timeline"].read_text(encoding="utf8"))
                if (report.get("signature") == signature and report["status"] == "passed"
                        and media_signature(paths["video"]) == report["output_sha256"]
                        and abs(get_duration(probe,paths["video"])-timeline["total_frames"]/FPS)<1/FPS):
                    print(f"[CACHE] Video 3D đã kiểm tra, {time.perf_counter()-started:.2f}s", flush=True)
                    return
            except (OSError,ValueError,KeyError,subprocess.CalledProcessError):
                pass
    for index, scene in enumerate(scenes):
        print(f"[PROGRESS] {10+index*32//len(scenes)}% Giọng đọc {index+1}/{len(scenes)}", flush=True)
        text = scene["narration"].strip()
        key = hashlib.sha256(f"{voice}\n{rate}\n{text}".encode()).hexdigest()[:20]
        file = work / f"voice-{key}.mp3"
        if force or not file.is_file():
            pending = work / f"voice-{key}.tmp.mp3"
            synthesize_vieneu(text, voice, rate, pending)
            safe_replace_file(pending, file)
            rendered.append(scene["id"])
        else:
            reused.append(scene["id"])
        seconds = get_duration(probe, file)
        if multi:
            kind = scene["stage3d"]["actions"][0].get("interaction")
            minimum = 1.5 if kind in {"handshake","cash","delivery","handover","drink","scan"} else 1.1
            if seconds < minimum:
                padded = work / f"voice-{key}-{minimum}.mp3"
                if not padded.is_file() or force:
                    temp = padded.with_suffix(".tmp.mp3")
                    subprocess.run([ffmpeg,"-v","error","-y","-i",str(file),"-af","apad",
                                    "-t",str(minimum),"-c:a","libmp3lame",str(temp)],check=True)
                    safe_replace_file(temp,padded)
                file = padded
                scene["pause_after_ms"] = round((minimum-seconds)*1000)
                seconds = minimum
        files.append(file)
        durations.append(seconds)
    voice_key = digest([media_signature(f) for f in files]) if multi else None
    if multi:
        from stage_cache import valid
    if not multi or force or not valid(paths["voice_full"],voice_key,sum(durations),probe):
        concatenate_voice(ffmpeg, files, work, paths["voice_full"], True)
        if multi:
            from stage_cache import store
            store(paths["voice_full"],voice_key)
    if multi:
        from stage3d_plan import plan_stage
        shots, events, captions, timeline = plan_stage(scenes, durations)
        validate_plan(shots, timeline)
    else:
        shots, events, captions, timeline = plan(scenes, durations)
    frames = timeline["total_frames"]
    props = work / "cafe.json"
    if multi and not any(a.get("voice") for shot in shots for a in shot["acting"]):
        data = {"voice":[]}
    else:
        voice_curve(work, props, frames-5)
        data = json.loads(props.read_text(encoding="utf8"))
    if multi:
        data.update(clips=shots)
    else:
        data.update(story=shots, unitPrice=project["pipeline"]["cafe"]["unit_price"])
    atomic_json(props, data)
    subtitle_file(paths["ass"], captions, -1 if multi else timeline["scenes"][3]["start_frame"])
    effects(work / "events.wav", frames, events)
    voice_time = time.perf_counter()
    print("[PROGRESS] 45% Dựng hình 2D-on-3D", flush=True)
    picture = work / "cafe.mp4"
    sources = ["CommercialCafe.tsx","InkCafe.tsx","cafeCamera.ts","cafeWalk.ts","cafeStory.ts","Root.tsx"]
    if not multi:
        revision = [hashlib.sha256((REMOTION / "src" / name).read_bytes()).hexdigest() for name in sources]
    picture_key = digest([data, revision])
    cache = work / "cafe_picture.json"
    reuse = (not force and picture.is_file() and cache.is_file()
             and json.loads(cache.read_text(encoding="utf8")).get("key") == picture_key
             and abs(get_duration(probe, picture) - (frames-5)/FPS) < 1/FPS)
    cached_scenes = 0
    if multi:
        from stage_cache import build_picture, build_segments

        def render_part(target, start, end):
            subprocess.run([find_binary("node"), str(REMOTION / "node_modules/@remotion/cli/remotion-cli.js"),
                            "render", "src/index.ts", "MultiTopic", str(target), f"--props={props}",
                            f"--frames={start}-{end-1}", "--gl=angle", "--muted", "--log=error"],
                           cwd=REMOTION, check=True)

        try:
            picture,cached_scenes,cached_shots = build_segments(work,data,timeline,revision,ffmpeg,probe,
                                                    REMOTION,props,captions,force)
            fast = True
        except (OSError,ValueError,subprocess.CalledProcessError) as exc:
            print(f"[WARN] Dựng lại bằng Remotion: {exc}", flush=True)
            picture,cached_scenes = build_picture(work,data,timeline,revision,ffmpeg,probe,render_part,force)
        reuse = cached_scenes == len(scenes)
        print(f"[CACHE] Hình 3D {cached_scenes}/{len(scenes)} cảnh", flush=True)
    elif reuse:
        print("[CACHE] Dùng lại hình đã dựng", flush=True)
    else:
        pending_picture = work / "cafe.pending.mp4"
        subprocess.run([find_binary("node"), str(REMOTION / "node_modules/@remotion/cli/remotion-cli.js"),
                        "render", "src/index.ts", "MultiTopic" if multi else "CafeStory", str(pending_picture), f"--props={props}",
                        "--gl=angle", "--muted", "--log=error"], cwd=REMOTION, check=True)
        safe_replace_file(pending_picture, picture)
        atomic_json(cache, {"key":picture_key})
    render_time = time.perf_counter()
    print("[PROGRESS] 85% Ghép tiếng và phụ đề", flush=True)
    video = work / "output.pending.mp4"
    audio = "[1:a]adelay=167:all=1,aresample=48000[v];[v][2:a]amix=inputs=2:normalize=0,alimiter=limit=.85:level=0,apad[a]"
    picture_input = ["-f","concat","-safe","1"] if fast else []
    encode = ["-c:v","copy"] if fast else ["-vf","tpad=start=5:start_mode=clone,"+subtitle_filter(paths["ass"]),
                                          "-c:v","libx264","-preset","veryfast","-crf","17"]
    subprocess.run([ffmpeg, "-v", "error", "-y", *picture_input, "-i", str(picture), "-i", str(paths["voice_full"]),
                    "-i", str(work / "events.wav"), *encode,
                    "-filter_complex", audio, "-map", "0:v", "-map", "[a]", "-t", str(frames/FPS),
                    "-c:a", "aac", "-b:a", "192k",
                    str(video)], check=True)
    encoded = time.perf_counter()
    print("[PROGRESS] 95% Kiểm tra video", flush=True)
    report = assess(video, timeline, work / "cafe_qa.json")
    if report["status"] == "failed":
        raise ValueError(f"QA 3D thất bại: {report['issues']}")
    if multi and any(c.get("director") for c in shots):
        from director_lab import audit
        report["director"] = audit(shots,timeline,video,work/"director")
    done = time.perf_counter()
    report["production"] = {"seconds": {"voice": voice_time-started, "shots": render_time-voice_time,
                                          "assembly": 0, "encode": encoded-render_time, "qa": done-encoded, "repair": 0},
                            "total_seconds": done-started, "rendered": rendered, "reused": reused,
                            "picture_reused":reuse, "retry": 0}
    if multi:
        report["production"]["cached_scenes"] = cached_scenes
        if fast and any(c.get("director") for c in shots):
            report["production"]["cached_shots"] = cached_shots
        report["production"]["renderer"] = "three" if fast else "remotion"
        report["stage3d"] = {"scenes":len(scenes),"shots":len(shots),"plan_valid":True}
        report["signature"] = signature
        report["output_sha256"] = media_signature(video)
    safe_replace_file(video, paths["video"])
    atomic_json(paths["timeline"], timeline)
    atomic_json(paths["qa_report"], report)
    project["review_status"] = "rendered_review"
    project.pop("approved_video_sha256", None)
    project["localizations"]["vi"]["outputs"]["render_inputs"] = render_inputs(project, project_path.parent)
    atomic_json(project_path, project)
    print(f"[PROGRESS] 100% Dựng xong trong {done-started:.1f}s", flush=True)
