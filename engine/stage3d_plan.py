"""Split narration into camera cuts while preserving the action clock."""
from copy import deepcopy
from stage3d import PLACES, PAIR
from cafe_studio import FPS, caption_groups


def plan_stage(scenes, durations):
    clips, events, captions, timeline = [], [], [], []
    start = 0
    for scene, seconds in zip(scenes, durations, strict=True):
        spec = deepcopy(scene["stage3d"])
        frames = max(2, round(seconds * FPS))
        actors = spec["actors"]
        if spec["location"] not in PLACES or not actors or any(type(i) is not int or not 0 <= i < 16 for i in actors):
            raise ValueError("Nhân vật hoặc bối cảnh không hợp lệ.")
        if not 0 <= spec["camera"] < 15 or len(actors) != len(spec["actions"]):
            raise ValueError("Thiếu hành động hoặc góc máy không hợp lệ.")
        action = spec["actions"][0]
        kind = action.get("interaction")
        if kind in PAIR and len(actors) != 2:
            raise ValueError("Tương tác cần hai nhân vật.")
        if action.get("motion") in ("walk","run"):
            spec["move"] = "tracking"
        spec["acting"][0]["voice"] = int(bool(scene.get("spoken_by_actor")))
        cuts = [(0,spec["camera"])]
        if spec.get("director") and not spec.get("camera_locked"):
            from director_lab import camera_cuts
            cuts = camera_cuts(spec,frames)
        elif frames >= 48 and not spec.get("camera_locked") and not spec.get("comparison"):
            if kind in ("scan","scroll","take_phone"):
                cuts = [(0,3),(round(frames*.4),6),(round(frames*.76),3)]
            elif kind in PAIR:
                cuts = [(0,12),(round(frames*.36),0)]
            elif kind in ("drink","eat","call","wallet"):
                cuts = [(0,0),(round(frames*.26),3)]
            elif not kind and spec["camera"] == 0 and not spec.get("move"):
                cuts = [(0,0),(round(frames*.48),13)]
        for j,(a,camera) in enumerate(cuts):
            b = cuts[j+1][0] if j+1<len(cuts) else frames
            override = spec.get("shot_cameras",{}).get(str(j)) if spec.get("director") and not spec.get("camera_locked") else None
            clip = {**spec,"camera":camera if override is None else override,"frames":b-a,
                    "from":a/(frames-1),"to":(b-1)/(frames-1)}
            clip.pop("shot_cameras",None)
            if override is not None:
                clip["manual_camera"] = True
            clips.append(clip)
        if kind in ("scan","cash","card","delivery","drink","unbox"):
            events.append((start+round(frames*.52), 840 if kind in ("scan","card") else 260,.08))
        words = (scene.get("subtitle_text") or scene["narration"]).split()
        if not words:
            raise ValueError("Cảnh trống.")
        offset = 0
        for group in caption_groups(words):
            a = start+round(frames*offset/len(words))
            offset += len(group)
            b = start+round(frames*offset/len(words))
            if b>a:
                captions.append((a+5,b+5," ".join(group)))
        timeline.append({"id":scene["id"],"start_frame":start+5,"end_frame":start+frames+5,
                         "narration":scene["narration"],"subtitle_text":" ".join(words),"stage3d":spec,
                         "pause_after_ms":scene.get("pause_after_ms",0)})
        start+=frames
    if any(c.get("director") for c in clips):
        from director_lab import repair_cameras
        repair_cameras(clips)
    return clips,events,captions,{"fps":FPS,"total_frames":start+5,"scenes":timeline}
