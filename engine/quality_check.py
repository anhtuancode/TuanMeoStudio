"""QA before publishing final video."""
import hashlib, json, re, subprocess
from collections import Counter
from pathlib import Path
from fractions import Fraction
from typing import Any

_VI_DIGIT_WORDS: dict[str, int] = {
    "không": 0, "một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4,
    "năm": 5, "lăm": 5, "nhăm": 5, "sáu": 6, "bảy": 7, "bẩy": 7, "tám": 8, "chín": 9,
}
_VI_SCALE_WORDS: dict[str, int] = {
    "trăm": 100, "nghìn": 1000, "ngàn": 1000, "triệu": 1_000_000, "tỷ": 1_000_000_000,
}
_VI_UNIT_SUFFIXES: dict[str, str] = {
    "phần trăm": "%",
    "giây": "s",
    "phút": "p",
    "giờ": "h",
}
_VI_STANDALONE_SAFE_UNITS = {
    "phần trăm", "nghìn", "ngàn", "triệu", "tỷ", "giây", "phút", "giờ", "đô", "xu", "hộp", "lần", "bước", "chai", "ổ", "người", "ngày",
}
_VI_NUM_STOPWORDS = {
    "là", "và", "của", "cho", "với", "những", "các", "một", "này", "đó", "đây", "khi", "lúc",
    "nhưng", "mà", "thì", "để", "trong", "ngoài", "về", "ra", "vào", "đã", "đang", "sẽ", "vừa",
    "rất", "quá", "cũng", "chỉ", "rồi", "đâu", "lại", "từ", "đến", "bị", "được", "có", "không",
    "bạn", "mình", "ta", "từng", "hiện", "tượng", "gặp", "tại", "sao", "vì", "thế", "nào", "như",
    "vậy", "hay", "hoặc", "nên", "nếu", "hơn", "gần", "dưới", "trên", "cứ", "cả", "mọi", "cho",
}
_MORE_POLARITY_RE = re.compile(
    r"(?:\b(?:hơn|trên|quá|vượt|ít\s+nhất|tối\s+thiểu)\b|>=?)",
    re.IGNORECASE,
)
_LESS_POLARITY_RE = re.compile(
    r"(?:\b(?:gần|dưới|chưa\s+tới|chưa\s+đến|chưa\s+đầy|tối\s+đa|xấp\s+xỉ)\b|<=?)",
    re.IGNORECASE,
)


def _format_compact_number(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        iv = int(round(value))
        return f"{iv:,}".replace(",", ".") if abs(iv) >= 1000 else str(iv)
    return f"{value:.4f}".rstrip("0").rstrip(".")


def _parse_vi_int_tokens(tokens: list[str], start: int) -> tuple[float | None, int, bool]:
    """Parse Vietnamese spoken integer/decimal starting at `start`.

    Returns (numeric_value, consumed_token_count, is_compound_or_decimal).
    """
    n = len(tokens)
    if start >= n:
        return None, 0, False
    t = tokens[start].lower()
    if t not in _VI_DIGIT_WORDS and t != "mười":
        return None, 0, False

    total = 0
    current = 0
    i = start
    compound = False
    used_scale = False

    def _parse_under_1000(pos: int) -> tuple[int | None, int, bool]:
        val = 0
        j = pos
        is_comp = False
        if j >= n:
            return None, pos, False
        w = tokens[j].lower()
        # Hundreds
        if w in _VI_DIGIT_WORDS and j + 1 < n and tokens[j + 1].lower() == "trăm":
            val += _VI_DIGIT_WORDS[w] * 100
            j += 2
            is_comp = True
            if j < n and tokens[j].lower() in ("lẻ", "linh"):
                j += 1
        # Tens
        if j < n:
            w2 = tokens[j].lower()
            if w2 == "mười":
                val += 10
                j += 1
                is_comp = True
                if j < n and tokens[j].lower() in _VI_DIGIT_WORDS:
                    val += _VI_DIGIT_WORDS[tokens[j].lower()]
                    j += 1
                return val, j, is_comp
            if w2 in _VI_DIGIT_WORDS and j + 1 < n and tokens[j + 1].lower() == "mươi":
                val += _VI_DIGIT_WORDS[w2] * 10
                j += 2
                is_comp = True
                if j < n and tokens[j].lower() in _VI_DIGIT_WORDS:
                    val += _VI_DIGIT_WORDS[tokens[j].lower()]
                    j += 1
                return val, j, is_comp
            if (
                w2 in _VI_DIGIT_WORDS
                and j + 1 < n
                and tokens[j + 1].lower() in _VI_DIGIT_WORDS
                and _VI_DIGIT_WORDS[w2] >= 2
                and val == 0
                and (
                    (j + 2 < n and tokens[j + 2].lower() in ("nghìn", "ngàn", "triệu", "tỷ", "xu", "đô", "giây", "phút", "giờ", "hộp"))
                    or (j + 3 < n and tokens[j + 2].lower() == "phần" and tokens[j + 3].lower() == "trăm")
                )
            ):
                # Colloquial two-digit form: "chín chín phần trăm", "hai lăm xu"
                val = _VI_DIGIT_WORDS[w2] * 10 + _VI_DIGIT_WORDS[tokens[j + 1].lower()]
                return val, j + 2, True
            if w2 in _VI_DIGIT_WORDS:
                if val == 0:
                    val = _VI_DIGIT_WORDS[w2]
                    return val, j + 1, is_comp
                val += _VI_DIGIT_WORDS[w2]
                return val, j + 1, True
        return (val, j, is_comp) if j > pos else (None, pos, False)

    while i < n:
        chunk, next_i, is_comp = _parse_under_1000(i)
        if chunk is None:
            break
        compound = compound or is_comp
        i = next_i
        if i < n and tokens[i].lower() in ("nghìn", "ngàn", "triệu", "tỷ"):
            scale = _VI_SCALE_WORDS[tokens[i].lower()]
            total += max(1, chunk) * scale
            current = 0
            used_scale = True
            compound = True
            i += 1
        else:
            current += chunk
            break

    val = float(total + current)
    if i + 1 < n and tokens[i].lower() == "phẩy" and tokens[i + 1].lower() in _VI_DIGIT_WORDS:
        frac_digits = []
        j = i + 1
        while j < n and tokens[j].lower() in _VI_DIGIT_WORDS:
            frac_digits.append(str(_VI_DIGIT_WORDS[tokens[j].lower()]))
            j += 1
        if frac_digits:
            val = float(f"{int(round(val))}.{''.join(frac_digits)}")
            i = j
            compound = True

    if i == start:
        return None, 0, False
    return val, i - start, compound or used_scale


def parse_vietnamese_number_spans(text: str) -> list[dict[str, Any]]:
    """Extract numeric and spoken-Vietnamese number spans with surrounding polarity."""
    raw = str(text or "")
    spans: list[dict[str, Any]] = []
    # Keep punctuation attached only as trailing separators during token matching
    word_matches = list(re.finditer(r"[\w\u00C0-\u024F\u1E00-\u1EFF%.,]+", raw))
    tokens = [m.group(0).strip(".,;:!?\"'()") for m in word_matches]
    n = len(tokens)
    i = 0
    while i < n:
        tok = tokens[i]
        m_num = re.fullmatch(r"(\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d+)?)(%|[sSmMhHkK]?)", tok)
        if m_num:
            num_s = m_num.group(1)
            if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", num_s):
                num_val = float(num_s.replace(".", ""))
            else:
                num_val = float(num_s.replace(",", "."))
            if m_num.group(2).lower() == "k":
                num_val *= 1000
            spans.append({
                "value": num_val,
                "start_char": word_matches[i].start(),
                "end_char": word_matches[i].end(),
                "raw": tok,
            })
            i += 1
            continue
        parsed, consumed, is_compound = _parse_vi_int_tokens(tokens, i)
        if parsed is not None and consumed > 0:
            end_tok = i + consumed
            next_one = tokens[end_tok].lower() if end_tok < n else ""
            next_two = f"{tokens[end_tok].lower()} {tokens[end_tok + 1].lower()}" if end_tok + 1 < n else ""
            has_unit = next_two in _VI_STANDALONE_SAFE_UNITS or next_one in _VI_STANDALONE_SAFE_UNITS
            if is_compound or has_unit:
                end_char = word_matches[end_tok - 1].end()
                spans.append({
                    "value": parsed,
                    "start_char": word_matches[i].start(),
                    "end_char": end_char,
                    "raw": raw[word_matches[i].start():end_char],
                })
                i = end_tok
                continue
        i += 1

    # Attach nearby polarity comparator (look back up to 24 chars)
    for match in re.finditer(r"\bnửa giá\b",raw,re.I):
        spans.append({"value":50.0,"start_char":match.start(),"end_char":match.end(),"raw":match.group()})
    for sp in spans:
        prefix = raw[max(0, sp["start_char"] - 24):sp["start_char"]]
        pol = None
        if _LESS_POLARITY_RE.search(prefix):
            pol = "less"
        elif _MORE_POLARITY_RE.search(prefix):
            pol = "more"
        sp["polarity"] = pol
    return spans


def normalize_vietnamese_numbers_for_subtitle(text: str) -> str:
    """Convert spoken Vietnamese numbers + units into compact digits for on-screen subtitles."""
    raw = str(text or "")
    if not raw.strip():
        return raw
    matches = list(re.finditer(r"[^\s|]+|\|", raw))
    if not matches:
        return raw

    def _clean(tok: str) -> tuple[str, str, str]:
        m = re.match(r"^([^\w\u00C0-\u024F\u1E00-\u1EFF]*)([\w\u00C0-\u024F\u1E00-\u1EFF%.,]*)(.*)$", tok)
        if not m:
            return "", tok, ""
        return m.group(1), m.group(2), m.group(3)

    cleaned = [_clean(m.group(0)) for m in matches]
    words = [c[1] for c in cleaned]
    out_parts: list[str] = []
    n = len(matches)
    i = 0
    while i < n:
        if words[i] == "" or matches[i].group(0) == "|":
            out_parts.append(matches[i].group(0))
            i += 1
            continue
        parsed, consumed, is_compound = _parse_vi_int_tokens(words, i)
        if parsed is not None and consumed > 0:
            end_i = i + consumed
            next_one = words[end_i].lower() if end_i < n else ""
            next_two = f"{words[end_i].lower()} {words[end_i + 1].lower()}" if end_i + 1 < n else ""
            lead_p = cleaned[i][0]
            trail_p = cleaned[end_i - 1][2]
            if next_two == "phần trăm" and (is_compound or words[i].lower() in _VI_DIGIT_WORDS):
                trail_p = cleaned[end_i + 1][2]
                out_parts.append(f"{lead_p}{_format_compact_number(parsed)}%{trail_p}")
                i = end_i + 2
                continue
            if next_one == "giây" and (is_compound or words[i].lower() in _VI_DIGIT_WORDS):
                trail_p = cleaned[end_i][2]
                unit = "s" if any(ch.islower() for ch in raw if ch.isalpha()) else "S"
                out_parts.append(f"{lead_p}{_format_compact_number(parsed)}{unit}{trail_p}")
                i = end_i + 1
                continue
            if is_compound or next_one in _VI_STANDALONE_SAFE_UNITS:
                out_parts.append(f"{lead_p}{_format_compact_number(parsed)}{trail_p}")
                i = end_i
                continue
        out_parts.append(matches[i].group(0))
        i += 1

    result = " ".join(out_parts)
    result = re.sub(r"\bkhông\s+phần\s+trăm\b", "0%", result, flags=re.IGNORECASE)
    # Collapse accidental extra spaces around pipe separators
    result = re.sub(r"\s*\|\s*", " | ", result)
    return result.strip()


def _content_keywords(text: str) -> set[str]:
    norm = normalize_vietnamese_numbers_for_subtitle(text).lower().replace("|", " ")
    cleaned = re.sub(r"[^\w\u00C0-\u024F\u1E00-\u1EFF%]+", " ", norm)
    return {
        tok for tok in cleaned.split()
        if len(tok) >= 2 and tok not in _VI_NUM_STOPWORDS
    }


def check_number_fact_sync(narration: str, subtitle_text: str) -> list[str]:
    """Compare quantitative values and polarity comparators between narration and subtitle_text."""
    nar = str(narration or "").strip()
    sub = str(subtitle_text or "").strip()
    if not nar or not sub:
        return []
    nar_spans = parse_vietnamese_number_spans(nar)
    sub_spans = parse_vietnamese_number_spans(sub)
    issues: list[str] = []

    if sub_spans:
        nar_vals = {round(sp["value"], 4) for sp in nar_spans}
        if nar_vals:
            for sp in sub_spans:
                sv = round(sp["value"], 4)
                if sv not in nar_vals:
                    issues.append(
                        f"Lệch số liệu giữa TTS ({sorted(nar_vals)}) và phụ đề ('{sp['raw']}' = {sv})."
                    )
        # Polarity check between matching values (e.g. "gần 70%" vs "HƠN 70%")
        for sp_s in sub_spans:
            for sp_n in nar_spans:
                if abs(sp_s["value"] - sp_n["value"]) < 1e-6:
                    if sp_s["polarity"] and sp_n["polarity"] and sp_s["polarity"] != sp_n["polarity"]:
                        issues.append(
                            f"Lệch từ khóa định lượng: TTS dùng '{sp_n['polarity']}' nhưng phụ đề dùng '{sp_s['polarity']}' quanh số {_format_compact_number(sp_s['value'])}."
                        )
    # Catch standalone polarity contradiction even if subtitle omitted the number
    if nar_spans and not sub_spans:
        nar_pols = {sp["polarity"] for sp in nar_spans if sp["polarity"]}
        if "less" in nar_pols and _MORE_POLARITY_RE.search(sub):
            issues.append("Lệch định lượng: TTS nói 'gần/dưới' nhưng phụ đề ghi 'hơn/trên'.")
        elif "more" in nar_pols and _LESS_POLARITY_RE.search(sub):
            issues.append("Lệch định lượng: TTS nói 'hơn/trên' nhưng phụ đề ghi 'gần/dưới'.")
    return issues


def check_hook_body_redundancy(scenes: list[dict[str, Any]], threshold: float = 0.50) -> list[dict[str, Any]]:
    """Flag body scenes (scene_02..N) whose keyword overlap with scene_01 exceeds threshold."""
    if not isinstance(scenes, list) or len(scenes) < 2:
        return []
    hook_text = f"{scenes[0].get('narration') or ''} {scenes[0].get('subtitle_text') or ''}"
    hook_kw = _content_keywords(hook_text)
    if len(hook_kw) < 4:
        return []

    findings: list[dict[str, Any]] = []
    for idx, sc in enumerate(scenes[1:], 2):
        if not isinstance(sc, dict):
            continue
        body_text = f"{sc.get('narration') or ''} {sc.get('subtitle_text') or ''}"
        body_kw = _content_keywords(body_text)
        min_len = min(len(hook_kw), len(body_kw))
        if min_len < 3:
            continue
        shared = sorted(hook_kw & body_kw)
        overlap = len(shared) / float(min_len)
        if overlap > threshold:
            findings.append({
                "scene_id": str(sc.get("id") or f"scene_{idx:02d}"),
                "overlap_ratio": round(overlap, 3),
                "shared_keywords": shared,
            })
    return findings


def check_background_diversity(scenes: list[dict[str, Any]], max_per_location: int = 2) -> list[dict[str, Any]]:
    """Flag any location_id/location_key reused more than max_per_location times (when >= 5 scenes)."""
    if not isinstance(scenes, list) or len(scenes) < 5:
        return []
    groups: dict[str, list[str]] = {}
    for idx, sc in enumerate(scenes, 1):
        if not isinstance(sc, dict):
            continue
        loc = str(sc.get("location_id") or sc.get("location_key") or "").strip().lower()
        if not loc:
            continue
        sid = str(sc.get("id") or f"scene_{idx:02d}")
        groups.setdefault(loc, []).append(sid)
    return [
        {"location_id": loc, "count": len(sids), "scene_ids": sids}
        for loc, sids in groups.items()
        if len(sids) > max_per_location
    ]


def validate_script_quality(project: dict[str, Any]) -> list[dict[str, Any]]:
    """Run deterministic script/layout checks on project.json scenes."""
    from stickman_compositor import has_valid_whiteboard_content

    scenes = project.get("scenes") if isinstance(project, dict) else None
    if not isinstance(scenes, list) or not scenes:
        return []
    findings: list[dict[str, Any]] = []
    for idx, sc in enumerate(scenes, 1):
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id") or f"scene_{idx:02d}")
        if str(sc.get("layout_type") or "").strip().lower() == "whiteboard_side" and not has_valid_whiteboard_content(sc):
            findings.append({
                "type": "empty_whiteboard",
                "scene_id": sid,
                "severity": "warning",
                "message": f"{sid}: whiteboard_side thiếu nội dung (< 2 mục) -> sẽ fallback sang standard.",
            })
        for msg in check_number_fact_sync(sc.get("narration") or "", sc.get("subtitle_text") or ""):
            findings.append({
                "type": "number_fact_mismatch",
                "scene_id": sid,
                "severity": "warning",
                "message": f"{sid}: {msg}",
            })
    for red in check_hook_body_redundancy(scenes, threshold=0.50):
        findings.append({
            "type": "hook_body_redundancy",
            "scene_id": red["scene_id"],
            "severity": "warning",
            "overlap_ratio": red["overlap_ratio"],
            "shared_keywords": red["shared_keywords"],
            "message": f"{red['scene_id']}: trùng {int(red['overlap_ratio'] * 100)}% từ khóa với Hook ({', '.join(red['shared_keywords'][:5])}).",
        })
    if project.get('meta', {}).get('preset') == 'survival':
        return findings
    for rep in check_background_diversity(scenes, max_per_location=2):
        findings.append({
            "type": "background_repetition",
            "location_id": rep["location_id"],
            "scene_ids": rep["scene_ids"],
            "severity": "warning",
            "message": f"Bối cảnh '{rep['location_id']}' lặp {rep['count']} cảnh ({', '.join(rep['scene_ids'])}); tối đa 2 cảnh/bối cảnh.",
        })
    return findings


def check_full_bleed_images(project_dir: Path, scenes: list[dict[str, Any]], border_px: int = 20) -> list[dict[str, Any]]:
    """Return letterbox/edge-bar findings for scene *_bg.png or .png files inside project_dir/scenes."""
    from stickman_compositor import detect_letterbox_edges

    scenes_dir = Path(project_dir) / "scenes"
    issues: list[dict[str, Any]] = []
    for idx, sc in enumerate(scenes or [], 1):
        sid = str((sc or {}).get("id") or f"scene_{idx:02d}")
        for suffix in ("_bg.png", ".png"):
            p = scenes_dir / f"{sid}{suffix}"
            if p.is_file():
                bad = detect_letterbox_edges(p, border_px=border_px)
                if bad:
                    issues.append({"scene_id": sid, "file": p.name, "edges": bad})
                break
    return issues


def check_audio_subtitle_parity(scenes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flag subtitle content tokens missing from spoken narration (excluding numbers/fillers/synonyms)."""
    skip = {
        "k", "đ", "vnd", "siêu", "thì", "là", "và", "được", "một", "các", "những", "ra", "vào",
        "đi", "cho", "lên", "để", "này", "đó", "của", "với", "bạn", "họ", "nó", "nhé", "rồi",
        "không", "chẳng", "hề", "còn", "mà", "thật", "rất", "quá", "lại", "tới", "từ", "đến",
        "chỉ", "hơn", "mua", "bị", "vừa", "tự", "sao", "nhớ", "ngay", "nhất", "trên", "dưới",
        "freeship",
    }
    findings: list[dict[str, Any]] = []
    for idx, sc in enumerate(scenes or [], 1):
        nar = str((sc or {}).get("narration") or "").lower()
        sub = str((sc or {}).get("subtitle_text") or "").replace("|", " ").lower()
        if not nar.strip() or not sub.strip():
            continue
        nar_words = set(re.findall(r"[a-zà-ỹđ]+", nar))
        sub_words = re.findall(r"[a-zà-ỹđ]+", sub)
        missing = [w for w in dict.fromkeys(sub_words) if len(w) >= 3 and w not in skip and w not in nar_words]
        if missing:
            findings.append({"scene_id": str((sc or {}).get("id") or f"scene_{idx:02d}"), "missing_in_narration": missing})
    return findings


def check_background_anti_repeat(
    scenes: list[dict[str, Any]],
    max_per_location: int = 2,
    max_consecutive: int = 2,
    *,
    max_duration_ratio: float | None = None,
    recent_history_bgs: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Flag reused background locations (> max_per_location, consecutive run, deprecated cream, duration ratio, cross-video)."""
    from locations_2d import DEPRECATED_CREAM_BG_KEYS

    issues: list[dict[str, Any]] = []
    counts: dict[str, list[str]] = {}
    dur_by_loc: dict[str, float] = {}
    total_dur = 0.0
    prev_loc = ""
    run_len = 0
    for idx, sc in enumerate(scenes or [], 1):
        sid = str((sc or {}).get("id") or f"scene_{idx:02d}")
        loc = str((sc or {}).get("reuse_bg_from") or (sc or {}).get("location_id") or (sc or {}).get("location_key") or "").strip().lower()
        if not loc:
            prev_loc, run_len = "", 0
            continue
        if loc in DEPRECATED_CREAM_BG_KEYS or any(d in loc for d in ("pinboard", "kraft", "paper_")):
            issues.append({"type": "deprecated_cream_bg", "location_id": loc, "scene_id": sid})
        counts.setdefault(loc, []).append(sid)
        sc_dur = float((sc or {}).get("duration_sec") or 0.0)
        if sc_dur <= 0 and (sc or {}).get("endSec") is not None and (sc or {}).get("startSec") is not None:
            sc_dur = max(0.0, float(sc["endSec"]) - float(sc["startSec"]))
        if sc_dur > 0:
            dur_by_loc[loc] = dur_by_loc.get(loc, 0.0) + sc_dur
            total_dur += sc_dur
        if loc == prev_loc:
            run_len += 1
            if run_len >= max_consecutive:
                issues.append({"type": "consecutive_bg_repeat", "location_id": loc, "scene_id": sid, "run_len": run_len})
        else:
            prev_loc, run_len = loc, 1
    for loc, sids in counts.items():
        if len(sids) > max_per_location:
            issues.append({"type": "total_bg_repeat", "location_id": loc, "scene_ids": sids, "count": len(sids)})
    if max_duration_ratio is not None:
        if total_dur > 0:
            for loc, d in dur_by_loc.items():
                ratio = d / total_dur
                if ratio > max_duration_ratio:
                    issues.append({"type": "bg_duration_ratio_exceeded", "location_id": loc, "ratio": round(ratio, 3)})
        elif counts:
            n_total = sum(len(v) for v in counts.values())
            for loc, sids in counts.items():
                ratio = len(sids) / max(1, n_total)
                if ratio > max_duration_ratio:
                    issues.append({"type": "bg_usage_ratio_exceeded", "location_id": loc, "ratio": round(ratio, 3)})
    if recent_history_bgs:
        hist = {str(x).strip().lower() for x in recent_history_bgs}
        for loc in sorted(counts):
            if loc in hist:
                issues.append({"type": "cross_video_bg_repeat", "location_id": loc, "scene_ids": counts[loc]})
    return issues


def validate_expression_rig(scenes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flag happy/smiling expressions paired with panicking poses or twist beats."""
    bad_exprs = {"happy", "bliss_smile", "wink", "smug"}
    issues: list[dict[str, Any]] = []
    for idx, sc in enumerate(scenes or [], 1):
        sid = str((sc or {}).get("id") or f"scene_{idx:02d}")
        sc_beat = str((sc or {}).get("beat") or "").strip().lower()
        entries: list[tuple[str, dict[str, Any]]] = []
        for ch in (sc or {}).get("stickman_overlay") or []:
            if isinstance(ch, dict):
                entries.append((sc_beat, ch))
        for sh in (sc or {}).get("shots") or []:
            if not isinstance(sh, dict):
                continue
            sh_beat = str(sh.get("beat") or sc_beat).strip().lower()
            for ch in sh.get("stickman_overlay") or []:
                if isinstance(ch, dict):
                    entries.append((sh_beat, ch))
        for beat, ch in entries:
            pose = str(ch.get("pose") or "").strip().lower()
            expr = str(ch.get("expression") or "").strip().lower()
            if (pose in {"panicking", "hands_on_head", "om_dau"} or beat == "twist") and expr in bad_exprs:
                issues.append({"scene_id": sid, "beat": beat, "pose": pose, "expression": expr})
    return issues

def check_duplicate_frame_ratio(path: Path | str, fps: int = 30, diff_threshold: float = 0.08) -> float | None:
    """Measure ratio of near-identical consecutive frames at native fps (flags 12fps stutter/freezes)."""
    try:
        from render_short import find_binary
        ff = find_binary("ffmpeg")
        w, h = 90, 160
        proc = subprocess.run(
            [ff, "-v", "error", "-i", str(path), "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "pipe:1"],
            capture_output=True, timeout=30, check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            return None
        frame_bytes = w * h
        total = len(proc.stdout) // frame_bytes
        if total < 4:
            return None
        buf = memoryview(proc.stdout)
        # Subsample every 4th pixel for ~0.05s pure-stdlib check without requiring numpy
        dups = 0
        pairs = total - 1
        for i in range(pairs):
            a = buf[i * frame_bytes : (i + 1) * frame_bytes : 4]
            b = buf[(i + 1) * frame_bytes : (i + 2) * frame_bytes : 4]
            mean_diff = sum(abs(x - y) for x, y in zip(a, b)) / len(a)
            if mean_diff < diff_threshold:
                dups += 1
        return dups / pairs
    except Exception:
        return None


def assess(path, timeline, report_path, width=1080,height=1920,fps=30, *, project=None, reference=None):
    from render_short import find_binary, write_json
    issues=[]
    def issue(kind,start=None,end=None,severity="failed"):
        ids=[] if start is None else [s["id"] for s in timeline.get("scenes",[]) if
              min(s["end_frame"]/fps, end if end is not None else start+.001)
              - max(s["start_frame"]/fps,start) > (0 if end is None else 0.5/fps)]
        issues.append({"type":kind,"start":start,"end":end,"scene_ids":ids,
                       "scene_id":ids[0] if len(ids)==1 else None,"severity":severity})
    probe=subprocess.run([find_binary("ffprobe"),"-v","error","-show_streams","-of","json",str(path)],capture_output=True)
    data=json.loads(probe.stdout or b"{}")
    v=next((s for s in data.get("streams",[]) if s["codec_type"]=="video"),{})
    a=next((s for s in data.get("streams",[]) if s["codec_type"]=="audio"),{})
    if (v.get("width"),v.get("height"),v.get("codec_name"),a.get("codec_name"))!=(width,height,"h264","aac") or Fraction(v.get("r_frame_rate","0/1"))!=fps:
        issue("format")
    if abs(float(v.get("duration",0))-float(a.get("duration",0)))>1/fps+.024:
        issue("av_sync")
    if timeline.get("total_frames") and abs(int(v.get("nb_frames",0))-timeline["total_frames"])>1:
        issue("timeline_frame_count")
    is_storytelling = str(timeline.get("pacing") or "").strip().lower() == "storytelling" or width > height
    silence_filter = "silencedetect=n=-42dB:d=1.2" if is_storytelling else "silencedetect=n=-35dB:d=0.5"
    scan=subprocess.run([find_binary("ffmpeg"),"-hide_banner","-xerror","-i",str(path),
                         "-vf","blackdetect=d=0.15:pix_th=0.10,cropdetect=24:2:0",
                         "-af",f"{silence_filter},ebur128=peak=true:framelog=verbose,volumedetect","-f","null","-"],capture_output=True,text=True,encoding="utf-8",errors="replace")
    if scan.returncode: issue("decode")
    for start,end in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)",scan.stderr):
        start,end=float(start),float(end)
        if not any(s.get("transition")=="fade" and start>=s["start_frame"]/fps-.034 and end<=s["start_frame"]/fps+.30 for s in timeline.get("scenes",[])[1:]):
            issue("black",start,end)
    # Check for persistent pillarbox/letterbox bars (> 8px narrower/shorter than target) on content frames
    fade_windows = [
        (s["start_frame"] / fps - 0.05, s["start_frame"] / fps + 0.35)
        for s in timeline.get("scenes", [])[1:]
        if s.get("transition") == "fade"
    ]
    cropped_bad = 0
    cropped_total = 0
    for ts_s, cw_s, ch_s in re.findall(r"t:([\d.]+)\s+crop=(\d+):(\d+):\d+:\d+", scan.stderr):
        ts, cw, ch = float(ts_s), int(cw_s), int(ch_s)
        if cw == 0 or ch == 0:
            continue
        if any(lo <= ts <= hi for lo, hi in fade_windows):
            continue
        cropped_total += 1
        if cw < width - 8 or ch < height - 8:
            cropped_bad += 1
    if cropped_total >= 5 and cropped_bad / cropped_total >= 0.60:
        issue("pillarbox_or_letterbox_detected", severity="failed")
    scenes = timeline.get("scenes", [])
    cs_windows = [
        (float(w[0]), float(w[1]))
        for w in (timeline.get("comedy_silence_windows") or [])
        if isinstance(w, (list, tuple)) and len(w) >= 2
    ]
    for start,end in re.findall(r"silence_start: ([\d.]+).*?silence_end: ([\d.]+)",scan.stderr,re.S):
        start,end=float(start),float(end)
        flagged = False
        for idx, s in enumerate(scenes):
            if not s.get("narration"):
                continue
            s_start, s_end = s["start_frame"] / fps, s["end_frame"] / fps
            ov_start, ov_end = max(start, s_start), min(end, s_end)
            if ov_end - ov_start < 0.5:
                continue
            pause_sec = max(0.0, float(s.get("pause_after_ms") or 0) / 1000.0)
            if pause_sec > 0:
                tail_grace = pause_sec + (0.30 if idx == len(scenes) - 1 else 0.15)
                eff_end = min(ov_end, s_end - tail_grace)
            else:
                eff_end = ov_end
            if eff_end - ov_start < 0.5:
                continue
            cs_ov = sum(
                max(0.0, min(eff_end, cs_b + 0.10) - max(ov_start, cs_a - 0.05))
                for cs_a, cs_b in cs_windows
            )
            if (eff_end - ov_start) - cs_ov >= 0.5:
                flagged = True
                break
        if flagged:
            issue("silence",start,end)
    peak=re.search(r"max_volume: (-?[\d.]+) dB",scan.stderr)
    if peak and float(peak.group(1))>=-.1: issue("peak_clipping",severity="warning")
    mean = re.search(r"mean_volume: (-?[\d.]+) dB", scan.stderr)
    if mean and float(mean.group(1)) < -35 and any(s.get("narration") for s in timeline.get("scenes", [])):
        issue("quiet_audio", severity="warning")
    for scene in timeline.get("scenes", []):
        start, end = scene["start_frame"] / fps, scene["end_frame"] / fps
        speech = scene.get("speech_words") or []
        duration = (speech[-1]["endSec"] - speech[0]["startSec"]) if speech else end - start - scene.get("pause_after_ms", 0) / 1000
        if duration > 0 and len(scene.get("narration", "").split()) / duration > 8:
            issue("fast_narration", start, end, "warning")
        if scene.get("caption_face_risk"):
            issue("caption_face_risk", start, end, "warning")
        if scene.get("missing_sfx_anchors"):
            issue("missing_sfx_anchor", start, end, "warning")
            issues[-1]["anchors"] = scene["missing_sfx_anchors"]
        if any(plan.get("warning") for plan in scene.get("duration_matching", [])):
            issue("extended_last_frame", start, end, "warning")
        if scene.get("empty_whiteboard_fallback"):
            issue("empty_whiteboard", start, end, "warning")
        elif str(scene.get("layout_type") or "").strip().lower() == "whiteboard_side":
            from stickman_compositor import has_valid_whiteboard_content

            if not has_valid_whiteboard_content(scene):
                issue("empty_whiteboard", start, end, "warning")
        sync_msgs = check_number_fact_sync(scene.get("narration", ""), scene.get("subtitle_text", ""))
        if sync_msgs:
            issue("number_fact_mismatch", start, end, "warning")
            issues[-1]["details"] = sync_msgs
    if len(scenes) >= 3:
        for red in check_hook_body_redundancy(scenes, threshold=0.50):
            target = next((s for s in scenes if s.get("id") == red["scene_id"]), None)
            st = target["start_frame"] / fps if target else None
            en = target["end_frame"] / fps if target else None
            issue("hook_body_redundancy", st, en, "warning")
            issues[-1]["overlap_ratio"] = red["overlap_ratio"]
            issues[-1]["shared_keywords"] = red["shared_keywords"]
    dup_ratio = check_duplicate_frame_ratio(path, fps=fps)
    if dup_ratio is not None and not is_storytelling and dup_ratio > 0.40:
        issue("stuttering_or_frozen_frames", severity="warning")
        issues[-1]["duplicate_frame_ratio"] = round(dup_ratio, 3)
    if not is_storytelling:
        for rep in check_background_diversity(scenes, max_per_location=2):
            issues.append({
                "type": "background_repetition",
                "start": None,
                "end": None,
                "scene_ids": rep["scene_ids"],
                "scene_id": None,
                "location_id": rep["location_id"],
                "count": rep["count"],
                "severity": "warning",
            })
    for start, end in timeline.get("subtitle_overflow", []):
        issue("subtitle_overflow", start, end, "warning")
    loudness = {}
    summary = scan.stderr.rsplit("Summary:", 1)[-1]
    for key, pattern in (("integrated_lufs", r"\bI:\s*(-?[\d.]+) LUFS"), ("true_peak_dbtp", r"Peak:\s*(-?[\d.]+) dBFS")):
        match = re.search(pattern, summary)
        if match:
            loudness[key] = float(match.group(1))
    if loudness.get("true_peak_dbtp", -99) > -.5:
        issue("true_peak_high", severity="warning")
    if timeline.get("target_lufs") and abs(loudness.get("integrated_lufs", -14) - timeline["target_lufs"]) > 3:
        issue("loudness_out_of_range", severity="warning")
    status="failed" if any(i["severity"]=="failed" for i in issues) else "warning" if issues else "passed"
    result={"status":status,"issues":issues,"video":v,"audio":a,"loudness":loudness}
    with Path(path).open("rb") as video:
        result["video_sha256"] = hashlib.file_digest(video, "sha256").hexdigest()
    if timeline.get("renderer") == "threads_gameplay":
        result.update(renderer="threads_gameplay", layout_mode=timeline["layout_mode"],
                      cards_count=len(scenes), duration_sec=round(timeline["total_frames"]/fps, 3),
                      gameplay_used=timeline["gameplay_used"], thread_inputs=timeline["thread_inputs"])
    if project is not None and scenes and status != "failed":
        from creative_qa import evaluate, sample_media
        from content_intelligence import verify_fact_ledger_integrity

        try:
            samples = sample_media(path, timeline, reference=reference)
            if project.get("meta",{}).get("preset") == "survival":
                from survival import review
                review(project, samples, result, issue)
            creative_res = evaluate(project, timeline, result, samples)
            result["content_check"] = "compared" if reference else "samples_only"
            result["creative"] = creative_res
            fact_check = verify_fact_ledger_integrity(project.get("fact_ledger"), project.get("scenes") or [])
            c_score = int(creative_res.get("score") or 0)
            scene_scores = [int(r.get("score") or 0) for r in (creative_res.get("scenes") or [])]
            weakest_sc = min(scene_scores) if scene_scores else c_score
            gate_reasons: list[str] = []
            for scene, metrics in zip(scenes, samples):
                gate_reasons.extend(f"{scene['id']}:{defect}" for defect in metrics["defects"])
            if result["status"] != "passed":
                gate_reasons.append(f"technical_status:{result['status']}")
            if c_score < 85:
                gate_reasons.append(f"creative_score:{c_score}<85")
            if weakest_sc < 75:
                gate_reasons.append(f"weakest_scene:{weakest_sc}<75")
            if not fact_check["passed"]:
                gate_reasons.append("fact_ledger_mismatch")
            result["release_gate"] = {
                "passed": len(gate_reasons) == 0,
                "min_creative_score": 85,
                "min_scene_score": 75,
                "creative_score": c_score,
                "weakest_scene_score": weakest_sc,
                "fact_ledger_ok": fact_check["passed"],
                "reasons": gate_reasons,
            }
        except (OSError, subprocess.CalledProcessError, ValueError) as exc:
            result["creative_error"] = f"Không đo được hình hoặc âm thanh ({type(exc).__name__})."
            result["content_check"] = "unverified"
            result["release_gate"] = {"passed": False, "creative_score": 0, "weakest_scene_score": 0,
                                      "reasons": ["creative_measurement_failed"]}
            if timeline.get("renderer") == "threads_gameplay":
                result["status"] = "failed"
                issue("creative_measurement_failed")
    if project and project.get("pipeline",{}).get("locked_2d") and result.get("release_gate") and status!="failed":
        from az_review import review, apply_gate
        try:
            evidence = review(path,project,timeline,Path(report_path).parent)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            evidence = {"passed":False,"scenes":[],"ai":{"status":"unverified","reason":str(exc)}}
        apply_gate(result,evidence)
    write_json(report_path,result)
    return result
