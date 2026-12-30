"""Local shot measurements, reference profiles and direction for the 3D stage."""
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from render_short import find_binary, media_signature


def probe(path):
    meta = json.loads(subprocess.check_output([
        find_binary("ffprobe"), "-v", "error", "-show_entries",
        "stream=codec_type,width,height:format=duration", "-of", "json", str(path)
    ], timeout=20))
    streams = meta["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    seconds = float(meta["format"]["duration"])
    if not video or not 0 < seconds <= 180 or video["width"] * video["height"] > 3840 * 2160:
        raise ValueError("Cần video tối đa 180 giây, độ phân giải tối đa 4K.")
    return seconds, any(s["codec_type"] == "audio" for s in streams)


def motion_detail(gray):
    """Estimate dominant image translation and local residuals, in sample pixels."""
    try:
        import cv2
    except ImportError:
        return {}
    moves, residuals = [], []
    for a,b in zip(gray, gray[1:]):
        flow = cv2.calcOpticalFlowFarneback(a.astype("uint8"), b.astype("uint8"), None, .5, 2, 15, 2, 5, 1.2, 0)
        shift = np.median(flow, axis=(0,1))
        moves.append(shift)
        residuals.append(np.percentile(np.linalg.norm(flow-shift,axis=2),90))
    if not moves:
        return {}
    return {"shift_px":np.round(np.sum(moves, axis=0),2).tolist(),
            "local_px":round(float(np.mean(residuals)),2)}


def measure(path, folder):
    """Sample at 12 Hz. The lower fifth is excluded from cut detection."""
    seconds, sound = probe(path)
    folder.mkdir(parents=True, exist_ok=True)
    cmd = [find_binary("ffmpeg"), "-v", "error", "-i", str(path), "-t", "180"]
    raw = subprocess.check_output(cmd + ["-an", "-vf", "fps=12,scale=144:256", "-pix_fmt", "rgb24",
                                        "-f", "rawvideo", "-"], timeout=120)
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 256, 144, 3)
    if not len(frames):
        raise ValueError("Video không có khung hình đọc được.")
    gray = frames[:, :204].mean(axis=3, dtype=np.float32)
    delta = np.zeros(len(frames))
    for i in range(1, len(frames)):
        delta[i] = np.abs(gray[i] - gray[i-1]).mean()
    cuts = [0]
    for i in range(1, len(frames)):
        nearby = np.r_[delta[max(0,i-3):i], delta[i+1:i+4]]
        if i - cuts[-1] >= 4 and delta[i] > max(3.2, 2.4 * np.median(nearby)) and delta[i] >= nearby.max():
            cuts.append(i)
    rms = []
    if sound:
        pcm = subprocess.check_output(cmd + ["-vn", "-ac", "1", "-ar", "12000", "-f", "s16le", "-"], timeout=90)
        samples = np.frombuffer(pcm, np.int16).astype(np.float32)
        rms = (np.sqrt((samples[:len(samples)//1000*1000].reshape(-1,1000)**2).mean(axis=1))/32768).tolist()
    shots = []
    for index, (a,b) in enumerate(zip(cuts, cuts[1:] + [len(frames)])):
        activity = delta[a+1:b]
        peak = a+1+int(activity.argmax()) if activity.size else a
        for pos, frame in enumerate((a,peak,b-1)):
            Image.fromarray(frames[frame]).save(folder / f"{index}-{pos}.jpg",quality=90)
        pixels = frames[a:b, :204]
        palette = pixels.mean(axis=(0,1,2)).astype(int)
        bottom = frames[a:b, 204:].mean(axis=3)
        shots.append({**motion_detail(gray[a:b]),"start":round(a/12,3),"end":round(b/12,3) if b<len(frames) else seconds,
                      "peak":round(peak/12,3),"motion":round(float(activity.mean()),2) if activity.size else 0,
                      "idle_sec":round(float((activity<1).sum())/12,2),
                      "light":round(float(gray[a:b].mean()),1),"contrast":round(float(gray[a:b].std()),1),
                      "color":"#"+"".join(f"{v:02x}" for v in palette),
                      "lower_edges":round(float(np.abs(np.diff(bottom,axis=2)).mean()),2),
                      "rms":round(float(np.mean(rms[a:b])),4) if rms[a:b] else None})
    return {"seconds":seconds,"shots":shots,"sound":sound,"version":4,
            "audio_peaks":[round(i/12,3) for i in range(1,len(rms)-1)
                           if rms[i]>max(.05,1.6*np.median(rms[max(0,i-5):i+5])) and rms[i]>max(rms[i-1],rms[i+1])]}


def profile(data):
    shots = data["shots"]
    return {"shot_sec":round(float(np.clip(np.median([s["end"]-s["start"] for s in shots]),.8,3)),2),
            "wide":any(s.get("camera")=="wide" for s in shots),
            "reaction":any(s.get("camera")=="reaction" for s in shots)}


def analyze_reference(db, path, root, name):
    from importlib.util import find_spec
    key = media_signature(path) + ("-4cv" if find_spec("cv2") else "-4")
    with db._connect() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS director_refs(id TEXT PRIMARY KEY,name TEXT,data TEXT)")
        row = conn.execute("SELECT data FROM director_refs WHERE id=?", (key,)).fetchone()
        if row:
            return json.loads(row[0])
    data = measure(path, root / key)
    data.update(id=key, name=name, profile=profile(data))
    with db._connect() as conn:
        conn.execute("INSERT OR IGNORE INTO director_refs VALUES(?,?,?)",(key,name,json.dumps(data)))
        conn.commit()
    return data


def tune(style, reports, reference):
    """Only adjust pacing when multiple published clips share the same reference."""
    sample = [r for r in reports if r.get("features",{}).get("director_ref")==reference
              and not r.get("estimated") and (r.get("metrics",{}).get("views") or 0)>=100
              and r.get("hook_drop_3s") is not None]
    if len(sample)<3 or np.median([r["hook_drop_3s"] for r in sample])<20:
        return style
    return {**style,"shot_sec":round(max(.8,style["shot_sec"]*.9),2),"reaction":True}


def direct(project, style):
    """Snapshot the reference rules so subsequent edits to a library entry stay local."""
    from stage3d import normalize
    from stage_qa import validate_scene
    target = float(style["shot_sec"])
    if not .8 <= target <= 3:
        raise ValueError("Nhịp shot ngoài giới hạn.")
    rules = {"shot_sec":target,"wide":bool(style["wide"]),"reaction":bool(style["reaction"])}
    project["pipeline"]["stage3d"]["director"] = rules
    previous = None
    for index, scene in enumerate(project["scenes"]):
        spec = scene["stage3d"]
        act = spec["actions"][0]
        kind = act.get("interaction") or act.get("motion")
        if spec.get("camera_locked"):
            continue
        text = normalize(scene["narration"])
        if kind == "take_phone" and "tra tien" in text:
            spec["location"] = "checkout"
            act.pop("seated",None)
            act["label"] = "Thanh toán"
        if kind == "scroll" and "tiet kiem" in text:
            act["label"] = "Tiết kiệm"
            spec["acting"][0]["mood"] = 29
        elif kind == "scroll" and "so du" in text:
            act["label"] = "Số dư"
        elif kind == "wallet" and "hoa don" in text:
            act["label"] = "Hóa đơn"
            act.pop("empty",None)
            spec["acting"][0]["mood"] = 3
            spec["move"] = "dolly_in"
        elif kind == "wallet" and index and act.get("empty"):
            spec["acting"][0]["mood"] = 3
            spec["move"] = "dolly_in"
        if kind == "drink" and "cuoi" in text:
            spec["acting"][0]["mood"] = 3
        if kind == "explain" and previous == kind and not spec.get("comparison"):
            act["motion"] = "think"
            kind = "think"
        spec["director"] = rules
        if spec.get("comparison"):
            spec["camera"] = [3,1,2][index%3]
        elif kind in {"walk","run"}:
            spec["camera"] = 14 if rules["wide"] else 0
        elif kind in {"scan","scroll","take_phone"}:
            spec["camera"] = 6 if kind=="scroll" else 3
        elif kind in {"wallet","drink","chair"}:
            spec["camera"] = 3 if not index else 1 if kind=="chair" else 2
        elif kind in {"startle","laugh","sigh"}:
            spec["camera"] = 13 if rules["reaction"] else 3
        elif len(spec["actors"])==1:
            spec["camera"] = 9 if index%2 else 0
        if kind == "scroll" and previous in {"scan","scroll"}:
            spec["camera"] = 3
        if kind == "laugh":
            spec["move"] = "dolly_in"
            if previous == "wallet":
                spec["camera"] = 5
        validate_scene(spec)
        previous = kind


def camera_cuts(spec, frames):
    rules = spec["director"]
    first = spec["camera"]
    kind = spec["actions"][0].get("interaction")
    cuts = [(0,first)]
    if frames < max(36,round(rules["shot_sec"]*30*.9)):
        return cuts
    if spec.get("comparison"):
        second = 2 if first!=2 else 1
    elif kind in {"scan","take_phone","scroll"}:
        second = 6 if first!=6 else 3
    elif len(spec["actors"])==2:
        second = 0
    elif kind in {"drink","wallet"} and rules["reaction"]:
        second = 13
    elif spec["actions"][0].get("motion") in {"walk","run"}:
        second = 3
    else:
        second = 3 if first!=3 else 0
    if second != first:
        cuts.append((round(frames*.54),second))
    return cuts


def preview_cameras(spec, narration):
    """Estimate duration before the voice track exists. Actual timing uses the recorded voice."""
    if not spec.get("director") or spec.get("camera_locked"):
        return [spec["camera"]]
    frames = max(33,round(len(narration.split())*30/5))
    return [spec.get("shot_cameras",{}).get(str(i),camera)
            for i,(_,camera) in enumerate(camera_cuts(spec,frames))]


def repair_cameras(clips):
    """Change only automatic shots when three consecutive cameras would repeat."""
    for i in range(2,len(clips)):
        clip = clips[i]
        if not clip.get("director") or clip.get("camera_locked") or clip.get("manual_camera"):
            continue
        if clip["camera"] == clips[i-1]["camera"] == clips[i-2]["camera"]:
            clip["camera"] = 3 if clip["camera"] != 3 else 1


def audit(clips, timeline, video, folder):
    """Report observed activity separately from authored camera and action data."""
    actual = measure(video, folder)
    cameras = [c["camera"] for c in clips]
    expected = np.cumsum([5]+[c["frames"] for c in clips[:-1]])[1:]/30
    observed = [s["start"] for s in actual["shots"][1:]]
    matched = sum(any(abs(t-s)<=.11 for s in observed) for t in expected)
    flags = []
    for i in range(2,len(clips)):
        if cameras[i]==cameras[i-1]==cameras[i-2]:
            flags.append(f"Shot {i+1} lặp góc máy ba lần.")
    for shot in actual["shots"]:
        if shot["idle_sec"]>1 and shot["motion"]<1:
            flags.append(f"Hình ít thay đổi ở {shot['start']}s.")
    rules = next(c["director"] for c in clips if c.get("director"))
    median = float(np.median([c["frames"] for c in clips]))/30
    return {"cameras":cameras,"measured_shots":len(actual["shots"]),"matched":matched,
            "planned_shots":len(clips),"flags":flags,"target_sec":rules["shot_sec"],
            "median_sec":round(median,2),"motion":[s["motion"] for s in actual["shots"]],
            "shot_map":[{"scene":s["id"],"cameras":[c["camera"] for i,c in enumerate(clips)
                         if s["start_frame"]<=5+sum(x["frames"] for x in clips[:i])<s["end_frame"]]}
                        for s in timeline["scenes"]]}
