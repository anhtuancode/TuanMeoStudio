"""Local editorial checks on the encoded picture, sound and resolved speech timeline."""
from __future__ import annotations

import math
import subprocess
from array import array
from pathlib import Path
from statistics import mean

from hook_linter import score_hook
from edit_styles import speech_anchors


def sample_media(path: Path, timeline: dict, *, reference=None) -> list[dict]:
    from render_short import find_binary
    from PIL import Image, ImageChops, ImageStat

    ffmpeg = find_binary("ffmpeg")
    fps = timeline.get("fps", 30)
    scenes = timeline["scenes"]
    # shortcut: low-resolution luminance samples detect motion, not object identity.
    size = 80 * 80
    def picture(source, overlay=""):
        vf = f"{overlay}fps=5,scale=80:80:flags=area,format=gray"
        return subprocess.check_output([ffmpeg, "-v", "error", "-i", str(source), "-an",
                                        "-vf", vf, "-f", "rawvideo", "pipe:1"])

    def audio(source):
        return array("h", subprocess.check_output([ffmpeg, "-v", "error", "-i", str(source),
                                                   "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"]))

    if reference:
        from concurrent.futures import ThreadPoolExecutor
        source, voice, overlay = reference
        with ThreadPoolExecutor(max_workers=2) as pool:
            rendered = pool.submit(picture, path)
            raw = pool.submit(picture, source)
            captioned = pool.submit(picture, source, overlay + ",") if overlay else raw
            pcm = audio(path)
            speech = audio(voice)
            frames, original, expected = rendered.result(), raw.result(), captioned.result()
    else:
        frames, pcm = picture(path), audio(path)

    def difference(left, right):
        a, b = (Image.frombytes("L", (80, 80), x) for x in (left, right))
        return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]

    result = []
    for scene in scenes:
        start, end = scene["start_frame"] / fps, scene["end_frame"] / fps
        first, last = round(start * 5), round(end * 5)
        samples = [frames[i*size:(i+1)*size] for i in range(first, last) if (i+1)*size <= len(frames)]
        changes = [sum(abs(x-y) for x, y in zip(a, b)) / size for a, b in zip(samples, samples[1:])]
        lo, hi = round(start*8000), round(end*8000)
        sound = pcm[lo:hi]
        rms = math.sqrt(sum(v*v for v in sound) / max(1, len(sound))) / 32768
        defects = []
        # shortcut: detect sustained blank frames and a steady test tone, not semantic content.
        if samples and sum(min(frame) >= 245 for frame in samples) >= .8 * len(samples):
            defects.append("blank_white")
        if scene.get("narration") and len(sound) >= 4000:
            crossings = [sum((x < 0) != (y < 0) for x, y in zip(block, block[1:]))
                         for block in (sound[i:i+800] for i in range(0, len(sound)-799, 800))]
            if max(crossings) > 10 and max(crossings) - min(crossings) <= 3:
                defects.append("steady_tone")
        if reference:
            misses = 0
            captions = []
            for i, frame in enumerate(samples, first):
                a, b = original[i*size:(i+1)*size], expected[i*size:(i+1)*size]
                if len(b) != size or len(a) != size:
                    misses += 1
                    continue
                error = difference(frame, b)
                misses += error > 18
                if difference(a, b) > .08:
                    # Ignore unrelated movement outside the pixels changed by the caption.
                    changed = [(x, y, z) for x, y, z in zip(a, b, frame) if abs(x-y) > 24]
                    if len(changed) >= 4:
                        captions.append(sum(abs(z-y) < abs(z-x) for x, y, z in changed) > len(changed) / 2)
            if not samples or misses >= max(1, len(samples) * .4):
                defects.append("picture_mismatch")
            if overlay and scene.get("narration") and (not captions or sum(captions) < len(captions) * .5):
                defects.append("subtitle_mismatch")
            if scene.get("narration"):
                # Compare the original speech with the mix at the same timestamps.
                pairs = list(zip(sound[::8], speech[lo:hi:8]))
                power = math.sqrt(sum(a*a for a, b in pairs) * sum(b*b for a, b in pairs))
                if not power or sum(a*b for a, b in pairs) / power < .12:
                    defects.append("voice_mismatch")
        result.append({"motion": round(mean(changes), 2) if changes else None,
                       "defects": defects,
                       "rms_db": round(20 * math.log10(max(rms, 1e-6)), 1),
                       "samples": len(samples)})
        if scene.get("shot_ids"):
            shots = []
            offset = scene["start_frame"]
            for sid, length in zip(scene["shot_ids"], scene["sub_image_frames"]):
                lo, hi = round(offset * 5 / fps), round((offset + length) * 5 / fps)
                movement = changes[max(0,lo-first):max(0,hi-first-1)]
                shots.append({"id":sid, "start_frame":offset, "frames":length,
                              "motion":round(mean(movement),2) if movement else None,
                              "short":length < .8*fps})
                offset += length
            result[-1]["shots"] = shots
    return result


def evaluate(project: dict, timeline: dict, technical: dict, samples: list[dict]) -> dict:
    """Score observable craft signals. Unsupported dimensions are omitted from the denominator."""
    scenes = timeline["scenes"]
    fps = timeline.get("fps", 30)
    source = project.get("scenes", [])
    threads = timeline.get("renderer") == "threads_gameplay"
    rows = []
    motions = []
    for idx, timing in enumerate(scenes):
        sc = source[idx] if idx < len(source) else {}
        scene_id = timing["id"]
        start, end = timing["start_frame"] / fps, timing["end_frame"] / fps
        speech = timing.get("speech_words") or []
        narration = timing.get("narration", "")
        metrics = samples[idx]
        direction = timing.get("direction") or {}
        motion = direction.get("motion") or sc.get("motion")
        motions.append(motion)
        quiet = timeline.get("pacing") == "storytelling" or direction.get("kind") == "hold" or sc.get("calm_story")
        scores = {"visual": 100, "edit": 100}
        if narration:
            scores.update(content=100, voice=100, subtitle=100, sound=100)
        if idx == 0 and narration:
            hook = score_hook(narration)
            scores["hook"] = hook["score"]
        issues = []
        changes = {}

        def flag(key, points, message, fix):
            scores[key] = max(0, scores.get(key, 100) - points)
            issues.append({"category": key, "message": message, "suggestion": fix})

        for defect in metrics.get("defects", []):
            category = {"steady_tone": "voice", "voice_mismatch": "voice",
                        "subtitle_mismatch": "subtitle"}.get(defect, "visual")
            message = {"blank_white": "Khung hình trắng kéo dài.", "steady_tone": "Âm đơn kéo dài thay lời thoại.",
                       "subtitle_mismatch": "Thiếu chữ hoặc chữ khác với lớp phụ đề.",
                       "voice_mismatch": "Giọng trong MP4 lệch so với lời đọc.",
                       "picture_mismatch": "Hình khác với cảnh đã dựng."}[defect]
            flag(category, 100, message, "Đối chiếu hình, tiếng và phụ đề với cảnh đã dựng.")
        if idx == 0 and narration:
            if hook["score"] < 75:
                issues.append({"category": "hook", "message": " ".join(hook["issues"]) or "Câu mở đầu thiếu điểm nhấn.",
                               "suggestion": "Đưa hành động hoặc câu hỏi cụ thể vào đầu câu."})
            if speech and speech[0]["startSec"] > .35:
                flag("hook", 20, "Giọng vào muộn ở đầu video.", "Rút khoảng nghỉ trước câu mở đầu.")
        if narration and metrics["rms_db"] < -32:
            flag("sound", 35, "Âm lượng cảnh thấp.", "Kiểm tra giọng đọc và mức nhạc nền.")
        if narration and timing.get("speech_timing") == "estimated":
            scores["voice"] -= 15
        if threads:
            if metrics["samples"] == 0 or timing["card_height"] > timeline["height"] * .54:
                flag("visual", 45, "Thẻ quá lớn hoặc hiển thị quá ngắn.", "Rút gọn thẻ và kiểm tra vùng an toàn.")
            if idx and timing.get("voice") == scenes[idx-1].get("voice"):
                flag("voice", 15, "Hai thẻ liền nhau dùng cùng giọng.", "Đổi giọng để phân biệt người nói.")
            if end - start < .7:
                flag("edit", 20, "Thẻ biến mất quá nhanh.", "Tăng khoảng nghỉ hoặc giảm tốc độ đọc.")
        if narration and not threads and not speech:
            flag("voice", 35, "Thiếu mốc lời thoại.", "Kiểm tra nguồn giọng đọc.")
        if narration and not threads and not timing.get("word_timestamps"):
            flag("subtitle", 35, "Thiếu phụ đề theo lời thoại.", "Kiểm tra nội dung phụ đề.")
        highlights = sc.get("speech_highlights") or sc.get("highlight_words") or []
        if speech and highlights and all("text" in word for word in speech):
            unmatched = [p for p in highlights if not speech_anchors(speech, [p])]
            if unmatched:
                flag("edit", 35 if len(unmatched) == len(highlights) else 15,
                     "Cụm nhấn không khớp lời đọc — " + ", ".join(unmatched),
                     "Tách mốc diễn xuất khỏi chữ tóm tắt trên màn hình.")
                anchors = [c.get("anchor_word") for c in sc.get("sfx_cues") or []
                           if isinstance(c, dict) and c.get("type") == "beat" and c.get("anchor_word")]
                matched = [p for p in [*highlights, *anchors] if speech_anchors(speech, [p])]
                if matched:
                    changes["speech_highlights"] = list({p.casefold(): p for p in matched}.values())
        if sc.get("visual_action") and timing.get("still_source"):
            action = sc["visual_action"].casefold()
            actors = sc.get("stickman_overlay") or []
            # A still and a camera move cannot establish that the scripted action happened.
            if narration:
                scores["content"] = min(scores["content"], 85)
            if actors and any(k in action for k in ("mọc lên", "bật nảy", "bật lên")):
                flag("visual", 25, "Cảnh yêu cầu vật thể xuất hiện nhưng chỉ có nền tĩnh và lớp nhân vật.",
                     "Kiểm tra hình trước và sau điểm biến đổi.")
            if any(k in action for k in ("cầm ", "đập mạnh", "cuộn ", "đóng mộc")) and actors and all(
                    actor.get("prop") in ("none", "", None) for actor in actors):
                flag("visual", 45, "Kịch bản có thao tác với vật thể nhưng nhân vật chưa có đạo cụ.",
                     "Kiểm tra tay, vật thể và điểm tiếp xúc trong video.")
                if len(actors) == 1 and "cầm" in action and "bản đồ" in action and "map" in " ".join(sc.get("required_props") or []).casefold():
                    changes["stickman_overlay"] = [{**actors[0], "prop": "map"}]
            if len(actors) == 1 and sc.get("subtitle_y_ratio") is None and sc.get("shot_type") == "medium_scene" and idx > 0:
                flag("subtitle", 18, "Chữ ở chân khung có thể che tay và đạo cụ của nhân vật.",
                     "Đưa chữ lên trên để thấy rõ hành động.")
                changes["subtitle_y_ratio"] = .23
            if sc.get("shot_type") == "macro_object_only" and not sc.get("drop_pin") and not sc.get("infographic_anim") and any(
                    k in action for k in ("rơi ", "cắm ", "bật ", "mọc ", "nổ ")):
                flag("visual", 35, "Hành động của vật thể chưa có lớp chuyển động riêng.",
                     "Kiểm tra chuyển động của vật thể ngoài chuyển động camera.")
                if "ghim" in action and "pin" in " ".join(sc.get("required_props") or []).casefold() and direction.get("marks"):
                    changes["drop_pin"] = True
            if any(k in action for k in ("infographic", "chuyển hóa", "ghép tên")) and not any(
                    sc.get(k) for k in ("infographic_anim", "diagram_type", "board_diagram", "board_bullets", "counter_badge")):
                flag("visual", 45, "Thiếu cấu hình minh họa cho bước biến đổi trong kịch bản.",
                     "Kiểm tra hình minh họa có thể hiện đủ các bước hay không.")
        cues = sc.get("sfx_cues") or []
        if len([e for e in timing.get("sfx_events", []) if abs(e["startSec"] - start) < .08]) > 1:
            flag("sound", 25, "Hai hiệu ứng cùng phát ở đầu cảnh.", "Chỉ giữ hiệu ứng phù hợp với hành động.")
            if sc.get("sfx") and sc["sfx"] not in {c.get("sfx") for c in cues if isinstance(c, dict)}:
                changes["sfx"] = ""
        if speech and cues and all("text" in w for w in speech):
            entries = [c for c in cues if isinstance(c, dict) and c.get("type") == "entry" and
                       c.get("sfx") in ("gavel_hit", "pencil_tick", "paper_flip", "ding_idea", "ui_click", "soft_pop")
                       and c.get("offset_sec") is None and c.get("anchor_word")]
            late = [c for c in entries if any(t > .35 for t in speech_anchors(speech, [c["anchor_word"]]))]
            if late:
                flag("sound", 25, "Hiệu ứng đầu cảnh phát sớm hơn hành động được nhắc tới.",
                     "Chuyển hiệu ứng sang mốc từ khóa.")
                changes["sfx_cues"] = [dict(c, type="beat") if c in late else dict(c) for c in cues if isinstance(c, dict)]
        if not threads and not quiet and narration and end-start >= 2 and metrics["samples"] >= 8 and metrics["motion"] < .65:
            flag("visual", 30, "Hình gần như đứng yên trong lúc đọc.", "Tạo chuyển động nhẹ vào điểm nhấn.")
            if motion in ("zoom_in", "slow_zoom_in", "zoom_out") and not sc.get("visual", {}).get("motion"):
                changes["motion"] = "punch_in" if direction.get("marks") else "arc_dolly_in"
        if not quiet and narration and idx >= 2 and motion and motions[-3:] == [motion] * 3:
            flag("edit", 30, "Ba cảnh liên tiếp dùng cùng chuyển động.", "Đổi cỡ cảnh ở đoạn này.")
            if motion in ("zoom_in", "slow_zoom_in", "zoom_out", "arc_dolly_in") and not sc.get("visual", {}).get("motion"):
                changes["motion"] = "zoom_out" if motion != "zoom_out" else "slow_zoom_in"
        for issue in technical.get("issues", []):
            if scene_id not in issue.get("scene_ids", []) and scene_id != issue.get("scene_id"):
                continue
            kind = issue["type"]
            if kind == "caption_face_risk":
                flag("subtitle", 40, "Phụ đề có thể che mặt nhân vật.", "Đưa chữ lên vùng trống phía trên.")
                if sc.get("subtitle_y_ratio") != .23:
                    changes["subtitle_y_ratio"] = .23
            elif kind == "fast_narration":
                flag("voice", 28, "Lời đọc vượt 8 tiếng mỗi giây.", "Rút câu hoặc giảm tốc độ đọc.")
            elif kind == "missing_sfx_anchor":
                flag("sound", 30, "Không tìm thấy cụm từ kích hoạt SFX.", "Chọn lại cụm từ có trong lời đọc.")
                from sfx_catalog import foley_anchor

                cues = [dict(cue) for cue in changes.get("sfx_cues", sc.get("sfx_cues") or []) if isinstance(cue, dict)]
                for cue in cues:
                    if cue.get("type") != "beat" or cue.get("anchor_word") not in issue.get("anchors", []):
                        continue
                    at = foley_anchor(cue.get("sfx", ""), speech)
                    if at is not None:
                        cue["offset_sec"] = at
                        changes["sfx_cues"] = cues
            elif kind == "extended_last_frame":
                flag("edit", 30, "Khung cuối bị giữ quá lâu.", "Dùng clip dài hơn hoặc rút lời thoại.")
            elif kind == "hook_body_redundancy":
                flag("content", 32, "Lặp ý mở đầu.", "Thay bằng ví dụ hoặc thông tin mới.")
            elif kind == "background_repetition":
                flag("visual", 15, "Bối cảnh xuất hiện nhiều lần.", "Thay đổi bố cục hoặc góc nhìn.")
            elif kind == "number_fact_mismatch":
                flag("subtitle", 45, "Con số trong phụ đề lệch lời đọc.", "Đối chiếu số liệu trước khi duyệt.")
            elif kind == "subtitle_overflow":
                flag("subtitle", 35, "Chữ vượt vùng hiển thị.", "Chia phụ đề thành cụm ngắn hơn.")
            elif kind == "empty_whiteboard":
                flag("visual", 30, "Bảng minh họa thiếu nội dung.", "Bổ sung ví dụ cho bảng.")
        if not timing.get("still_source"):
            changes.pop("motion", None)
        if sc.get("layout_type") not in (None, "", "standard"):
            # Keep safe audio/highlight repairs on whiteboard/split_screen/retro_tv; only skip camera/position overrides
            for unsafe_key in ("motion", "subtitle_y_ratio", "stickman_overlay", "drop_pin"):
                changes.pop(unsafe_key, None)
        row_score = round(mean(scores.values()))
        rows.append({"scene_id": scene_id, "start_sec": round(start, 3), "end_sec": round(end, 3),
                     "score": row_score, "scores": scores, "metrics": metrics, "issues": issues,
                     "changes": changes, "weak": bool(issues) or row_score < 80})
    weights = {"hook": 20, "content": 15, "visual": 15, "edit": 15, "voice": 15, "sound": 10, "subtitle": 10}
    categories = {key: round(mean(row["scores"][key] for row in rows if key in row["scores"]))
                  for key in weights if any(key in row["scores"] for row in rows)}
    weighted = sum(weights[k]*v for k, v in categories.items()) / sum(weights[k] for k in categories)
    weakest_visual = min(row["scores"]["visual"] for row in rows)
    # A missing key action can invalidate the payoff even when the other shots are polished.
    overall = round(.75 * weighted + .25 * weakest_visual)
    return {"score": overall, "weighted_score": round(weighted), "weakest_visual": weakest_visual,
            "categories": categories, "scenes": rows,
            "weak_scene_ids": [row["scene_id"] for row in rows if row["weak"]]}


def better_candidate(original: dict, candidate: dict, changed: dict) -> bool:
    if candidate["status"] == "failed" or len(candidate["issues"]) > len(original["issues"]):
        return False
    before_issues = {(i["type"], i.get("scene_id")) for i in original["issues"]}
    if any((i["type"], i.get("scene_id")) not in before_issues for i in candidate["issues"]):
        return False
    before, after = original["creative"], candidate["creative"]
    if after["score"] < before["score"]:
        return False
    old = {row["scene_id"]: row for row in before["scenes"]}
    new = {row["scene_id"]: row for row in after["scenes"]}
    if old.keys() != new.keys():
        return False
    return (all(new[sid]["score"] >= row["score"] for sid, row in old.items())
            and any(new[sid]["score"] > old[sid]["score"] for sid in changed))
