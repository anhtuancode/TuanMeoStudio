"""Long-form production, isolated from Shorts by an explicit preset."""
import json
import re
import shutil
from pathlib import Path

from phase2_common import atomic_json, digest, env, safe_name

TARGETS = {600: (6, 65), 720: (7, 78), 900: (8, 91)}
CAST = [
    {"id": "host", "character_archetype": "host_cam", "voice": "vieneu:Thanh Bình"},
    {"id": "mai", "character_archetype": "mai_pastel", "voice": "vieneu:Ngọc Linh"},
]


def enabled(project):
    return project.get("meta", {}).get("preset") == "survival"


def local_story(idea, chapters):
    """Offline blackout episode. Each paragraph is a distinct narrated shot."""
    from survival_story import STORY, EXTRA
    if "\n" in idea and len(idea.split()) > 500:
        lines = [line.strip() for line in idea.splitlines() if line.strip()]
        if len(lines) < chapters:
            raise ValueError("Mỗi chương cần ít nhất một dòng lời kể.")
        return [(f"Chương {i+1}", lines[i*len(lines)//chapters:(i+1)*len(lines)//chapters])
                for i in range(chapters)]
    if not re.search(r"mất điện|cúp điện|điện tắt", idea.lower()):
        raise ValueError("Bản cục bộ hỗ trợ chủ đề mất điện hoặc kịch bản dài mỗi dòng một cảnh. Ý tưởng khác cần nguồn viết miễn phí.")
    selected = [*range(chapters-1), 7]
    result = []
    for i in selected:
        title, body = STORY[i]
        lines = body.strip().splitlines()
        extra = EXTRA[i].splitlines()
        size = {6: 4, 7: 5, 8: 6}[chapters]
        # Expand the event before its next consequence, including on shorter cuts.
        anchors = ("Tôi kéo rèm", "Tối hôm ấy", "Chúng tôi xuống", "Tôi đi qua con đường",
                   "Sáng hôm sau", "Trên đường về", "Ngày thứ tám", "Mai gõ ba tiếng")
        at = next(j for j, line in enumerate(lines) if anchors[i] in line)
        lines[at:at] = extra[:size]
        result.append((title, lines))
    return result


def create(path, idea, target, writer=None):
    if target not in TARGETS or not idea.strip():
        raise ValueError("Chọn 10, 12 hoặc 15 phút và nhập ý tưởng.")
    count, limit = TARGETS[target]
    work = path.parent / ".build_tmp" / "survival"
    work.mkdir(parents=True, exist_ok=True)
    key = digest([idea, target, bool(writer)])
    if path.exists():
        project = json.loads(path.read_text("utf8"))
        if not enabled(project) or project["meta"]["story_key"] != key:
            raise ValueError("Tên dự án đã được sử dụng.")
        return project
    from locations_2d import LOCATIONS_BY_ID
    from survival_art import PLACES
    if writer:
        from script_generator import build_longform_outline_prompt, build_longform_chapter_prompt
        outline = checkpoint(work, "outline", key, lambda: writer(
            build_longform_outline_prompt(idea, target//60, count) +
            "\nChỉ dùng các địa điểm sau: " + ", ".join(LOCATIONS_BY_ID)))
        chapters = outline["chapters"]
        if len(chapters) != count or any(not c.get('title') for c in chapters):
            (work / 'outline.json').unlink(missing_ok=True)
            raise ValueError('Dàn ý thiếu chương hoặc tiêu đề.')
    else:
        chapters = local_story(idea, count)
    scenes = []
    state = {"day": 1, "water": 12, "battery": 100, "location": "living_room", "prop": "phone"}
    summary = ""
    custom = not writer and len(idea.split()) > 500
    for index, chapter in enumerate(chapters, 1):
        check_pause(path.parent)
        print(f"[PROGRESS] {index*18//count}% Viết chương {index}/{count}", flush=True)
        if writer:
            title = chapter["title"]
            prompt = build_longform_chapter_prompt(
                {**outline, "stickman_cast": CAST}, chapter, summary, round(target*3.9/count), survival=True)
            prompt += f"""\nTrạng thái đầu chương: {state}. Viết 18–23 cảnh, mỗi cảnh khoảng 20 từ.
Mỗi cảnh có narration, location_id trong {list(LOCATIONS_BY_ID)}, pose, expression,
day, water_delta, battery_delta, prop (phone, book, bulb, none), partner (bool), speaker (host hoặc mai), event (mã sự kiện duy nhất), action, detail.
Chỉ thay đổi tài nguyên khi lời kể giải thích. Nhân vật chính là host, bạn đồng hành là Mai."""
            data = checkpoint(work, f"chapter_{index}", digest([key, prompt]), lambda: writer(prompt))
            lines = data["scenes"]
            summary = data.get("summary_after") or lines[-1]["narration"]
        else:
            title, lines = chapter
        if not lines:
            raise ValueError(f"Chương {index} trống.")
        start = state.copy()
        for pos, line in enumerate(lines):
            if isinstance(line, str):
                parts = line.split("|") if not custom or line.count("|") == 7 else [line]
                line = {"narration": parts[-1]}
                if len(parts) > 1:
                    location, pose, prop, day, water, battery, partner = parts[:-1]
                    line.update(location_id=location, pose=pose, prop=prop, day=int(day),
                                water_delta=int(water), battery_delta=int(battery), partner=partner == "1")
            text = line["narration"].strip()
            if custom and text.lower().startswith(("mai:", "anh:")):
                line["speaker"] = "mai" if text.lower().startswith("mai:") else "host"
                text = text.split(":",1)[1].strip()
            location = line.get("location_id", state["location"])
            day = line.get("day", state["day"])
            prop = line.get("prop", state["prop"])
            water = state["water"] + line.get("water_delta", 0)
            battery = state["battery"] + line.get("battery_delta", 0)
            if not text or location not in LOCATIONS_BY_ID and location not in PLACES or prop not in ("phone", "book", "bulb", "none"):
                if writer:
                    (work / f'chapter_{index}.json').unlink(missing_ok=True)
                raise ValueError(f"Chương {index}, cảnh {pos+1} thiếu lời hoặc sai địa điểm, đạo cụ.")
            if day < state["day"] or water < 0 or not 0 <= battery <= 100:
                if writer:
                    (work / f'chapter_{index}.json').unlink(missing_ok=True)
                raise ValueError(f"Chương {index}, cảnh {pos+1} sai trạng thái sinh tồn.")
            partner = line.get('partner', state.get('partner', False))
            state = dict(day=day, water=water, battery=battery, location=location, prop=prop, partner=partner)
            actors = [{"character_id": "host", "position": "left" if partner else "center",
                       "pose": line.get("pose", "standing"), "prop": prop,
                       "expression": line.get("expression", "neutral")}]
            speaker = line.get("speaker", "mai" if text.startswith("Anh ơi...") else "host")
            if speaker == "mai":
                actors[0]["position"] = "left"
            if partner or speaker == "mai":
                actors.append({"character_id": "mai", "position": "right", "facing": "left"})
            scene = {"id": f"scene_{len(scenes)+1:03d}", "chapter": index, "chapter_title": title,
                     "background_view": "wide",
                     "scene_mood_light": (
                         "warm_lit" if (day == 30 and any(k in text.lower() for k in ("tách", "sáng trở lại", "hàng nghìn ô cửa", "đáp lại", "bình luận")))
                         else ("night_blue" if day in (1, 4, 29) else "day")
                     ),
                     "narration": text, "subtitle_text": text, "location_id": location,
                     "stickman_overlay": actors, "active_speaker_id": speaker,
                     "shot_type": "medium_scene",
                     "motion": "static",
                     "transition": "cut", "calm_story": True, "pause_after_ms": 300,
                     "auto_foley_sfx": False,
                     "survival_state": state.copy(), "subtitle_y_ratio": .91,
                     "survival_hud": {"day": f"Ngày {day}", "resources": [f"{water} chai", f"Pin {battery}%"]}}
            from survival_direction import direct
            direct(scene, line, sample=not writer and not custom)
            if custom and "day" not in line:
                scene["survival_hud"] = {"day": f"Chương {index}", "resources": []}
            if pos == 0 and index > 1:
                scene["chapter_card"] = {"title": title, "eyebrow": f"CHƯƠNG {index}"}
            scenes.append(scene)
        atomic_json(work / f"state_{index}.json", {"start": start, "end": state})
    project = {"engine": "media", "style_ref": "stickman_2d_on_3d", "stickman_cast": CAST,
               "meta": {"title": idea[:100], "preset": "survival", "version": 3, "episode": "blackout" if not writer and len(idea.split()) < 500 else "custom", "story_key": key, "language": "vi",
                        "format": "long_16_9", "pacing": "storytelling", "width": 1920, "height": 1080,
                        "targetDurationSec": target, "voice": CAST[0]["voice"], "voiceRate": "+0%"},
               "pipeline": {"budget": {"max_project_cost": 0}, "image": {"provider": "manual"},
                            "survival_cloud": env('SURVIVAL_FREE_CLOUDFLARE') == '1',
                            "i2v": {"driver": "web_dropin", "missing_clip_policy": "camera_fallback"},
                            "image_request_limit": limit},
               "audio": {"bgm_intro": None, "bgm_twist": None}, "scenes": scenes}
    (path.parent / "scenes").mkdir(exist_ok=True)
    validate(project)
    atomic_json(path, project)
    return project


def checkpoint(work, name, key, generate):
    file = work / f"{name}.json"
    if file.exists():
        cached = json.loads(file.read_text("utf8"))
        if cached["key"] == key:
            return cached["data"]
    data = generate()
    if not isinstance(data, dict) or not data.get('chapters' if name == 'outline' else 'scenes'):
        raise ValueError(f'{name}: thiếu nội dung, hãy tiếp tục để viết lại.')
    atomic_json(file, {"key": key, "data": data})
    return data

def free_writer(prompt):
    from phase2_common import gemini_json
    model = env("SURVIVAL_FREE_GEMINI_MODEL")
    if not model or not env("GEMINI_API_KEY"):
        raise ValueError("Chưa cấu hình nguồn viết miễn phí.")
    return gemini_json([{"text": prompt}], {"type": "object"}, model_candidates=[model])


def check_pause(folder):
    flag = folder / ".build_tmp" / "survival.pause"
    if flag.exists():
        flag.unlink()
        raise RuntimeError("Đã tạm dừng ở ranh giới cảnh. Chọn Tiếp tục để dùng lại tiến độ.")


def validate(project):
    if project["pipeline"]["budget"]["max_project_cost"] != 0 or project["stickman_cast"] != CAST:
        raise ValueError("Kiểm tra ngân sách 0đ và hồ sơ nhân vật.")
    if project['meta'].get('targetDurationSec') not in TARGETS or project['meta'].get('format') != 'long_16_9':
        raise ValueError('Sai cấu hình phim dài.')
    if project['meta'].get('width') != 1920 or project['meta'].get('height') != 1080:
        raise ValueError('Phim sinh tồn cần khung 1920×1080.')
    if project["meta"]["voice"] != CAST[0]["voice"]:
        raise ValueError("Giọng kể phải khớp hồ sơ nhân vật.")
    from locations_2d import LOCATIONS_BY_ID
    from survival_art import PLACES
    from stickman_compositor import resolve_pose_name, resolve_prop_name, EXPRESSIONS, FACINGS, POSITIONS
    ids = set()
    last_day = 0
    seen_events = set()
    last_water = None
    for scene in project["scenes"]:
        state = scene['survival_state']
        if state['day'] < last_day or state['water'] < 0 or not 0 <= state['battery'] <= 100:
            raise ValueError('Sai trạng thái sinh tồn.')
        last_day = state['day']
        event = scene.get("event")
        if scene.get("detail") and scene["detail"] not in {"phone","call","water","signal","map","notebook","letter","radio","clock","tap","calendar","note","river","city","power","fan","blackout","cta"}:
            raise ValueError("Cận cảnh không hợp lệ.")
        if scene.get("motion") not in ("static","slow_zoom_in","pan_right","pan_left","zoom_out"):
            raise ValueError("Chuyển động máy quay không hợp lệ.")
        if scene.get("action") and scene["action"] not in ("walk","run","knock","write","carry","look","point","rest","talk","wait"):
            raise ValueError("Hành động không hợp lệ.")
        if event and event in seen_events:
            raise ValueError(f"{scene['id']}: sự kiện {event} bị trùng.")
        if event:
            seen_events.add(event)
        if last_water is not None and state["water"] > last_water and not re.search(
            r"nhận|tiếp tế|cấp phát|thêm|được cho|mua|lấy nước", scene["narration"].lower()
        ):
            raise ValueError(f"{scene['id']}: nước tăng thiếu nguồn tiếp tế.")
        last_water = state["water"]
        if scene.get("survival_hud",{}).get("resources") and scene.get("survival_hud") != {"day": f"Ngày {last_day}", "resources": [f"{last_water} chai", f"Pin {state['battery']}%"]}:
            raise ValueError(f"{scene['id']}: HUD lệch trạng thái.")
        if event == "supply" and "father" not in seen_events and project["meta"].get("episode") == "blackout":
            raise ValueError("Cần xử lý hàng chờ trước khi nhận nước.")
        if scene['stickman_overlay'][0]['character_id'] != 'host' or scene.get('active_speaker_id') not in {a['character_id'] for a in scene['stickman_overlay']}:
            raise ValueError('Sai nhân vật chính.')
        sid = safe_name(scene["id"])
        if sid in ids or not scene["narration"].strip() or scene["location_id"] not in LOCATIONS_BY_ID and scene["location_id"] not in PLACES:
            raise ValueError(f"{sid}: kiểm tra ID, lời kể và địa điểm.")
        ids.add(sid)
        for actor in scene["stickman_overlay"]:
            if actor["character_id"] not in ("host", "mai") or set(actor) - {
                "character_id", "position", "pose", "expression", "prop", "facing"
            }:
                raise ValueError(f"{sid}: hồ sơ nhân vật bị thay đổi.")
            if actor.get('expression', 'neutral') not in EXPRESSIONS or actor.get('facing', 'front') not in FACINGS or actor.get('position') not in POSITIONS:
                raise ValueError(f'{sid}: sai biểu cảm hoặc vị trí.')
            if resolve_pose_name(actor.get("pose", "standing")) != actor.get("pose", "standing"):
                raise ValueError(f"{sid}: tư thế không có trong thư viện.")
            if resolve_prop_name(actor.get("prop", "none")) != actor.get("prop", "none"):
                raise ValueError(f"{sid}: đạo cụ không có trong thư viện.")


def plan_images(path, project, timeline, *, save=True):
    from render_short import resolve_project_dimensions
    dims = resolve_project_dimensions(project)
    roots = {}
    rows = []
    cloud = project['pipeline'].get('survival_cloud', False)
    ledger = path.parent / '.build_tmp' / 'survival' / 'requests.json'
    for scene, timing in zip(project["scenes"], timeline["scenes"], strict=True):
        sid = scene["id"]
        row = {"id": sid, "chapter": scene["chapter"], "start": timing["start_frame"]/timeline["fps"],
               "duration": timing["duration_ms"]/1000, "location": scene["location_id"],
               'actors': [a['character_id'] for a in scene['stickman_overlay']],
               'shot_type': scene['shot_type'], 'motion': scene['motion']}
        if scene.get("chapter_card"):
            row["source"] = "card"
        else:
            from survival_art import PLACES
            view = "wide" if scene["location_id"] in PLACES else scene.get("background_view", "wide")
            key = digest([scene["location_id"], view, dims, scene.get("background_variant"), cloud, "v3"])
            root = roots.setdefault(key, sid)
            row.update(source=root, key=key, view=view)
        rows.append(row)
    plan = {"seconds": timeline["total_frames"]/timeline["fps"], "shots": rows,
            "backgrounds": len(roots), "reused": sum(r["source"] not in (r["id"], "card") for r in rows),
            "requests": len(json.loads(ledger.read_text('utf8'))) if ledger.exists() else 0,
            "limit": TARGETS[project["meta"]["targetDurationSec"]][1]}
    if save:
        atomic_json(path.parent / ".build_tmp" / "survival" / "plan.json", plan)
    return plan


def prepare_images(path, project, plan, progress=None):
    from PIL import Image
    from locations_2d import render_location_bg, VIEWS_6
    from stickman_compositor import composite_scene, resolve_scene_characters
    from image_engine import signature, valid_image, _overlay_hash
    from phase2_common import safe_replace_file
    from render_short import resolve_project_dimensions
    folder = path.parent
    (folder / "scenes").mkdir(exist_ok=True)
    work = folder / ".build_tmp"
    (work / "survival").mkdir(parents=True,exist_ok=True)
    manifest = work / "image_state.json"
    entries = json.loads(manifest.read_text("utf8"))["scenes"] if manifest.exists() else {}
    dims = resolve_project_dimensions(project)
    checked = set()
    for index, (scene, row) in enumerate(zip(project["scenes"], plan["shots"], strict=True), 1):
        check_pause(folder)
        sid = row["id"]
        if row["source"] == "card":
            continue
        if row["view"] not in VIEWS_6:
            raise ValueError(f"{sid}: góc nền không hợp lệ.")
        base = work / "survival" / f"{row['key']}.png"
        if base not in checked and not valid_image(base):
            tmp = base.with_suffix(".tmp.png")
            from survival_art import PLACES, background
            if row['location'] in PLACES:
                background(row['location'], dims).save(tmp)
            elif project['pipeline'].get('survival_cloud'):
                cloud_background(folder, row, plan, tmp, dims)
            else:
                render_location_bg(row["location"], row["view"], "day", *dims).save(tmp)
            safe_replace_file(tmp, base)
        checked.add(base)
        bg = folder / "scenes" / f"{sid}_bg.png"
        fg = bg.with_name(f"{sid}_fg.png")
        out = bg.with_name(f"{sid}.png")
        lighting = scene.get("scene_mood_light", "night_blue")
        key = digest([signature(base), lighting, _overlay_hash(project, scene), scene.get('detail'), scene.get('shot_type'), scene.get('action'), scene.get('event'),
                      scene['survival_state']['water'] if scene.get('detail') == 'water' else None,
                      scene["survival_state"]["day"], scene.get('narration') if scene.get('detail') in ('note','tap') else None,
                      "letter-v2" if scene.get("detail") == "letter" else
                      "poster-v1" if scene.get("detail") else
                      "art-v5" if scene["chapter"] == 1 and scene["location_id"] == "hall" else "art-v4"])
        previous = entries.get(sid, {})
        files = [(bg, 'bg'), (out, 'sha256')]
        if not scene.get('detail'):
            files.append((fg, 'fg'))
        cached = previous.get('key') == key and all(
            file.is_file() and signature(file) == previous.get(name) for file, name in files)
        if not cached:
            with Image.open(base) as image:
                if image.size != dims:
                    raise ValueError(f"{sid}: nền sai kích thước.")
                if lighting == "night_blue":
                    image = Image.blend(image.convert("RGB"), Image.new("RGB", dims, "#08142c"), .45)
                elif lighting == "warm_lit":
                    image = Image.blend(image.convert("RGB"), Image.new("RGB", dims, "#ffd166"), .32)
                from survival_art import decorate
                decorate(image, scene)
                if scene.get('detail'):
                    from survival_art import insert
                    image = insert(image.convert('RGB'), scene)
                image.save(bg)
            if scene.get("detail"):
                from survival_motion import paint
                with Image.open(bg) as poster:
                    poster = poster.convert("RGB")
                    paint(poster,scene,3.9,4,.5)
                    poster.save(out)
            else:
                composite_scene(bg, out, resolve_scene_characters(project, scene), fg_path=fg,
                                width=dims[0], height=dims[1], shot_type=scene["shot_type"],
                                ground_level_ratio=.79, scene_mood_light=lighting)
            entries[sid] = {"key": key, "status": "completed", "provider": "local",
                            "reuse_bg_from": row["source"], "bg": signature(bg),
                            "fg": signature(fg) if fg.exists() else None, "sha256": signature(out)}
            atomic_json(manifest, {"scenes": entries})
        if progress:
            progress(index, len(project["scenes"]), sid, "cached" if cached else "local")
        print(f"[PROGRESS] {35+index*15//len(project['scenes'])}% Chương {scene['chapter']} · {sid} · "
              f"{plan['backgrounds']} nền · {plan['reused']} lượt dùng lại · {plan['requests']} request", flush=True)


def preview(path, project, scene_id, span="scene"):
    import render_short as r
    validate(project)
    scenes = project["scenes"]
    index = next(i for i,s in enumerate(scenes) if s["id"] == scene_id)
    if span == "chapter":
        selected = [s for s in scenes if s["chapter"] == scenes[index]["chapter"]]
    elif span == "hook":
        selected = scenes[:12]
    elif span == "ending":
        selected = scenes[-16:]
    else:
        selected = [scenes[index]]
    project = {**project, "scenes":selected, "pipeline":{**project["pipeline"],"survival_cloud":False}}
    timeline = {"fps":30,"total_frames":len(selected)*30,
                "scenes":[{"start_frame":i*30,"duration_ms":1000} for i in range(len(selected))]}
    plan = plan_images(path,project,timeline,save=False)
    prepare_images(path,project,plan)
    return r.render_project(path,lang="vi",preview_scene=selected[0]["id"],preview_count=len(selected))


def upgrade(path):
    from datetime import datetime
    project = json.loads(path.read_text("utf8"))
    if not enabled(project):
        raise ValueError("Chỉ nâng cấp dự án sinh tồn.")
    if project["meta"].get("version") == 3:
        return
    backup = path.with_name(f"project.before-{datetime.now():%Y%m%d-%H%M%S-%f}.json")
    shutil.copy2(path,backup)
    from survival_direction import direct
    project["stickman_cast"] = CAST
    project["meta"].update(version=3,voice=CAST[0]["voice"])
    for scene in project["scenes"]:
        for actor in scene["stickman_overlay"]:
            if actor["character_id"] == "friend_blue":
                actor["character_id"] = "mai"
        if scene["narration"].startswith("Anh ơi") and len(scene["stickman_overlay"])>1:
            scene["active_speaker_id"] = "mai"
        direct(scene,{},sample=False)
    project["review_status"] = "draft_script"
    project.pop("approved_video_sha256",None)
    validate(project)
    atomic_json(path,project)


def review(project, samples, report, issue):
    from collections import Counter
    scenes = project["scenes"]
    previous = None
    consecutive = 0
    for scene,sample in zip(scenes,samples,strict=True):
        if sample.get("still_seconds",0) > 5:
            issue("survival_still",severity="warning")
            report["issues"][-1]["scene_ids"] = [scene["id"]]
        composition = (scene["location_id"],scene.get("detail"),scene.get("action"),
                       scene.get("shot_type"),scene.get("chapter_card") is not None,
                       tuple((a["position"],a.get("pose","standing")) for a in scene["stickman_overlay"]))
        consecutive = consecutive+1 if composition == previous else 1
        if consecutive == 3:
            issue("survival_repeat",severity="warning")
            report["issues"][-1]["scene_ids"] = [scene["id"]]
        previous = composition
    report["survival"] = {"locations":dict(Counter(s["location_id"] for s in scenes)),
                          "inserts":sum(bool(s.get("detail")) for s in scenes),
                          "longest_still":max((s.get("still_seconds",0) for s in samples),default=0)}
    if report["status"] == "passed" and report["issues"]:
        report["status"] = "warning"


def fit_duration(project, timeline, files, ffmpeg):
    """Retain line timings and dialogue, applying a bounded tempo correction to the mix."""
    import render_short as r
    target = project["meta"]["targetDurationSec"]
    seconds = timeline["total_frames"]/timeline["fps"]
    low, high = max(600,target*.95), min(900,target*1.05)
    if low <= seconds <= high:
        return
    goal = min(high-1,max(low+1,seconds))
    rate = seconds/goal
    if not .88 <= rate <= 1.12:
        raise ValueError(f"Lời kể dài {seconds:.1f} giây, mục tiêu {target} giây. Chỉnh lời rồi tiếp tục.")
    offset = 0
    fps = timeline["fps"]
    for i,(time,voice) in enumerate(zip(timeline["scenes"],files,strict=True)):
        corrected = voice.with_name(voice.stem+f"-{rate:.6f}.wav")
        if not corrected.exists():
            r.run_cmd([ffmpeg,"-y","-i",str(voice),"-af",f"atempo={rate:.8f}",str(corrected)],desc="Căn thời lượng")
        files[i] = corrected
        end = round(time["end_frame"]/rate)
        time.update(start_frame=offset,end_frame=end,startSec=offset/fps,endSec=end/fps,
                    start_ms=round(offset*1000/fps),end_ms=round(end*1000/fps),
                    duration_ms=round((end-offset)*1000/fps))
        for key in ("word_timestamps","speech_words"):
            time[key] = [{**w,"startSec":w["startSec"]/rate,"endSec":w["endSec"]/rate} for w in time[key]]
        offset = end
    timeline.update(total_frames=offset,total_ms=round(offset*1000/fps),tempo=rate)


def produce(path, project, *, render=True):
    from audio_pipeline import resolve_timeline
    from localization import output_paths
    import render_short as r
    validate(project)
    paths = output_paths(path.parent, "vi")
    work = paths["work_dir"]
    work.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(work).free < 3 * 1024**3:
        raise ValueError("Cần tối thiểu 3 GB trống để dựng phim.")
    with r.render_lock(path.parent):
        print("[PROGRESS] 20% Đo lời kể bằng VieNeu trên máy", flush=True)
        timeline, files = resolve_timeline(project, work, r.find_binary("ffmpeg"), r.find_binary("ffprobe"))
        fit_duration(project,timeline,files,r.find_binary("ffmpeg"))
        seconds = timeline["total_frames"]/timeline["fps"]
        target = project["meta"]["targetDurationSec"]
        plan = plan_images(path, project, timeline)
        if abs(seconds-target) > target*.05 or not 600 <= seconds <= 900:
            raise ValueError(f"Lời kể dài {seconds:.1f} giây, mục tiêu {target} giây. Chỉnh lời rồi tiếp tục.")
        if project['pipeline'].get('survival_cloud'):
            missing = sum(not (path.parent / '.build_tmp' / 'survival' / f"{row['key']}.png").is_file()
                          for row in plan['shots'] if row['source'] == row['id'])
            if missing + plan['requests'] > plan['limit']:
                raise ValueError('Không đủ lượt tạo nền. Hãy giảm số góc máy hoặc bổ sung nền có sẵn.')
        prepare_images(path, project, plan)
        if render:
            return r.render_project(path, lang='vi')


def run(folder, idea, target, auto):
    path = folder / "project.json"
    writer = free_writer if env("SURVIVAL_FREE_GEMINI_MODEL") and len(idea.split()) < 500 else None
    project = create(path, idea, target, writer)
    import os
    if os.environ.get("STUDIO_VOICE_PROFILE"):
        from voice_director import Profile
        project["meta"]["voice_profile"] = Profile.model_validate_json(os.environ["STUDIO_VOICE_PROFILE"]).model_dump()
        atomic_json(path, project)
    if auto:
        produce(path, project)


def cloud_background(folder, row, plan, target, dims):
    """Opt-in only for an independently verified free account. Reserve each HTTP attempt."""
    from datetime import datetime, timezone
    from image_adapters.cloudflare import CloudflareAdapter
    from image_engine import install_image
    from phase2_common import HttpJsonError, seed
    from render_short import render_lock
    from stickman_compositor import fit_cover_rgba
    from PIL import Image
    from locations_2d import LOCATIONS_BY_ID
    if env("SURVIVAL_FREE_CLOUDFLARE") != "1":
        raise ValueError("Chưa xác nhận tài khoản Cloudflare miễn phí.")
    work = folder / ".build_tmp" / "survival"
    ledger = work / "requests.json"
    shared = folder.parent / ".survival-quota"
    shared.mkdir(exist_ok=True)

    def reserve(account):
        day = datetime.now(timezone.utc).date().isoformat()
        quota = shared / f"{digest(account)}-{day}.json"
        with render_lock(shared):
            count = json.loads(quota.read_text("utf8")) if quota.exists() else 0
            attempts = json.loads(ledger.read_text("utf8")) if ledger.exists() else []
            if len(attempts) >= plan["limit"] or count >= 90:
                raise ValueError("Hết lượt tạo ảnh phim dài. Tiến độ đã lưu.")
            atomic_json(quota, count+1)
            attempts.append({"day": day, "scene": row["id"], "account": digest(account)})
            atomic_json(ledger, attempts)
            plan["requests"] = len(attempts)
            atomic_json(work / "plan.json", plan)

    adapter = CloudflareAdapter()
    adapter.before_send = reserve
    location = LOCATIONS_BY_ID[row["location"]]
    prompt = (f"Wide horizontal 16:9 animated film background, {location}, {row['view']}, "
              "empty setting, clear floor, crisp shapes, muted blue palette, no characters, no labels or text.")
    try:
        image = adapter.generate(prompt, seed(row["key"]))
    except HttpJsonError as exc:
        if exc.code == 429:
            raise ValueError("Hết quota Cloudflare. Chờ hạn mức được cấp lại rồi tiếp tục.") from exc
        raise
    install_image(image, target)
    with Image.open(target) as raw:
        if min(raw.size) < 512:
            raise ValueError("Nền không đủ nét.")
        frame = fit_cover_rgba(raw, *dims).convert("RGB")
    frame.save(target)


def draw_detail(image, scene):
    from PIL import ImageDraw, ImageFilter
    from stickman_animator import _load_animator_font
    image = image.filter(ImageFilter.GaussianBlur(14))
    draw = ImageDraw.Draw(image)
    ink = "#101a2b"
    kind = scene["detail"]
    if kind == "phone":
        draw.rounded_rectangle((690, 75, 1230, 880), 45, fill=ink, outline="#8298b7", width=8)
        draw.rounded_rectangle((715, 120, 1205, 825), 24, fill="#e3edf8")
        draw.text((960, 180), "Mai", font=_load_animator_font(46), fill=ink, anchor="mm")
        draw.rounded_rectangle((746, 300, 1174, 432), 35, fill="#235d9a")
        draw.text((960, 367), "Anh đừng xuống hầm", font=_load_animator_font(32), fill="white", anchor="mm")
    elif kind == "water":
        count = scene["survival_state"]["water"]
        for i in range(min(count, 12)):
            x = 480 + (i % 6)*165
            y = 170 + (i // 6)*330
            draw.rounded_rectangle((x, y+44, x+112, y+285), 34, fill="#7cc1eb", outline=ink, width=6)
            draw.rectangle((x+30, y+10, x+82, y+52), fill="#18406c")
            draw.rectangle((x+6, y+108, x+106, y+178), fill="#d6edf7")
        draw.text((960, 865), f"{count} chai", font=_load_animator_font(54), fill="white", anchor="mm")
    elif kind == "signal":
        draw.rectangle((0, 0, 1920, 1080), fill="#071426")
        for x in range(0, 1920, 130):
            draw.rectangle((x, 355 + x%240, x+125, 730), fill="#132740")
        draw.rectangle((0, 730, 1920, 1080), fill="#102541")
        draw.rectangle((945, 330, 975, 730), fill="#243a51")
        draw.ellipse((920, 285, 1000, 365), fill="#ffdf7c")
    return image

