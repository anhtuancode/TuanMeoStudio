"""Locked Vietnamese scripts and local, data-driven 2D direction."""
import re
from pathlib import Path


def parse_script(text):
    """Keep the source text separately so the editor can recover all original directions."""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if re.match(r"^cảnh\s+\d+\s*\|", line, re.I):
            rows.append({"source_header": line})
        field = re.match(r"^(narration(?:\s*\([^)]*\))?|subtitle_text|overlay_labels|visual_action|shot_type|pose|expression|location_key|beat|highlight_words|required_props)\s*:\s*(.+)$", line, re.I)
        if not field:
            continue
        key, value = field.groups()
        key = key.casefold().split()[0]
        if not rows or key == "narration" and "narration" in rows[-1]:
            rows.append({})
        rows[-1][key] = value.strip()
    if not rows:
        return [{"narration":line.strip()} for line in text.splitlines() if line.strip()]
    if any(not row.get("narration") for row in rows):
        raise ValueError("Mỗi cảnh cần một dòng narration.")
    return rows


def locked_project(text, rows=None):
    from shots import local_project
    rows = rows or parse_script(text)
    if not rows or len(rows)>60 or any(not isinstance(s.get("narration"),str) or not s["narration"].strip() for s in rows):
        raise ValueError("Cần 1–60 cảnh có lời thoại.")
    lines = [s["narration"] for s in rows]
    project = local_project(lines[0][:100], lines)
    project["pipeline"]["locked_2d"] = True
    project["source_script"] = text
    for sc,row in zip(project["scenes"],rows):
        sc["source_direction"] = row
        sc["subtitle_text"] = row.get("subtitle_text") or sc["narration"]
        if isinstance(row.get("highlight_words"),list):
            sc["highlight_words"] = row["highlight_words"]
    return project


def prices(scene):
    src = scene["source_direction"]
    labels = src.get("overlay_labels", "")
    text = str(labels) + " " + scene["subtitle_text"]
    return list(dict.fromkeys(int(n) for n in re.findall(r"(?<![\d.,])([1-9]\d{0,4})\s*[kK]\b", text)))


def tools_for(scene, menu):
    text = (scene["narration"] + " " + scene["subtitle_text"]).casefold()
    src = scene["source_direction"]
    labels = str(src.get("overlay_labels", "")).casefold()
    values = prices(scene)
    if menu:
        if "chim mồi" in text:
            return "decoy",menu
        if "che" in text and "ly" in text:
            return "hide",menu
        if "ly nhỏ" in text and ("lỗ" in text or "chi" in text):
            return "difference",[menu[0],menu[-1]]
        if "ly" in text and "thêm" in text and "chốt" in text:
            return "upgrade",menu[1:]
        if "ly" in text or "uống" in text:
            return "menu",menu
    if "shop a" in labels and "shop b" in labels and len(values)==2:
        return "shops",values
    if "tuần trước" in labels and len(values)==3:
        return "history",values
    if "mỏ neo" in text and values:
        return "anchor",values[:1]
    if values and ("mua ngay" in labels or "chốt đơn" in text):
        return "tap",values[:1]
    if len(values)==2 and "áo" in text:
        return "sale",values
    if len(values)==1 and "phần trăm" in text:
        return "final_price",values
    return None,[]


def plan(project):
    scenes = project["scenes"]
    menu = next((prices(s) for s in scenes if len(prices(s))==3 and "ly" in s["narration"].casefold()), [])
    result = []
    for i,sc in enumerate(scenes):
        kind,values = tools_for(sc,menu)
        if not kind:
            result.append(None)
            continue
        if kind in ("upgrade","difference"):
            amounts = prices(sc)
            if amounts and amounts[0]!=values[1]-values[0]:
                raise ValueError(f"{sc['id']} · Chênh lệch giá không khớp lời thoại.")
        if kind == "sale":
            percent = re.search(r"(\d+)\s*%", sc["subtitle_text"])
            if values[1] > values[0] or (percent and round(100 * (1 - values[1] / values[0])) != int(percent[1])):
                raise ValueError(f"{sc['id']} · Tỷ lệ giảm giá không khớp.")
        result.append({"kind":"az_"+kind,"values":values,"hook":i==0,
                       "location":"cafe" if menu else "supermarket",
                       "expression":"shocked" if i==0 else "angry_purple" if kind in ("difference","anchor") else "happy" if kind in ("upgrade","tap") else "suspicious",
                       "actor":"pair" if kind=="upgrade" else "host",
                       "product":"cup" if menu else "shirt",
                       "motion":"reveal" if kind=="menu" and i>0 else "focus"})
    return result


def prepare(project, folder):
    from director_2d import direct
    from locations_2d import cached_location_png
    from localization import ensure_localizations
    from shots import validate_shots
    cards = plan(project)
    scenes = project["scenes"]
    if not any(cards):
        direct(project,folder)
        return
    for i,(scene,cfg) in enumerate(zip(scenes,cards)):
        loc = cfg["location"] if cfg else "supermarket"
        view = ("wide","counter_or_desk","over_shoulder","window_side")[i%4]
        image = cached_location_png(folder,loc,view,"cool_studio",blur_radius=6).name
        shot = dict(id="detail",image=image,motion="static")
        if cfg:
            shot.update(shot_type="macro_object_only",card_anim=cfg)
        else:
            shot.update(shot_type="medium_scene",layered=True,stickman_overlay=[
                dict(character_id="host",pose="standing",expression="wink",facing="front")])
        scene.update(shots=validate_shots([shot]),macro_spotlight=False,
                     auto_foley_sfx=False,subtitle_y_ratio=.755,lock_subtitle_axis=True)
    ensure_localizations(project)
