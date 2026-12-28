"""Threads Topic Inbox, Raw Paste Parser, Vietnamese Slang TTS Normalizer & AI Comment Curator ($0 fallback)."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from phase2_common import atomic_json

THREADS_TOPICS: dict[str, str] = {
    "hai_huoc": "Hài hước / Quê độ",
    "cong_so": "Công sở / Đi làm",
    "tinh_cam": "Tình cảm / Gia đình",
    "hoc_duong": "Học đường / Sinh viên",
    "doi_song": "Tài chính / Đời sống",
    "khac": "Chủ đề khác",
}

MULTI_VOICES: tuple[str, ...] = (
    "vieneu:Trúc Ly",
    "vieneu:Thiện Minh",
    "vieneu:Hải Đăng",
    "vieneu:Adam bựa",
    "vi-VN-HoaiMyNeural",
)

_TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "cong_so": (
        "công ty", "cty", "sếp", "lương", "đồng nghiệp", "phỏng vấn", "cv", "hr",
        "nghỉ việc", "deadline", "ot", "tăng ca", "văn phòng", "nhân viên", "đi làm", "thưởng tết",
    ),
    "tinh_cam": (
        "người yêu", "ny", "nyc", "chia tay", "crush", "hẹn hò", "vợ", "chồng",
        "kết hôn", "cưới", "mẹ chồng", "gia đình", "bố mẹ", "tình yêu", "ngoại tình",
    ),
    "hoc_duong": (
        "sinh viên", "đại học", "trường", "thầy", "cô giáo", "đi học", "thi cuối kỳ",
        "luận văn", "ký túc xá", "ktx", "lớp", "bài tập", "điểm danh", "học phí",
    ),
    "doi_song": (
        "tiết kiệm", "mua nhà", "thuê trọ", "tiền", "chi tiêu", "nợ", "ngân hàng",
        "đầu tư", "giá", "triệu", "tỷ", "ăn uống", "sức khỏe",
    ),
    "hai_huoc": (
        "quê", "cười", "xấu hổ", "đội quần", "ảo", "hài", "cạn lời", "bất ổn",
        "dở khóc", "nhầm", "tưởng bở", "lú", "vô tri",
    ),
}

# Ordered whole-word Vietnamese social slang expansions for natural VieNeu TTS
_VI_SLANG_MAP: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(rf"(?<!\w){re.escape(src)}(?!\w)", re.IGNORECASE), dst)
    for src, dst in (
        ("ko", "không"),
        ("k", "không"),
        ("kh", "không"),
        ("hong", "không"),
        ("hông", "không"),
        ("đc", "được"),
        ("dc", "được"),
        ("cty", "công ty"),
        ("nv", "nhân viên"),
        ("mn", "mọi người"),
        ("mng", "mọi người"),
        ("ny", "người yêu"),
        ("nyc", "người yêu cũ"),
        ("uk", "ừ"),
        ("uh", "ừ"),
        ("j", "gì"),
        ("bt", "bình thường"),
        ("bth", "bình thường"),
        ("cx", "cũng"),
        ("trc", "trước"),
        ("ms", "mới"),
        ("vs", "với"),
        ("ib", "nhắn tin"),
        ("cmt", "bình luận"),
        ("rep", "trả lời"),
        ("đt", "điện thoại"),
        ("ae", "anh em"),
        ("mk", "mình"),
        ("mik", "mình"),
        ("ngta", "người ta"),
        ("nta", "người ta"),
        ("ksao", "không sao"),
        ("ktx", "ký túc xá"),
        ("sv", "sinh viên"),
        ("gv", "giáo viên"),
        ("gd", "gia đình"),
        ("bh", "bây giờ"),
        ("hqua", "hôm qua"),
        ("hnay", "hôm nay"),
    )
)

_JUNK_COMMENT_RE = re.compile(
    r"^(\.|,|!|\?|hóng|chấm|haha+|hihi+|kkk+|đúng|chuẩn|up|xin link|ib|check ib|@[\w.]+(\s+@[\w.]+)*)$",
    re.IGNORECASE,
)
_NOISE_LINE_RE = re.compile(
    r"^(Thích|Trả lời|Đăng lại|Chia sẻ|Like|Reply|Repost|Share|Theo dõi|Follow|Xem bản dịch|\d+\s*(giờ|phút|ngày|tuần|h|m|d|w))$",
    re.IGNORECASE,
)


def normalize_vi_slang_for_tts(text: str) -> str:
    """Expand Vietnamese social media abbreviations so TTS reads smoothly without changing visual card text."""
    out = str(text or "").strip()
    if not out:
        return ""
    # Strip URLs and bare @mention spam at start of reply while preserving readable text
    out = re.sub(r"https?://\S+", "", out)
    for pat, replacement in _VI_SLANG_MAP:
        out = pat.sub(replacement, out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def parse_engagement_count(raw: Any) -> int:
    """Convert '1.2K', '3,4N', '840', 120 into an integer score."""
    if isinstance(raw, (int, float)):
        return max(0, int(raw))
    s = str(raw or "").strip().upper().replace(" ", "")
    if not s:
        return 0
    mult = 1.0
    if s.endswith(("K", "N")):
        mult = 1000.0
        s = s[:-1]
    elif s.endswith(("M", "TR")):
        mult = 1_000_000.0
        s = re.sub(r"(M|TR)$", "", s)
    s = s.replace(",", ".")
    try:
        return max(0, int(float(s) * mult))
    except ValueError:
        digits = re.sub(r"\D", "", s)
        return int(digits) if digits else 0


def format_engagement_short(count: int | str) -> str:
    val = parse_engagement_count(count)
    if val <= 0:
        return ""
    if val >= 1_000_000:
        return f"{val / 1_000_000:.1f}M".replace(".0M", "M")
    if val >= 1000:
        return f"{val / 1000:.1f}K".replace(".0K", "K")
    return str(val)


def auto_classify_topic(text: str) -> str:
    low = str(text or "").lower()
    best_topic = "hai_huoc"
    best_hits = 0
    for topic, kws in _TOPIC_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in low)
        if hits > best_hits:
            best_hits = hits
            best_topic = topic
    return best_topic if best_hits > 0 else "hai_huoc"


def parse_raw_threads_paste(
    raw_text: str,
    *,
    topic: str = "",
    source_url: str = "",
) -> dict[str, Any]:
    """Parse raw copy-pasted Threads text or '@user: comment' lines into a structured Inbox item."""
    lines = [ln.strip() for ln in str(raw_text or "").splitlines() if ln.strip()]
    entries: list[dict[str, Any]] = []
    cur_handle = ""
    cur_lines: list[str] = []
    cur_likes = ""

    def _flush() -> None:
        nonlocal cur_handle, cur_lines, cur_likes
        body = " ".join(cur_lines).strip()
        if body:
            handle = cur_handle or (f"@user_{len(entries) + 1:02d}" if entries else "@chu_thot")
            if not handle.startswith("@"):
                handle = f"@{handle}"
            entries.append(
                {
                    "handle": handle[:40],
                    "text": body[:320],
                    "likes": cur_likes,
                    "comments": "",
                }
            )
        cur_handle = ""
        cur_lines = []
        cur_likes = ""

    handle_colon_re = re.compile(r"^@?([A-Za-z0-9._]{2,30})\s*[:\-—]\s*(.+)$")
    bare_handle_re = re.compile(r"^@([A-Za-z0-9._]{2,30})$")
    likes_line_re = re.compile(r"^(\d+(?:[.,]\d+)?[KkMmNn]?)\s*(lượt thích|likes?|♥|❤️)?$", re.IGNORECASE)

    for ln in lines:
        if _NOISE_LINE_RE.match(ln):
            continue
        m_like = likes_line_re.match(ln)
        if m_like and cur_lines:
            cur_likes = m_like.group(1)
            _flush()
            continue
        m_hc = handle_colon_re.match(ln)
        if m_hc and (" " not in m_hc.group(1)):
            _flush()
            cur_handle = f"@{m_hc.group(1)}"
            cur_lines.append(m_hc.group(2).strip())
            continue
        m_bh = bare_handle_re.match(ln)
        if m_bh:
            _flush()
            cur_handle = f"@{m_bh.group(1)}"
            continue
        # Blank-separated paragraph heuristic when user pastes plain paragraphs
        if cur_lines and len(" ".join(cur_lines)) > 90 and ln[0].isupper():
            _flush()
        cur_lines.append(ln)

    _flush()

    if not entries:
        raise ValueError("Không tìm thấy nội dung bài viết hoặc bình luận hợp lệ.")

    root_post = entries[0]
    replies = entries[1:]
    joined_text = " ".join(e["text"] for e in entries)
    resolved_topic = topic if topic in THREADS_TOPICS else auto_classify_topic(joined_text)
    return build_inbox_item(
        root_post=root_post,
        replies=replies,
        topic=resolved_topic,
        source_url=source_url,
    )


def build_inbox_item(
    *,
    root_post: dict[str, Any],
    replies: list[dict[str, Any]],
    topic: str = "",
    source_url: str = "",
    title: str = "",
) -> dict[str, Any]:
    clean_root = {
        "handle": _clean_handle(root_post.get("handle"), "@chu_thot"),
        "text": str(root_post.get("text") or "").strip()[:320],
        "likes": format_engagement_short(root_post.get("likes") or ""),
        "comments": format_engagement_short(root_post.get("comments") or len(replies)),
    }
    if not clean_root["text"]:
        raise ValueError("Bài đăng gốc không được để trống.")

    clean_replies: list[dict[str, Any]] = []
    seen: set[str] = {clean_root["text"].lower()}
    for idx, r in enumerate(replies):
        if not isinstance(r, dict):
            continue
        txt = str(r.get("text") or "").strip()[:320]
        if not txt or txt.lower() in seen:
            continue
        seen.add(txt.lower())
        clean_replies.append(
            {
                "handle": _clean_handle(r.get("handle"), f"@binh_luan_{idx + 1:02d}"),
                "text": txt,
                "likes": format_engagement_short(r.get("likes") or ""),
                "comments": format_engagement_short(r.get("comments") or ""),
            }
        )

    joined = clean_root["text"] + " " + " ".join(r["text"] for r in clean_replies[:10])
    resolved_topic = topic if topic in THREADS_TOPICS else auto_classify_topic(joined)
    score = (
        parse_engagement_count(clean_root["likes"])
        + parse_engagement_count(clean_root["comments"]) * 2
        + sum(parse_engagement_count(r["likes"]) for r in clean_replies)
        + len(clean_replies) * 15
    )
    short_title = (title or clean_root["text"]).strip()
    if len(short_title) > 72:
        short_title = short_title[:69].rsplit(" ", 1)[0] + "..."

    return {
        "id": f"thr_{uuid.uuid4().hex[:10]}",
        "title": short_title,
        "topic": resolved_topic,
        "topic_label": THREADS_TOPICS.get(resolved_topic, THREADS_TOPICS["khac"]),
        "source_url": str(source_url or "").strip(),
        "root_post": clean_root,
        "replies": clean_replies,
        "replies_count": len(clean_replies),
        "engagement_score": score,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def _clean_handle(raw: Any, fallback: str) -> str:
    s = re.sub(r"\s+", "_", str(raw or "").strip())
    if not s:
        return fallback
    if not s.startswith("@"):
        s = f"@{s}"
    return s[:40]


def _is_quality_comment(text: str) -> bool:
    t = str(text or "").strip()
    if len(t) < 10:
        return False
    if _JUNK_COMMENT_RE.match(t):
        return False
    if t.count("http://") + t.count("https://") > 0:
        return False
    words = [w for w in t.split() if not w.startswith("@")]
    return len(words) >= 3


def _score_comment(reply: dict[str, Any], topic_focus: str = "") -> float:
    txt = str(reply.get("text") or "").strip()
    likes = parse_engagement_count(reply.get("likes"))
    sub_cmts = parse_engagement_count(reply.get("comments"))
    score = likes * 1.0 + sub_cmts * 2.5
    # Reward punchy storytelling length (25..190 chars reads best on 9:16 card)
    n = len(txt)
    if 25 <= n <= 190:
        score += 120.0
    elif 15 <= n < 25 or 190 < n <= 260:
        score += 55.0
    # Reward contrast, humor, dialogue or twist markers
    low = txt.lower()
    for cue in ("nhưng", "ai ngờ", "xong", "kết quả", "hóa ra", "tưởng", "sếp", "mẹ", "chốt", "quê", ":))", "😂"):
        if cue in low:
            score += 28.0
    if topic_focus and topic_focus in _TOPIC_KEYWORDS:
        for kw in _TOPIC_KEYWORDS[topic_focus]:
            if kw in low:
                score += 35.0
    return score


def curate_threads_comments(
    item: dict[str, Any],
    *,
    max_replies: int = 5,
    topic_focus: str = "",
    include_cta: bool = True,
    llm_curate_fn: Callable[[dict[str, Any], list[dict[str, Any]], int], list[int] | None] | None = None,
) -> dict[str, Any]:
    """Select the sharpest/funniest replies, normalize TTS slang, and assign alternating multi-voice speakers."""
    root_post = item.get("root_post") or {}
    raw_replies = [r for r in (item.get("replies") or []) if isinstance(r, dict)]
    filtered = [r for r in raw_replies if _is_quality_comment(str(r.get("text") or ""))]

    limit = max(1, min(9, int(max_replies)))
    selected: list[dict[str, Any]] = []

    if llm_curate_fn is not None and len(filtered) > limit:
        try:
            candidates = filtered[:25]
            picked_indices = llm_curate_fn(root_post, candidates, limit)
            for idx in picked_indices or []:
                if type(idx) is int and 0 <= idx < len(candidates) and candidates[idx] not in selected:
                    selected.append(candidates[idx])
                    if len(selected) == limit:
                        break
        except Exception:
            selected = []

    ai_count = len(selected)
    if ai_count < limit:
        ranked = sorted(
            (reply for reply in filtered if reply not in selected),
            key=lambda r: _score_comment(r, topic_focus=topic_focus or str(item.get("topic") or "")),
            reverse=True,
        )
        selected.extend(ranked[:limit - ai_count])

    cards: list[dict[str, Any]] = []
    root_text = str(root_post.get("text") or item.get("title") or "").strip()
    cards.append(
        {
            "type": "post",
            "handle": _clean_handle(root_post.get("handle"), "@chu_thot"),
            "text": root_text,
            "narration": normalize_vi_slang_for_tts(root_text),
            "voice": MULTI_VOICES[0],
            "likes": str(root_post.get("likes") or "2.4K"),
            "comments": str(root_post.get("comments") or max(12, len(raw_replies))),
            "sfx": "ui_click",
            "pause_after_ms": 220,
        }
    )

    for idx, rep in enumerate(selected):
        r_txt = str(rep.get("text") or "").strip()
        # Cycle voices starting from index 1 so consecutive cards never share the same speaker
        voice = MULTI_VOICES[1 + (idx % (len(MULTI_VOICES) - 1))]
        cards.append(
            {
                "type": "reply",
                "handle": _clean_handle(rep.get("handle"), f"@binh_luan_{idx + 1:02d}"),
                "text": r_txt,
                "narration": normalize_vi_slang_for_tts(r_txt),
                "voice": voice,
                "likes": str(rep.get("likes") or ""),
                "comments": str(rep.get("comments") or ""),
                "sfx": "soft_pop" if idx % 2 == 0 else "pop",
                "pause_after_ms": 190,
            }
        )

    if include_cta:
        cta_voice = MULTI_VOICES[0] if (len(cards) % 2 == 1) else MULTI_VOICES[1]
        cta_text = "Còn bạn rơi vào cảnh này thì xử lý sao? Kể ở dưới bình luận nhé!"
        cards.append(
            {
                "type": "cta",
                "handle": "@ban_nghi_sao",
                "text": cta_text,
                "narration": cta_text,
                "voice": cta_voice,
                "likes": "",
                "comments": "",
                "sfx": "soft_whoosh",
                "pause_after_ms": 0,
            }
        )

    topic_key = topic_focus if topic_focus in THREADS_TOPICS else str(item.get("topic") or auto_classify_topic(root_text))
    return {
        "title": str(item.get("title") or root_text[:68]).strip(),
        "topic": topic_key,
        "topic_label": THREADS_TOPICS.get(topic_key, THREADS_TOPICS["khac"]),
        "total_candidates": len(raw_replies),
        "filtered_candidates": len(filtered),
        "ai_selected_count": ai_count,
        "cards": cards,
    }


def make_gemini_curator_fn(api_key: str, model: str) -> Callable[[dict[str, Any], list[dict[str, Any]], int], list[int] | None]:
    """Optional Gemini Flash JSON selector when user configured GEMINI_API_KEY."""
    def _pick(root_post: dict[str, Any], candidates: list[dict[str, Any]], limit: int) -> list[int] | None:
        from phase2_common import gemini_json

        numbered = "\n".join(
            f"[{i}] ({c.get('likes') or '0'} tim) {c.get('handle')}: {c.get('text')}"
            for i, c in enumerate(candidates)
        )
        prompt = (
            "Chọn danh sách bình luận Threads tiếng Việt hay nhất, hài hước/sắc sảo/kịch tính nhất và liên quan trực tiếp tới bài gốc "
            f"để dựng video Shorts 35-50 giây. Chọn tối đa {limit} bình luận theo thứ tự mạch cảm xúc tăng dần.\n\n"
            f"Bài gốc: {root_post.get('text')}\n\n"
            f"Ứng viên:\n{numbered}\n\n"
            'Trả về đúng JSON: {"selected_indices": [0, 2]}'
        )
        schema = {
            "type": "object",
            "properties": {
                "selected_indices": {
                    "type": "array",
                    "items": {"type": "integer"},
                }
            },
            "required": ["selected_indices"],
        }
        res = gemini_json([{"text": prompt}], schema=schema, model=model)
        if isinstance(res, dict) and isinstance(res.get("selected_indices"), list):
            return [x for x in res["selected_indices"] if type(x) is int]
        return None

    return _pick


# ── Inbox JSON persistence (projects/_threads_inbox.json) ─────────────────

def inbox_file_path(projects_dir: Path) -> Path:
    return projects_dir / "_threads_inbox.json"


def load_threads_inbox(projects_dir: Path, *, topic: str = "") -> list[dict[str, Any]]:
    p = inbox_file_path(projects_dir)
    if not p.is_file():
        return []
    try:
        raw = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    items = [x for x in (raw.get("items") or []) if isinstance(x, dict)]
    if topic and topic in THREADS_TOPICS:
        items = [x for x in items if x.get("topic") == topic]
    items.sort(key=lambda x: (int(x.get("engagement_score") or 0), str(x.get("created_at") or "")), reverse=True)
    return items


def save_threads_inbox_item(projects_dir: Path, item: dict[str, Any]) -> dict[str, Any]:
    projects_dir.mkdir(parents=True, exist_ok=True)
    p = inbox_file_path(projects_dir)
    existing = load_threads_inbox(projects_dir)
    # Deduplicate by identical root_post text
    root_norm = str((item.get("root_post") or {}).get("text") or "").strip().lower()
    kept = [x for x in existing if str((x.get("root_post") or {}).get("text") or "").strip().lower() != root_norm]
    kept.insert(0, item)
    atomic_json(p, {"items": kept[:200]})
    return item


def delete_threads_inbox_item(projects_dir: Path, item_id: str) -> bool:
    p = inbox_file_path(projects_dir)
    existing = load_threads_inbox(projects_dir)
    kept = [x for x in existing if str(x.get("id") or "") != item_id]
    if len(kept) == len(existing):
        return False
    atomic_json(p, {"items": kept})
    return True


def seed_sample_threads_inbox(projects_dir: Path) -> list[dict[str, Any]]:
    """Populate 3 high-engagement Vietnamese Threads topic examples for instant testing."""
    samples = [
        build_inbox_item(
            topic="cong_so",
            root_post={
                "handle": "@chuyen_cong_so",
                "text": "Câu nói kinh điển nhất của sếp lúc 5h25 chiều thứ Sáu làm bạn nhớ mãi không quên là gì?",
                "likes": "4.8K",
                "comments": "342",
            },
            replies=[
                {"handle": "@minh_dev", "text": "hóng", "likes": "2"},
                {"handle": "@linh_design", "text": "Em ơi sửa nhẹ giúp anh cái banner này 5 phút thôi, thứ Hai khách xem rồi mà tới Chủ nhật anh mới gửi feedback.", "likes": "1.9K", "comments": "46"},
                {"handle": "@tuan_ke_toan", "text": "Cty mình là gia đình mà em, cuối tuần rảnh ôm laptop lên cty ngồi cho vui chứ ở nhà làm j.", "likes": "1.4K", "comments": "31"},
                {"handle": "@ha_marketing", "text": "Anh ko ép làm cuối tuần đâu, sáng thứ Hai 8h có bản hoàn chỉnh trên bàn anh là đc.", "likes": "2.2K", "comments": "58"},
                {"handle": "@nam_intern", "text": "Đợt trc sếp nhắn câu y hệt lúc mình đang dắt xe ra hầm, kết quả nguyên phòng nhìn nhau tắt đt giả vờ mất sóng trong thang máy.", "likes": "980", "comments": "19"},
            ],
        ),
        build_inbox_item(
            topic="hai_huoc",
            root_post={
                "handle": "@pha_que_do",
                "text": "Kể lại khoảnh khắc quê độ nhất ngoài quán cà phê khiến bạn muốn độn thổ ngay tại chỗ đi mn!",
                "likes": "6.2K",
                "comments": "518",
            },
            replies=[
                {"handle": "@vy_hay_quen", "text": "Đeo tai nghe bluetooth tưởng đã kết nối, bật nhạc remix giật đùng đùng cả quán quay lại nhìn còn mình vẫn gật gù thưởng thức.", "likes": "3.1K", "comments": "74"},
                {"handle": "@khoa_lat_dat", "text": "Thấy cửa kính sạch quá tưởng lối đi mở sẵn, bước dứt khoát một phát cụng trán kêu cái cốp vang cả tầng trệt.", "likes": "2.5K", "comments": "52"},
                {"handle": "@anh_thu", "text": "Khách bàn bên vẫy nhân viên tính tiền, mình tưởng người quen lâu ngày ko gặp nên cười tươi vẫy lại tận 10 giây.", "likes": "1.8K", "comments": "29"},
            ],
        ),
        build_inbox_item(
            topic="doi_song",
            root_post={
                "handle": "@goc_tai_chinh",
                "text": "Lương 12 triệu ở thành phố lớn có thật sự để dành được 5 triệu mỗi tháng không mọi người?",
                "likes": "3.5K",
                "comments": "410",
            },
            replies=[
                {"handle": "@hieu_tro", "text": "Để dành đc chứ, miễn là ăn cơm nhà bố mẹ, ở nhà bố mẹ và đi xe xăng bố mẹ đổ đầy bình.", "likes": "2.7K", "comments": "63"},
                {"handle": "@ngoc_chi_tieu", "text": "Mình tự nấu ăn mang đi làm, thuê phòng ghép 2tr2, cắt hẳn trà sữa chiều là cuối tháng vẫn cất gọn đc 4tr5.", "likes": "940", "comments": "41"},
                {"handle": "@bao_real", "text": "Tháng nào cx lập bảng Excel tiết kiệm 5 triệu rất chi tiết, xong đám cưới bạn thân 3 cái thiệp là âm luôn vào tháng sau.", "likes": "1.6K", "comments": "28"},
            ],
        ),
    ]
    for s in reversed(samples):
        save_threads_inbox_item(projects_dir, s)
    return load_threads_inbox(projects_dir)


def search_threads_by_keyword(
    keyword: str,
    *,
    topic: str = "",
    apify_token: str = "",
    max_items: int = 5,
) -> list[dict[str, Any]]:
    """Optional cloud keyword fetch via Apify Threads Scraper when APIFY_API_TOKEN is configured."""
    kw = str(keyword or "").strip()
    if not kw:
        raise ValueError("Vui lòng nhập từ khóa cần tìm trên Threads.")
    token = str(apify_token or "").strip()
    if not token:
        raise RuntimeError(
            "Chưa điền khóa Apify trong Cài đặt → Nâng cao & Kết nối. "
            "Bạn có thể dùng Tiện ích Chrome 1-Click hoặc Dán nhanh văn bản hoàn toàn miễn phí!"
        )

    url = f"https://api.apify.com/v2/acts/apify~threads-scraper/run-sync-get-dataset-items?token={token}"
    payload = json.dumps({"searchQueries": [kw], "maxItems": max(1, min(15, max_items))}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            rows = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Không gọi được Apify Threads ({exc.code}). Kiểm tra lại khóa API.") from exc
    except Exception as exc:
        raise RuntimeError(f"Lỗi kết nối tìm kiếm Threads theo từ khóa: {exc}") from exc

    results: list[dict[str, Any]] = []
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            txt = str(row.get("text") or row.get("caption") or "").strip()
            if not txt:
                continue
            raw_replies = row.get("replies") if isinstance(row.get("replies"), list) else []
            results.append(
                build_inbox_item(
                    root_post={
                        "handle": row.get("username") or row.get("author") or "@threads_vn",
                        "text": txt,
                        "likes": row.get("likeCount") or row.get("likes") or "",
                        "comments": row.get("replyCount") or row.get("comments") or len(raw_replies),
                    },
                    replies=[
                        {
                            "handle": r.get("username") or "@binh_luan",
                            "text": r.get("text") or "",
                            "likes": r.get("likeCount") or "",
                        }
                        for r in raw_replies
                        if isinstance(r, dict) and r.get("text")
                    ],
                    topic=topic,
                    source_url=str(row.get("url") or ""),
                )
            )
    return results
