"""Pure-stdlib Vietnamese Shorts hook scorer (first 1.5-2.5s heuristic, $0)."""
from __future__ import annotations

import re
from typing import Any

_CLICHE_PATTERNS = (
    r"^\s*(xin\s+chào|chào\s+(mừng|các\s+bạn|mọi\s+người|anh\s+em|bạn\b))",
    r"^\s*(hôm\s+nay|trong\s+video\s+này|ở\s+video\s+này)",
    r"^\s*(bạn\s+có\s+biết|liệu\s+bạn\s+có\s+biết)",
    r"^\s*(sự\s+thật\s+là|có\s+thể\s+bạn\s+chưa\s+biết)",
    r"^\s*năm\s+\d{4}\b",
    r"^\s*năm\s+(một|hai)\s+nghìn\b",
)
_CLICHE_RE = re.compile("|".join(f"(?:{p})" for p in _CLICHE_PATTERNS), re.IGNORECASE)

_ANCHOR_RE = re.compile(
    r"(\d[\d.,]*\s*(%|triệu|tỷ|nghìn|ngàn|đô|bảng|xu|giây|phút|giờ|ngày|tuần|tháng|năm|lần|hộp)?|"
    r"\b(triệu|tỷ|nghìn|ngàn|trăm|phần\s+trăm|mười|chín|tám|bảy|sáu|năm\s+mươi|hai\s+mươi|bốn\s+mươi|"
    r"một\s+tờ|một\s+nước|duy\s+nhất|cả\s+đời|miễn\s+phí|giả|lừa|hack|chết\s+lặng|sốc|tím\s+mặt|"
    r"chảy|nước\s+cờ|sai\s+lầm|tại\s+sao|vì\s+sao|không\s+ai|ai\s+ngờ|nhưng|chỉ\s+cần|đầu\s+tiên|"
    r"bắt\s+giữ|cấm|mất|bay\s+màu|sụp|trắng\s+tay)\b|\?)",
    re.IGNORECASE,
)

_CURIOSITY_RE = re.compile(
    r"(\?|không\s+(hack|ai|biết|ngờ|thể|cần)|chỉ\s+(cần|một|với|bằng)|ai\s+ngờ|nhưng|"
    r"lừa|giả|bí\s+mật|tại\s+sao|vì\s+sao|mà\s+không|hóa\s+ra|cái\s+giá|kỳ\s+quặc|độc\s+nhất|"
    r"bắn|chảy|miễn\s+phí|sốc|chết\s+lặng|duy\s+nhất|thua|trước\s+khi|đừng|dừng|bạn)",
    re.IGNORECASE,
)

_WORD_CONNECTORS_RE = re.compile(
    r"\b(và\s+rồi|sau\s+đó|bởi\s+vì|cho\s+nên|tuy\s+nhiên|mặc\s+dù|thực\s+ra\s+thì|nói\s+chung\s+là)\b",
    re.IGNORECASE,
)


def _words(text: str) -> list[str]:
    return [w for w in str(text or "").strip().split() if w]


def score_hook(hook_text: str) -> dict[str, Any]:
    """Score a Vietnamese Shorts hook (0..100) with weakest-link weighting (0.6*mean + 0.4*min)."""
    cleaned = " ".join(str(hook_text or "").split()).strip()
    toks = _words(cleaned)
    n = len(toks)
    issues: list[str] = []

    if n == 0:
        return {
            "hook": "",
            "score": 0,
            "passed": False,
            "issues": ["Hook trống."],
            "breakdown": {"length": 0, "no_cliche": 0, "anchor": 0, "conciseness": 0, "front_load": 0},
        }

    # 1. Length (optimal 8-22 words for 1.5-2.5s @ VieNeu Thien Minh +12%)
    if 8 <= n <= 22:
        s_len = 100
    elif 4 <= n <= 7:
        s_len = 60 + (n - 4) * 10
        issues.append(f"Hook hơi ngắn ({n} từ; tối ưu 8–22 từ).")
    elif 23 <= n <= 28:
        s_len = max(45, 95 - (n - 22) * 8)
        issues.append(f"Hook hơi dài ({n} từ; nên gọn còn 8–22 từ).")
    elif n < 4:
        s_len = 25
        issues.append(f"Hook quá ngắn ({n} từ), thiếu thông tin gây tò mò.")
    else:
        s_len = max(15, 45 - (n - 28) * 5)
        issues.append(f"Hook quá dài ({n} từ > 28), dễ trôi mất 2.5 giây đầu.")

    # 2. No cliche greeting / textbook opener
    has_cliche = bool(_CLICHE_RE.search(cleaned))
    if has_cliche:
        s_cliche = 15
        issues.append("Hook mở đầu sáo rỗng/bị cấm (chào hỏi, giới thiệu, hoặc 'Năm XXXX').")
    else:
        s_cliche = 100

    # 3. Concrete anchor (number, spelled number, paradox, named entity, direct question)
    anchors = _ANCHOR_RE.findall(cleaned)
    proper_nouns = sum(1 for tok in toks[1:] if tok[:1].isupper() and tok[:1].isalpha())
    anchor_hits = len(anchors) + min(2, proper_nouns)
    if anchor_hits >= 2:
        s_anchor = 100
    elif anchor_hits == 1:
        s_anchor = 72
    else:
        s_anchor = 30
        issues.append("Hook thiếu điểm neo cụ thể (con số, nghịch lý, câu hỏi hoặc tên riêng).")

    # 4. Clause conciseness (commas/semicolons + wordy connectors)
    commas = cleaned.count(",") + cleaned.count(";")
    connectors = len(_WORD_CONNECTORS_RE.findall(cleaned))
    clutter = max(0, commas - 1) + connectors
    if clutter == 0:
        s_concise = 100
    elif clutter == 1:
        s_concise = 72
        issues.append("Hook có mệnh đề/từ nối hơi rườm rà, cân nhắc tách câu ngắn hơn.")
    else:
        s_concise = max(25, 72 - (clutter - 1) * 20)
        issues.append(f"Hook quá nhiều mệnh đề/từ nối thừa ({commas} dấu phẩy, {connectors} từ nối).")

    # 5. Front-loading curiosity/anchor inside first 8 words
    head8 = " ".join(toks[:8])
    if _CURIOSITY_RE.search(head8) or _ANCHOR_RE.search(head8):
        s_front = 100
    elif _CURIOSITY_RE.search(cleaned):
        s_front = 55
        issues.append("Từ khóa gây tò mò nằm quá muộn (ngoài 8 từ đầu tiên).")
    else:
        s_front = 35
        issues.append("8 từ đầu chưa có điểm kéo tò mò hay nghịch lý.")

    breakdown = {
        "length": int(s_len),
        "no_cliche": int(s_cliche),
        "anchor": int(s_anchor),
        "conciseness": int(s_concise),
        "front_load": int(s_front),
    }
    vals = list(breakdown.values())
    verdict = round(0.6 * (sum(vals) / len(vals)) + 0.4 * min(vals))
    passed = verdict >= 60 and not has_cliche

    return {
        "hook": cleaned,
        "score": int(max(0, min(100, verdict))),
        "passed": passed,
        "issues": issues,
        "breakdown": breakdown,
    }


def auto_pick_highlight(subtitle_text: str) -> list[str]:
    chunks = [c.strip() for c in subtitle_text.split("|") if c.strip()]
    if not chunks:
        return []
    for chunk in chunks:
        if re.search(r"\d", chunk):
            return [" ".join(chunk.split()[:3])]
    return [" ".join(chunks[-1].split()[-3:])]


def update_hook(
    scene: dict,
    hook: str,
    *,
    force_subtitle: bool = False,
    subtitle_text: str | None = None,
) -> None:
    """Update narration; sync subtitle when linked, forced, or explicitly supplied."""
    old = str(scene.get("narration") or "").strip()
    custom_sub = str(subtitle_text).strip() if subtitle_text is not None else ""
    if old == hook and not force_subtitle and not custom_sub:
        return
    scene["narration"] = hook
    caption = scene.get("subtitle_text")
    if custom_sub:
        scene["subtitle_text"] = custom_sub
        scene["highlight_words"] = auto_pick_highlight(custom_sub)
    elif force_subtitle or caption is None or (caption and " ".join(caption.replace("|", " ").split()) == " ".join(old.split())):
        from quality_check import normalize_vietnamese_numbers_for_subtitle

        norm_sub = normalize_vietnamese_numbers_for_subtitle(hook)
        scene["subtitle_text"] = norm_sub
        scene["highlight_words"] = auto_pick_highlight(norm_sub)


def pick_best_hook(candidates: list[str]) -> dict[str, Any]:
    """Rank hook candidates and return the highest-scoring entry."""
    valid = [str(c or "").strip() for c in (candidates or []) if str(c or "").strip()]
    if not valid:
        empty = score_hook("")
        return {"best": empty, "candidates": []}
    ranked = [score_hook(c) for c in valid]
    ranked.sort(key=lambda r: (1 if r["passed"] else 0, r["score"]), reverse=True)
    return {"best": ranked[0], "candidates": ranked}
