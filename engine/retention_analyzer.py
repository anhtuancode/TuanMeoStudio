#!/usr/bin/env python3
"""Offline YouTube Studio retention.csv analyzer mapped to project.json scenes (stdlib only, $0)."""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
from bisect import bisect_left
from pathlib import Path
from typing import Any


def _parse_number(cell: str) -> float | None:
    s = str(cell or "").strip().replace("%", "").replace(" ", "")
    if not s:
        return None
    if ":" in s:
        parts = s.split(":")
        if len(parts) not in (2, 3):
            return None
        try:
            return sum(float(v) * 60**i for i, v in enumerate(reversed(parts)))
        except ValueError:
            return None
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    elif "," in s:
        s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def parse_retention_csv(csv_path: Path) -> tuple[list[tuple[float, float]], bool]:
    return parse_retention_text(Path(csv_path).read_text(encoding="utf-8-sig"))


def parse_retention_text(text: str, *, strict: bool = False) -> tuple[list[tuple[float, float]], bool]:
    rows: list[tuple[float, float]] = []
    header_is_pct: bool | None = None
    text = text.lstrip("\ufeff")
    delimiter = ";" if ";" in text.partition("\n")[0] else ","
    for row in csv.reader(io.StringIO(text), delimiter=delimiter):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) < 2:
            raise ValueError("CSV cần hai cột thời gian và tỷ lệ giữ chân.")
        x, y = map(_parse_number, row[:2])
        if x is None and not rows and header_is_pct is None:
            axis = row[0].lower()
            if any(k in axis for k in ("%", "percent", "position", "vị trí", "phần trăm")):
                header_is_pct = True
            elif any(k in axis for k in ("second", "time", "giây", "sec", "thời gian")):
                header_is_pct = False
            if strict and (header_is_pct is None or not any(
                k in row[1].lower() for k in ("retention", "giữ chân", "giữ người", "percentage", "%")
            )):
                raise ValueError("Chọn CSV giữ chân có cột thời gian hoặc vị trí và tỷ lệ giữ chân.")
            continue
        if x is None or y is None or not all(math.isfinite(v) and v >= 0 for v in (x, y)) or y > 10000:
            raise ValueError("CSV chứa mốc thời gian hoặc tỷ lệ giữ chân không hợp lệ.")
        rows.append((x, y))
    rows.sort()
    if len(rows) < 2 or any(a[0] == b[0] for a, b in zip(rows, rows[1:])):
        raise ValueError("Cần ít nhất hai mốc thời gian khác nhau, không trùng lặp.")
    if strict and header_is_pct is None:
        raise ValueError("CSV cần tiêu đề cột để xác định đơn vị thời gian.")
    return rows, header_is_pct if header_is_pct is not None else rows[-1][0] <= 100.5


def _build_scene_windows(
    project: dict[str, Any],
    project_path: Path | None,
    duration_override: float | None = None,
    *, timeline_path: Path | None = None,
) -> tuple[list[dict[str, Any]], float, bool]:
    """Resolve (start_sec, end_sec) for each scene from resolved_timeline.json or project.json."""
    scenes = project.get("scenes") if isinstance(project.get("scenes"), list) else []
    if not scenes:
        raise ValueError("project.json không có danh sách scenes.")

    if project_path is not None and duration_override is None:
        proj_dir = project_path.parent
        paths = [timeline_path] if timeline_path else [
            proj_dir / ".build_tmp/vi/resolved_timeline.json", proj_dir / ".build_tmp/resolved_timeline.json"
        ]
        for tl_path in paths:
            if tl_path.is_file():
                try:
                    tl = json.loads(tl_path.read_text(encoding="utf-8-sig"))
                    fps = float(tl.get("fps") or 30.0)
                    tl_scenes = tl.get("scenes") or []
                    if tl_scenes:
                        out = []
                        for i, s in enumerate(tl_scenes):
                            sc_src = scenes[i] if i < len(scenes) else {}
                            out.append(
                                {
                                    "scene_id": str(s.get("id") or sc_src.get("id") or f"scene_{i + 1:02d}"),
                                    "start_sec": round(float(s.get("start_frame", 0)) / fps, 3),
                                    "end_sec": round(float(s.get("end_frame", 0)) / fps, 3),
                                    "narration": str(s.get("narration") or sc_src.get("narration") or "").strip(),
                                }
                            )
                        for window, scene in zip(out, tl_scenes):
                            ids = scene.get("shot_ids") or []
                            sizes = scene.get("sub_image_frames") or []
                            start, end = scene.get("start_frame",0), scene.get("end_frame",0)
                            if len(ids) < 2 or len(ids) != len(sizes) or any(
                                    type(n) is not int or n <= 0 for n in sizes) or sum(sizes[:-1]) >= end-start:
                                continue
                            shots = []
                            for i, (sid, n) in enumerate(zip(ids, sizes)):
                                stop = end if i == len(ids)-1 else start+n
                                shots.append({"id":sid, "start_sec":round(start/fps,3), "end_sec":round(stop/fps,3)})
                                start = stop
                            window["shots"] = shots
                        total = max(out[-1]["end_sec"], float(tl.get("total_frames", 0)) / fps)
                        if total > 0 and all(0 <= w["start_sec"] < w["end_sec"] <= total for w in out):
                            return out, round(total, 3), False
                except (OSError, ValueError, ZeroDivisionError):
                    pass

    explicit_durs = [float(s.get("durationSec") or 0.0) for s in scenes]
    if all(d > 0 for d in explicit_durs):
        weights = explicit_durs
        total = float(duration_override) if duration_override else sum(weights)
    else:
        word_counts = [max(1, len(str(s.get("narration") or "").split())) for s in scenes]
        weights = [float(w) for w in word_counts]
        meta = project.get("meta") if isinstance(project.get("meta"), dict) else {}
        total = float(
            duration_override
            or meta.get("durationSec")
            or meta.get("targetDurationSec")
            or meta.get("target_duration")
            or 45.0
        )

    w_sum = max(1e-9, sum(weights))
    cursor = 0.0
    windows: list[dict[str, Any]] = []
    for i, (sc, w) in enumerate(zip(scenes, weights)):
        dur = total * (w / w_sum)
        windows.append(
            {
                "scene_id": str(sc.get("id") or f"scene_{i + 1:02d}"),
                "start_sec": round(cursor, 3),
                "end_sec": round(cursor + dur, 3),
                "narration": str(sc.get("narration") or "").strip(),
            }
        )
        cursor += dur
    return windows, round(total, 3), True


def retention_snapshot(project_dir: Path, lang: str | None, video_sha: str = "") -> dict[str, Any]:
    from localization import output_paths

    path = project_dir / "project.json"
    project = json.loads(path.read_text(encoding="utf-8-sig"))
    meta = project.get("meta") or {}
    paths = output_paths(project_dir, lang)
    if lang == "vi" and not paths["video"].is_file():
        paths = output_paths(project_dir, None)
    qa = {}
    if paths["qa_report"].is_file():
        qa = json.loads(paths["qa_report"].read_text(encoding="utf-8-sig"))
    if video_sha:
        if qa.get("video_sha256") != video_sha:
            raise ValueError("Bản render hiện tại khác bản đã đăng hoặc thiếu mã kiểm tra QA.")
    timeline = paths["timeline"]
    windows, total, estimated = _build_scene_windows(project, path, timeline_path=timeline)
    if not math.isfinite(total) or total <= 0 or any(
        w["end_sec"] <= w["start_sec"] for w in windows
    ):
        raise ValueError("Thời lượng video không hợp lệ.")
    scenes = project["scenes"]
    loc = (project.get("localizations") or {}).get(lang or "vi") or {}
    features = {
        "hook_type": project.get("hook_type") or "",
        "director_skill": project.get("director_skill") or "",
        "edit_style": project.get("edit_style") or "",
        "voice": loc.get("voice") or meta.get("voice") or "",
        "voice_rate": loc.get("voiceRate") or meta.get("voiceRate") or "",
        "scene_count": len(windows),
        "avg_scene_sec": round(total / len(windows), 2),
        "sfx_count": sum(len(sc.get("sfx_cues") or []) or int(bool(sc.get("sfx") and sc["sfx"] != "none")) for sc in scenes),
        "creative_score": (qa.get("creative") or {}).get("score"),
    }
    director = project.get("pipeline",{}).get("stage3d",{}).get("reference")
    if director:
        features["director_ref"] = director
    if timeline.is_file() and not estimated:
        resolved = json.loads(timeline.read_text(encoding="utf-8-sig"))
        # A voice-only cache hit may replace the timeline. Use the encoded QA measurements.
        fps = resolved.get("fps") or 30
        measured = {row["scene_id"]:row.get("metrics",{}).get("shots",[])
                    for row in (qa.get("creative") or {}).get("scenes",[]) if row.get("scene_id")}
        for window in windows:
            shots = measured.get(window["scene_id"], [])
            if len(shots) < 2 or window.get("shots"):
                continue
            cuts = [round(shot["start_frame"]/fps,3) for shot in shots]
            if cuts[0] != window["start_sec"] or cuts[-1] >= window["end_sec"]:
                continue
            window["shots"] = [{"id":shot["id"],"start_sec":start,"end_sec":stop}
                               for shot,start,stop in zip(shots,cuts,cuts[1:]+[window["end_sec"]])]
        if any("sfx_events" in scene for scene in resolved.get("scenes", [])):
            features["sfx_count"] = sum(len(s.get("sfx_events") or []) for s in resolved["scenes"])
    return {
        "windows": windows, "total": total,
        "features": features,
        "estimated": estimated,
        "style": project.get("style_ref") or meta.get("style") or "",
        "topic": meta.get("niche") or meta.get("category") or "",
    }


def _interpolate(points: list[tuple[float, float]], target_sec: float) -> float:
    if target_sec <= points[0][0]:
        return points[0][1]
    if target_sec >= points[-1][0]:
        return points[-1][1]
    i = bisect_left(points, (target_sec,))
    x0, y0 = points[i - 1]
    x1, y1 = points[i]
    return y0 + (y1 - y0) * (target_sec - x0) / (x1 - x0)


def feedback_for_script(reports: list[dict], style: str, duration: int, idea: str) -> dict:
    """Use comparable uploaded videos without cross-channel pooling."""
    from statistics import median

    rows = [r for r in reports if r.get("style") == style and not r.get("estimated")
            and r.get("channel_id") and abs((r.get("duration_sec") or 0) - duration) <= duration * .20]
    if len({r["channel_id"] for r in rows}) != 1:
        return {}
    topics = {r.get("topic") for r in rows if r.get("topic")}
    if len(topics) > 1:
        rows = [r for r in rows if r.get("topic") and r["topic"].casefold() in idea.casefold()]
    if len(rows) < 3 or len({r.get("topic") for r in rows if r.get("topic")}) > 1:
        return {}
    if any((r.get("metrics") or {}).get("views") is not None for r in rows):
        rows = [r for r in rows if (r.get("metrics") or {}).get("views", 0) >= 100]
        if len(rows) < 3:
            return {}
    # shortcut: use medians for comparable videos, without estimating causality from small samples.
    first = round(median(r["hook_retention_3s"] for r in rows), 1)
    last = round(median(r["end_pct"] for r in rows), 1)
    groups = {}
    use_choice = all((row.get("metrics") or {}).get("chose_to_view") is not None for row in rows)
    for row in rows:
        kind = (row.get("features") or {}).get("hook_type")
        if kind:
            groups.setdefault(kind, []).append(row["metrics"]["chose_to_view"] if use_choice else row["hook_retention_3s"])
    medians = {k: median(values) for k, values in groups.items() if len(values) >= 3}
    best = max(medians, key=medians.get) if len(medians) > 1 and max(medians.values()) - min(medians.values()) >= 5 else ""
    advice = "Đưa tình huống cụ thể vào ba giây đầu." if first < 75 else (
        "Đưa câu trả lời lên sớm và rút phần giải thích trùng ý." if first - last >= 20
        else "Giữ nhịp kể, thử một tình huống mới cùng chủ đề.")
    return {"sample_size": len(rows), "hook_retention_3s": first, "end_pct": last,
            "hook_type": best, "hook_metric": "chose_to_view" if use_choice else "hook_retention_3s", "advice": advice}


def _find_scene(windows: list[dict[str, Any]], sec: float) -> dict[str, Any]:
    for w in windows:
        if w["start_sec"] <= sec <= w["end_sec"]:
            return w
    return windows[-1] if sec > windows[-1]["end_sec"] else windows[0]


def analyze_retention(
    csv_path: Path,
    project_path: Path,
    *,
    duration_sec: float | None = None,
) -> dict[str, Any]:
    """Analyze YouTube Studio retention CSV mapped onto project.json scenes."""
    csv_p = Path(csv_path)
    proj_p = Path(project_path)
    project = json.loads(proj_p.read_text(encoding="utf-8-sig"))
    raw_points, is_pct_axis = parse_retention_csv(csv_p)
    windows, total_sec, _ = _build_scene_windows(project, proj_p, duration_override=duration_sec)

    return analyze_points(raw_points, is_pct_axis, windows, total_sec)


def analyze_points(raw_points, is_pct_axis, windows, total_sec, *, strict=False):
    if strict:
        # shortcut: Allow rounding at the ends, reject sparse exports until per-scene coverage is available.
        end = 100 if is_pct_axis else total_sec
        if raw_points[0][0] > end * 0.01 or abs(raw_points[-1][0] - end) > end * 0.02:
            raise ValueError("CSV cần bao phủ toàn video và khớp thời lượng bản đã đăng.")
        if any(b[0] - a[0] > end * 0.25 for a, b in zip(raw_points, raw_points[1:])):
            raise ValueError("CSV có khoảng trống quá lớn để phân tích từng cảnh.")
    points = [(x * total_sec / 100, y) for x, y in raw_points] if is_pct_axis else raw_points

    start_pct = points[0][1]
    curve = [(0, start_pct), *[(t, y) for t, y in points if 0 < t < total_sec],
             (total_sec, _interpolate(points, total_sec))]
    average = sum((b-a)*(v+u)/2 for (a, u), (b, v) in zip(curve, curve[1:])) / total_sec
    hook_3s = round(_interpolate(points, min(3.0, total_sec)), 2)
    hook_drop_3s = round(start_pct - hook_3s, 2)
    hook_leak = hook_drop_3s > 30.0

    # Biggest single-step drop cliff after the opening 3s hook (falls back to all segments if <= 3s video)
    best_cliff: dict[str, Any] | None = None
    post_hook_pairs = [(p0, p1) for p0, p1 in zip(points, points[1:]) if p0[0] >= min(3.0, total_sec * 0.99)]
    scan_pairs = post_hook_pairs if post_hook_pairs else list(zip(points, points[1:]))
    for (t0, y0), (t1, y1) in scan_pairs:
        drop = round(y0 - y1, 2)
        if best_cliff is None or drop > best_cliff["drop_pct"]:
            sc = _find_scene(windows, (t0 + t1) / 2.0)
            best_cliff = {
                "scene_id": sc["scene_id"],
                "narration": sc["narration"],
                "start_sec": round(t0, 2),
                "end_sec": round(t1, 2),
                "from_pct": round(y0, 2),
                "to_pct": round(y1, 2),
                "drop_pct": drop,
            }

    scene_breakdown: list[dict[str, Any]] = []
    for w in windows:
        r_start = round(_interpolate(points, w["start_sec"]), 2)
        r_end = round(_interpolate(points, w["end_sec"]), 2)
        scene_breakdown.append(
            {
                "scene_id": w["scene_id"],
                "start_sec": round(w["start_sec"], 2),
                "end_sec": round(w["end_sec"], 2),
                "retention_start": r_start,
                "retention_end": r_end,
                "drop_pct": round(r_start - r_end, 2),
                "narration": w["narration"],
            }
        )

    for scene, window in zip(scene_breakdown, windows):
        shots = window.get("shots") or []
        if shots:
            scene["shots"] = []
            for shot in shots:
                lo, hi = shot["start_sec"], shot["end_sec"]
                # shortcut: only report shot-level loss with enough actual samples.
                if sum(lo <= t <= hi for t, _ in points) < 2:
                    continue
                delta = _interpolate(points, lo) - _interpolate(points, hi)
                scene["shots"].append({**shot, "drop_pct":round(delta, 2)})

    for i, scene in enumerate(scene_breakdown):
        drop = scene["drop_pct"]
        words = scene["narration"].split()
        if drop < 0:
            tip = "Thử dùng chi tiết ở cảnh này làm câu mở đầu. Kiểm tra đoạn người xem tua lại."
        elif drop < 5:
            tip = "Giữ nhịp kể và cách chuyển ý hiện tại."
        elif i == 0:
            tip = "Đưa kết quả hoặc câu hỏi chính lên câu đầu. Bỏ lời chào và phần dẫn nhập."
        elif i == len(scene_breakdown) - 1:
            tip = "Chốt câu trả lời trước lời kêu gọi. Rút phần kết còn một câu."
        else:
            tip = "Mở cảnh bằng hành động hoặc ví dụ cụ thể. Cắt câu lặp ý với cảnh trước."
        if drop >= 5 and len(words) > 12:
            tip += f" Thử rút lời thoại từ {len(words)} xuống khoảng {round(len(words) * 0.8)} từ."
        scene["suggestion"] = tip
    priority = max(scene_breakdown, key=lambda s: s["drop_pct"])
    priority_id = priority["scene_id"] if priority["drop_pct"] >= 5 else None
    if hook_leak:
        priority_id = scene_breakdown[0]["scene_id"]
        scene_breakdown[0]["suggestion"] = "Trong 3 giây đầu, nói thẳng kết quả hoặc câu hỏi chính. Bỏ lời chào."
    elif best_cliff and best_cliff["drop_pct"] >= 8:
        cliff_scene = next(s for s in scene_breakdown if s["scene_id"] == best_cliff["scene_id"])
        start, end = best_cliff["start_sec"], best_cliff["end_sec"]
        cliff_scene["suggestion"] = (
            f"Giảm {best_cliff['drop_pct']:g} điểm % ở đoạn {start:g}–{end:g}s. "
            "Thử chuyển thông tin chính lên trước đoạn này và cắt câu giải thích trùng ý."
        )
        priority_id = cliff_scene["scene_id"]

    # Exactly ONE priority fix for the next episode
    if hook_leak:
        hook_nar = windows[0]["narration"]
        one_fix = (
            f"Ưu tiên số 1 — Sửa Hook {windows[0]['scene_id']} (0–3s): "
            f"mất {hook_drop_3s:.1f}% người xem ngay đầu (còn {hook_3s:.1f}%). "
            f"Rút gọn câu '{hook_nar[:80]}' để ném thẳng nghịch lý/con số trong 8 từ đầu tiên."
        )
    elif best_cliff and best_cliff["drop_pct"] >= 8.0:
        one_fix = (
            f"Ưu tiên số 1 — Cắt/viết lại {best_cliff['scene_id']} "
            f"({best_cliff['start_sec']:.1f}s–{best_cliff['end_sec']:.1f}s): "
            f"rơi mạnh -{best_cliff['drop_pct']:.1f}% ngay lúc đọc '{best_cliff['narration'][:80]}'. "
            "Tăng nhịp hình/đổi góc máy hoặc rút ngắn đoạn giải thích tại đây."
        )
    else:
        # shortcut: dùng ngưỡng chung khi chưa có dữ liệu chuẩn theo kênh và độ dài.
        end_pct = _interpolate(points, total_sec)
        body_loss = hook_3s - end_pct
        if body_loss >= 20:
            # So sánh cùng độ dài cửa sổ, tránh ưu tiên cảnh dài hoặc CSV lấy mẫu dày.
            span = min(5.0, total_sec - 3.0)
            starts = {3.0, total_sec - span}
            for t, _ in points:
                starts.update(x for x in (t, t - span) if 3 <= x <= total_sec - span)
            def loss(t):
                return _interpolate(points, t) - _interpolate(points, t + span)
            start = max(sorted(starts), key=lambda t: round(loss(t), 2))
            priority_id = _find_scene(windows, start + span / 2)["scene_id"]
            one_fix = (
                f"Ưu tiên số 1 — Sau giây thứ 3, tỷ lệ giữ chân giảm tổng cộng {body_loss:.1f} điểm % "
                f"(còn {end_pct:.1f}% ở cuối). Xem lại đoạn {start:.1f}–{start + span:.1f}s "
                f"quanh {priority_id}, giảm {loss(start):.1f} điểm %. "
                "Thử đưa ví dụ hoặc kết quả lên sớm hơn và cắt phần giải thích trùng ý."
            )
        else:
            one_fix = (
                "Ưu tiên số 1 — So sánh tỷ lệ chọn xem và thời lượng xem trung bình "
                "với các video cùng chủ đề, độ dài trước khi quyết định sửa phần mở đầu."
            )

    summary_md = format_markdown_report(
        {
            "duration_sec": total_sec,
            "start_pct": round(start_pct, 2),
            "hook_retention_3s": hook_3s,
            "hook_drop_3s": hook_drop_3s,
            "hook_leak": hook_leak,
            "biggest_drop_cliff": best_cliff,
            "one_priority_fix": one_fix,
            "scene_breakdown": scene_breakdown,
        }
    )

    return {
        "duration_sec": total_sec,
        "mean_retention_pct": round(average, 2),
        "quartiles": [round(_interpolate(points, total_sec * q), 2) for q in (.25, .5, .75)],
        "start_pct": round(start_pct, 2),
        "hook_retention_3s": hook_3s,
        "hook_drop_3s": hook_drop_3s,
        "hook_leak": hook_leak,
        "biggest_drop_cliff": best_cliff,
        "one_priority_fix": one_fix,
        "scene_breakdown": scene_breakdown,
        "markdown": summary_md,
        "priority_scene_id": priority_id,
        "end_pct": round(_interpolate(points, total_sec), 2),
    }


def format_markdown_report(report: dict[str, Any]) -> str:
    hook_tag = "⚠️ HOOK_LEAK" if report["hook_leak"] else "✅ ỔN"
    cliff = report.get("biggest_drop_cliff") or {}
    lines = [
        "# Báo cáo Retention (Offline — Zero OAuth)",
        f"- **Thời lượng phân tích:** `{report['duration_sec']:.1f}s`",
        f"- **Giữ chân tại 3s đầu:** `{report['hook_retention_3s']:.1f}%` (tụt `{report['hook_drop_3s']:.1f}%`) — {hook_tag}",
    ]
    if cliff:
        lines.append(
            f"- **Điểm rơi mạnh nhất:** `{cliff['scene_id']}` ({cliff['start_sec']:.1f}s–{cliff['end_sec']:.1f}s), "
            f"tụt **`-{cliff['drop_pct']:.1f}%`** ({cliff['from_pct']:.1f}% → {cliff['to_pct']:.1f}%) — *\"{cliff['narration']}\"*"
        )
    lines += [
        "",
        "## Đúng 1 việc cần sửa ưu tiên nhất",
        f"> {report['one_priority_fix']}",
        "",
        "## Chi tiết theo từng cảnh",
        "| Cảnh | Mốc (s) | Giữ chân | Tụt | Lời thoại |",
        "|---|---:|---:|---:|---|",
    ]
    for sc in report.get("scene_breakdown", []):
        nar = sc["narration"].replace("|", "/")[:60]
        lines.append(
            f"| `{sc['scene_id']}` | {sc['start_sec']:.1f}–{sc['end_sec']:.1f} | "
            f"{sc['retention_start']:.1f}% → {sc['retention_end']:.1f}% | {sc['drop_pct']:+.1f}% | {nar} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze YouTube Studio retention.csv against project.json")
    parser.add_argument("retention_csv", type=Path)
    parser.add_argument("project_json", type=Path)
    parser.add_argument("--duration", type=float, default=None, help="Total video duration in seconds (optional)")
    parser.add_argument("--json", action="store_true", help="Print structured JSON instead of Markdown")
    args = parser.parse_args()

    res = analyze_retention(args.retention_csv, args.project_json, duration_sec=args.duration)
    if args.json:
        print(json.dumps({k: v for k, v in res.items() if k != "markdown"}, ensure_ascii=False, indent=2))
    else:
        print(res["markdown"])


if __name__ == "__main__":
    main()
