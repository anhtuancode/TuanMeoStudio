"""Pure-stdlib YouTube Shorts title & thumbnail packaging linter ($0)."""
from __future__ import annotations

import re
from typing import Any

MOBILE_TITLE_MAX = 60
_HASHTAG_TAIL_RE = re.compile(r"(\s+#\S+)+\s*$")
_PLACEHOLDER_RE = re.compile(
    r"(\{\{|\}\}|\[.*?\]|<.*?>|\b(todo|tbd|lorem|ipsum|untitled|placeholder|xxx)\b|\|)",
    re.IGNORECASE,
)
_WORD_RE = re.compile(r"[0-9a-zA-ZÀ-ỹđĐ]+")
_VI_STOP = {
    "và", "là", "của", "cho", "với", "trong", "này", "đó", "các", "một", "những",
    "để", "từ", "đã", "đang", "sẽ", "không", "có", "được", "bị", "ra", "vào", "lên",
    "thì", "mà", "như", "khi", "về", "hay", "hoặc", "tại", "ở", "bởi", "shorts",
}
_VAGUE_ONLY_RE = re.compile(
    r"^\s*(video\s+mới|sự\s+thật\s+bất\s+ngờ|xem\s+ngay|rất\s+hay|câu\s+chuyện\s+thú\s+vị|bí\s+mật\s+hay)\s*[.!?…]*\s*$",
    re.IGNORECASE,
)


def _content_tokens(text: str) -> set[str]:
    return {
        tok.lower()
        for tok in _WORD_RE.findall(str(text or ""))
        if len(tok) > 1 and tok.lower() not in _VI_STOP
    }


def _split_main_and_hashtags(title: str) -> tuple[str, str]:
    raw = " ".join(str(title or "").split()).strip()
    m = _HASHTAG_TAIL_RE.search(raw)
    if not m:
        return raw, ""
    return raw[: m.start()].strip(), m.group(0).strip()


def _clean_and_trim(title: str, max_len: int = MOBILE_TITLE_MAX) -> str:
    main, tags = _split_main_and_hashtags(title)
    main = _PLACEHOLDER_RE.sub("", main)
    main = " ".join(main.split()).strip(" -|:,")
    if len(main) > max_len:
        cut = main[: max_len - 1].rsplit(" ", 1)[0]
        main = (cut or main[: max_len - 1]).rstrip(" -|:,") + "…"
    return f"{main} {tags}".strip() if tags else main


def lint_packaging(title: str, first_line: str = "", thumb_text: str = "") -> dict[str, Any]:
    """Lint YouTube Shorts title against mobile cut (<=60), duplication (>75%), and garbage."""
    raw = " ".join(str(title or "").split()).strip()
    main, tags = _split_main_and_hashtags(raw)
    issues: list[str] = []
    penalty = 0

    if not main:
        return {
            "title": raw,
            "main_title": "",
            "main_len": 0,
            "score": 0,
            "passed": False,
            "issues": ["Tiêu đề trống."],
            "suggested_title": "Video Shorts mới",
        }

    # 1. Mobile display length (<= 60 chars for main title before trailing hashtags)
    if len(main) > MOBILE_TITLE_MAX:
        issues.append(
            f"Tiêu đề chính dài {len(main)} ký tự (> {MOBILE_TITLE_MAX}), dễ bị cắt trên mobile Shorts."
        )
        penalty += 25

    # 2. Placeholder / junk / vague checks
    if _PLACEHOLDER_RE.search(raw):
        issues.append("Tiêu đề chứa ký tự rác hoặc placeholder chưa thay.")
        penalty += 35
    if _VAGUE_ONLY_RE.match(main):
        issues.append("Tiêu đề quá mơ hồ/chung chung, thiếu chủ thể hoặc con số.")
        penalty += 30
    caps_words = [w for w in main.split() if len(w) > 2 and w.isupper() and any(ch.isalpha() for ch in w)]
    if len(caps_words) > 3:
        issues.append(f"Tiêu đề lạm dụng chữ IN HOA ({len(caps_words)} từ > 3).")
        penalty += 15

    # 3. Overlap check against first_line (scene 1 narration) and thumb_text
    t_tokens = _content_tokens(main)
    if t_tokens and str(first_line or "").strip():
        f_tokens = _content_tokens(first_line)
        if f_tokens:
            overlap = len(t_tokens & f_tokens) / len(t_tokens)
            if overlap > 0.75:
                issues.append(
                    f"Tiêu đề lặp {int(round(overlap * 100))}% từ với câu thoại cảnh 1 (> 75%)."
                )
                penalty += 25
    if t_tokens and str(thumb_text or "").strip():
        th_tokens = _content_tokens(thumb_text)
        if th_tokens:
            overlap_th = len(t_tokens & th_tokens) / len(th_tokens)
            if overlap_th > 0.75:
                issues.append(
                    f"Chữ thumbnail lặp {int(round(overlap_th * 100))}% từ với tiêu đề (> 75%)."
                )
                penalty += 20

    suggested = _clean_and_trim(raw, MOBILE_TITLE_MAX)
    score = max(0, min(100, 100 - penalty))
    return {
        "title": raw,
        "main_title": main,
        "main_len": len(main),
        "score": int(score),
        "passed": len(issues) == 0,
        "issues": issues,
        "suggested_title": suggested,
    }
