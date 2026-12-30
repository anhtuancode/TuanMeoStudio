"""2D scene input shared by the editor and the media renderer."""
from pathlib import Path

from phase2_common import safe_name

MOTIONS = {"static", "zoom_in", "slow_zoom_in", "zoom_out", "pan_left", "pan_right", "shake", "punch_in", "arc_dolly_in"}
FIELDS = {"id", "image", "view_id", "shot_type", "camera_angle", "motion", "cut_before",
          "stickman_overlay", "locked", "asset_id", "layered", "scene_mood_light",
          "anchors", "mask", "window", "vehicle", "effect", "transfer", "slide", "props", "focus", "allow_blank",
          "acting", "card_anim", "suppress_subtitle", "beat", "acting_beats"}


def is_local(project):
    return project.get("pipeline", {}).get("local_2d") is True


def local_project(title, lines):
    return {
        "engine": "media", "render_mode": "sprite_overlay", "style_ref": "stickman_2d_on_3d",
        "meta": {"title": title, "voice": "vieneu:Hải Đăng", "language": "vi", "width": 1080, "height": 1920},
        "audio": {"bgm_intro": "bgm/upbeat_quirky.mp3", "bgm_volume_db": -23.5},
        "review_status": "script_approved",
        "stickman_cast": [{"id": "host", "character_archetype": "host_cam"}],
        "pipeline": {"local_2d": True, "image": {"provider": "manual"}, "budget": {"max_project_cost": 0},
                     "i2v": {"driver": "web_dropin", "missing_clip_policy": "camera_fallback"}},
        "scenes": [{"id": f"scene_{i:02d}", "narration": line, "subtitle_text": line, "motion": "static",
                    "transition": "cut", "lock_subtitle_axis": True, "subtitle_y_ratio": 0.74,
                    "stickman_overlay": [{"character_id": "host", "pose": "standing", "position": "center"}],
                    "visual": {"source": "image", "mode": "camera"}}
                   for i, line in enumerate(lines, 1)],
    }


def validate_shots(shots):
    from stickman_compositor import CAMERA_ANGLES, SHOT_TYPES, SCENE_MOOD_LIGHTS, resolve_pose_name, resolve_prop_name

    if not isinstance(shots, list):
        raise ValueError("Danh sách góc quay không hợp lệ.")
    seen = set()
    for shot in shots:
        if not isinstance(shot, dict) or shot.keys() - FIELDS:
            raise ValueError("Trường góc quay không hợp lệ.")
        sid = safe_name(shot.get("id"))
        if sid in seen:
            raise ValueError("Trùng ID góc quay.")
        seen.add(sid)
        name = shot.get("image")
        if not isinstance(name, str) or Path(name).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError("Chọn ảnh 2D cho mỗi góc.")
        safe_name(Path(name).stem)
        if name != Path(name).name or "/" in name or chr(92) in name:
            raise ValueError("Tên ảnh không hợp lệ.")
        if "slide" in shot:
            slide = shot["slide"]
            if shot.get("layered") or not isinstance(slide, dict) or set(slide) != {"image", "from", "to"}:
                raise ValueError("Lớp chuyển động cần ảnh PNG và hai điểm trên góc 2D.")
            layer = slide["image"]
            if not isinstance(layer, str) or not layer.endswith(".png") or safe_name(layer[:-4]) != layer[:-4]:
                raise ValueError("Tên lớp chuyển động không hợp lệ.")
            for point in (slide["from"], slide["to"]):
                if not isinstance(point, list) or len(point) != 2 or not all(type(v) in (float, int) and -1 <= v <= 1 for v in point):
                    raise ValueError("Tọa độ lớp chuyển động phải từ -1 đến 1.")
        if "asset_id" in shot:
            safe_name(shot["asset_id"])
        if "view_id" in shot and not isinstance(shot["view_id"], str):
            raise ValueError("Góc vẽ không hợp lệ.")
        for key, choices in (("motion", MOTIONS), ("shot_type", SHOT_TYPES), ("camera_angle", CAMERA_ANGLES),
                             ("scene_mood_light", SCENE_MOOD_LIGHTS)):
            if key in shot and (not isinstance(shot[key], str) or shot[key] not in choices):
                raise ValueError(f"Góc {sid} có {key} chưa hỗ trợ.")
        for key in ("locked", "layered", "allow_blank"):
            if key in shot and not isinstance(shot[key], bool):
                raise ValueError(f"Góc {sid} có {key} không hợp lệ.")
        cut = shot.get("cut_before", {})
        if not isinstance(cut, dict) or cut.keys() - {"phrase"} or not isinstance(cut.get("phrase", ""), str):
            raise ValueError("Mốc cắt cần một cụm lời.")
        if shot.get("effect") not in (None, "steam", "smoke", "dust"):
            raise ValueError("Hiệu ứng chưa hỗ trợ.")
        if "vehicle" in shot:
            config = shot["vehicle"]
            if not isinstance(config, dict) or config.get("mode") not in ("tracking","exterior"):
                raise ValueError("Chọn góc xe phù hợp.")
            if "door" in config and (type(config["door"]) not in (int,float) or not 0 <= config["door"] <= 3600):
                raise ValueError("Mốc mở cửa không hợp lệ.")
            if type(config.get("speed", .15)) not in (int,float) or not 0 <= config.get("speed",.15) <= 1:
                raise ValueError("Tốc độ xe không hợp lệ.")
        if "transfer" in shot:
            transfer = shot["transfer"]
            if not isinstance(transfer, dict) or not transfer.get("from") or not transfer.get("to") or transfer["from"] == transfer["to"]:
                raise ValueError("Chọn hai nhân vật để trao đồ.")
            if type(transfer.get("time")) not in (float,int) or not 0 <= transfer["time"] <= 3600:
                raise ValueError("Mốc trao đồ không hợp lệ.")
        points = shot.get("anchors", {})
        if not isinstance(points, dict) or points.keys() - {"seat", "floor", "table", "cup", "wheel", "door"}:
            raise ValueError("Điểm neo không hợp lệ.")
        props = shot.get("props", [])
        if not isinstance(props, list) or any(not isinstance(p, str) or not p.strip() for p in props):
            raise ValueError("Danh sách đạo cụ của góc không hợp lệ.")
        for key, values in [*points.items(), *((k, shot[k]) for k in ("mask", "window", "focus") if k in shot)]:
            area = key in ("mask", "window", "focus")
            if not isinstance(values, list) or len(values) != (4 if area else 2) or any(
                    type(v) not in (int,float) or not 0 <= v <= 1 for v in values):
                raise ValueError(f"Vị trí {key} cần nằm trong khung hình.")
            if area and (values[0] >= values[2] or values[1] >= values[3]):
                raise ValueError(f"Vùng {key} không hợp lệ.")
        if "acting" in shot:
            from stickman_compositor import EXPRESSIONS
            cue = shot["acting"]
            if (not shot.get("layered") or not isinstance(cue, dict) or set(cue) != {"from", "at"}
                    or cue["from"] not in EXPRESSIONS or type(cue["at"]) not in (int, float)
                    or not 0 <= cue["at"] <= 1):
                raise ValueError("Mốc chuyển biểu cảm cần nằm trong góc quay.")
        actors = shot.get("stickman_overlay", [])
        if not isinstance(actors, list):
            raise ValueError("Danh sách nhân vật không hợp lệ.")
        for actor in actors:
            if not isinstance(actor, dict) or not actor.get("character_id"):
                raise ValueError("Thiếu nhân vật.")
            for key, resolve in (("pose", resolve_pose_name), ("prop", resolve_prop_name)):
                if key in actor and resolve(actor[key]) != actor[key]:
                    raise ValueError(f"Chưa hỗ trợ {actor[key]}. Chọn góc chi tiết hoặc tư thế khác.")
    return shots


def effective_scene(scene, shot, offset):
    result = {key: val for key, val in scene.items() if key != "shots"}
    if not result.get("highlight_words"):
        result.pop("highlight_words", None)
    for key in ("shot_type", "camera_angle", "motion", "stickman_overlay", "scene_mood_light",
                "anchors", "mask", "window", "vehicle", "effect", "transfer", "acting", "card_anim", "beat", "acting_beats"):
        if key in shot:
            result[key] = shot[key]
    result.update(_view=shot.get("view_id"), disable_virtual_subshots=True, _shot_offset=offset,
                  _shot_layered=bool(shot.get("layered")), _shot_flat=not shot.get("layered"))
    if shot.get("layered") and "phone" in shot.get("props", []):
        result["_table_prop"] = "phone"
    if "slide" in shot:
        result["_slide"] = shot["slide"]
    if result.get("shot_type") == "macro_object_only":
        result["stickman_overlay"] = []
        result.pop("active_speaker_id", None)
    return result


def shot_paths(folder, shots):
    paths = []
    for shot in validate_shots(shots):
        path = folder / shot["image"]
        if path.resolve().parent != folder.resolve():
            raise ValueError("Ảnh nằm ngoài thư mục cảnh.")
        if "slide" in shot:
            layer = folder / shot["slide"]["image"]
            if layer.resolve().parent != folder.resolve() or not layer.is_file():
                raise ValueError("Thiếu lớp chuyển động trong thư mục cảnh.")
        paths.append(path)
    return paths

def suggest_shots(scene, assets, refresh=False, landscape=False):
    """Choose a single location, then distinct views. Choices are persisted only on acceptance."""
    import re
    import unicodedata

    def terms(text):
        return set(re.findall(r"\w+", unicodedata.normalize("NFC", text.casefold()))) - {
            "tôi", "anh", "cô", "và", "bạn", "của", "trên", "ở", "vào", "đang", "một", "trong", "có", "người"
        }

    current = scene.get("shots") or []
    if current and not refresh:
        return current
    location = str(scene.get("location_id") or scene.get("location_key") or "").casefold()
    text = " ".join([scene.get("narration", ""), scene.get("visual_action", ""),
                     " ".join(scene.get("required_props") or [])])
    words = terms(text)
    for key, aliases in {"train": ("tàu", "toa tàu"), "cafe": ("cà phê", "cafe", "coffee"),
                         "office": ("văn phòng", "công sở"), "street": ("đường phố", "vỉa hè")}.items():
        if any(alias in text.casefold() for alias in aliases):
            words.add(key)
    locked = [s for s in current if s.get("locked")]
    by_id = {a["id"]: a for a in assets}
    pinned = {by_id[s["asset_id"]]["location"] for s in locked if s.get("asset_id") in by_id}
    if len(pinned) > 1 or any(s.get("asset_id") not in by_id for s in locked):
        return current
    groups = {}
    for row in assets:
        if row["state"] != "approved" or (row["width"] > row["height"]) != landscape:
            continue
        group = row["location"]
        if pinned and group not in pinned:
            continue
        score = len(words & terms(" ".join([group, row["name"], row["tags"]])))
        if group.casefold() == location or group in pinned:
            score += 100
        if score:
            groups.setdefault(group, []).append((score, row))
    if not groups:
        return current
    group = min(groups, key=lambda key: (-max(x[0] for x in groups[key]),
                                         -len({x[1]["view"] for x in groups[key]}), key))
    old_ids = {s.get("asset_id") for s in current}
    used = {s.get("view_id") or by_id.get(s.get("asset_id"), {}).get("view") for s in locked}
    choices = []
    for view in ("wide", "front", "detail", "side", "window"):
        if view in used:
            continue
        options = [(score, row) for score, row in groups[group] if row["view"] == view]
        if not options:
            continue
        _, row = min(options, key=lambda pair: (-pair[0], pair[1]["id"] in old_ids,
                                                pair[1]["uses"], pair[1].get("last_used") or "", pair[1]["id"]))
        choices.append({"id": "view_" + row["id"], "asset_id": row["id"], "view_id": view,
                        "motion": "static", "shot_type": {"wide":"wide_world", "detail":"macro_object_only"}.get(view, "medium_scene")})
    result = choices[:max(0, 3 - len(locked))] if locked else direct_shots(scene, choices)
    for index, shot in enumerate(current):
        if shot.get("locked"):
            result.insert(index, shot)
    return result or current

def direct_shots(scene, views):
    """Arrange available views by narrative beat. Keep user locks and short lines intact."""
    import re
    text = scene.get("narration", "").casefold()
    action = text + " " + scene.get("visual_action", "").casefold()
    if any(view.get("locked") for view in views) or not text:
        return views
    if re.search(r"\b(quét mã|chuyển khoản|trả tiền|thanh toán|rút tiền|mở ví)\b", action):
        order = ("wide", "detail", "front", "side")
        cues = ("quét mã|chuyển khoản|trả tiền|thanh toán|rút tiền|mở ví", "rồi|nhưng|bỗng|hóa ra|nhìn")
    elif re.search(r"\b(chạy|đi bộ|bước|nhảy|lái|di chuyển)\b", action):
        order = ("wide", "side", "window", "front")
        cues = ("chạy|đi bộ|bước|nhảy|lái", "dừng|đến|tới|cửa")
    elif re.search(r"\b(nâng|uống|cầm|đặt|lấy|nhặt|mở|rót)\b", action):
        order = ("wide", "detail", "front", "side")
        cues = ("nâng|uống|cầm|đặt|lấy|nhặt|mở|rót", "rồi|bỗng|giật mình|nhìn")
    else:
        order = ("wide", "front", "side", "window")
        cues = ("hỏi|nói|đáp", "rồi|nhưng|bỗng|trả lời")
    by_view = {s.get("view_id"): s for s in views}
    count = min(3, 1 + len(text.split()) // 3)
    plan = [dict(by_view[v]) for v in order if v in by_view][:count]
    if len(plan) < count:
        plan.extend(dict(s) for s in views if s.get("view_id") not in order)
        plan = plan[:count]
    for index, shot in enumerate(plan[1:], 1):
        match = re.search(r"\b(" + cues[index - 1] + r")\b", text)
        if match and match.start() > 0:
            phrase = match.group()
            if index == 1 and len(text[:match.start()].split()) < 2:
                following = re.search(r"\w+", text[match.end():])
                if following:
                    phrase = following.group()
            shot["cut_before"] = {"phrase": phrase}
        if shot["view_id"] == "side" and order[1] == "side":
            shot["motion"] = "pan_right"
        if shot["view_id"] == "front" and index == 2 and order[1] == "detail":
            shot["shot_type"] = "close_reaction"
    return plan


def plan_actions(scene, timing):
    """Use speech marks only for single-actor layered shots with a known prop anchor."""
    import re
    views = scene.get("shots") or []
    actors = scene.get("stickman_overlay") or []
    if (scene.get("action_tracks") or len(actors) != 1 or not views
            or any(not shot.get("layered") or shot.get("locked") or "stickman_overlay" in shot for shot in views)):
        return
    words = timing.get("speech_words") or []
    text = " ".join(w["text"].casefold() for w in words)
    if not re.search(r"\b(ly|tách|điện thoại)\b", text):
        return
    prop = "phone" if "điện thoại" in text else "coffee"
    if prop == "phone" and re.search(r"\b(ly|tách)\b", text):
        return
    if not all((view.get("anchors") or scene.get("anchors") or {}).get("cup") for view in views):
        return
    verbs = {"cầm": "grab", "nhấc": "grab", "nâng": "grab", "đặt": "release",
             "uống": "drink", "bấm": "use_phone"}
    tracks = []
    held = False
    for word in words:
        action = verbs.get(word["text"].casefold().strip(".,!?"))
        if not action:
            continue
        if action == "drink" and prop == "phone" or action == "use_phone" and prop != "phone":
            return
        if action == "grab" and held or action != "grab" and not held:
            return
        start = max(0., word["startSec"] - .2, tracks[-1]["end"] if tracks else 0.)
        end = min(timing["duration_ms"] / 1000, start + .65)
        if end - start < .32:
            return
        track = {"actor": actors[0]["character_id"], "action": action, "start": start, "end": end}
        if action == "grab":
            track["prop"] = prop
        held = action != "release"
        tracks.append(track)
    if tracks:
        scene["action_tracks"] = tracks
