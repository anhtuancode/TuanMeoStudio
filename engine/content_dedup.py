"""Zero-cost ($0) local duplicate content & hook similarity detector."""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

VI_EN_STOPWORDS = frozenset(
    {
        "la",
        "va",
        "cua",
        "nhung",
        "trong",
        "mot",
        "cac",
        "cho",
        "voi",
        "tu",
        "khi",
        "da",
        "se",
        "co",
        "khong",
        "bi",
        "duoc",
        "ve",
        "den",
        "nay",
        "do",
        "ban",
        "tai",
        "sao",
        "gi",
        "the",
        "and",
        "for",
        "with",
        "this",
        "that",
    }
)


def normalize_vi_text(text: str) -> str:
    """Strip Vietnamese diacritics, map đ/Đ -> d, lowercase, collapse spaces."""
    raw = str(text or "").replace("đ", "d").replace("Đ", "d")
    decomposed = unicodedata.normalize("NFD", raw)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", " ", stripped.lower()).strip()
    return re.sub(r"\s+", " ", cleaned)


def tokenize_vi(text: str) -> list[str]:
    """Tokenize normalized Vietnamese/English text and drop common stopwords."""
    norm = normalize_vi_text(text)
    if not norm:
        return []
    tokens: list[str] = []
    for tok in norm.split():
        if tok in VI_EN_STOPWORDS:
            continue
        if len(tok) >= 2 or tok.isdigit():
            tokens.append(tok)
    return tokens


def char_ngrams(text: str, n: int = 3) -> Counter:
    """Build character n-gram frequency counter over space-collapsed normalized text."""
    compact = normalize_vi_text(text).replace(" ", "")
    if not compact:
        return Counter()
    if len(compact) < n:
        return Counter({compact: 1})
    return Counter(compact[i : i + n] for i in range(len(compact) - n + 1))


def _cosine_similarity(c1: Counter, c2: Counter) -> float:
    if not c1 or not c2:
        return 0.0
    common = set(c1.keys()) & set(c2.keys())
    if not common:
        return 0.0
    dot = sum(c1[k] * c2[k] for k in common)
    norm1 = math.sqrt(sum(v * v for v in c1.values()))
    norm2 = math.sqrt(sum(v * v for v in c2.values()))
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0
    return dot / (norm1 * norm2)


def text_similarity(a: str, b: str) -> float:
    """Weighted similarity (0..1) combining token Jaccard (60%) and 3-gram cosine (40%)."""
    na = normalize_vi_text(a)
    nb = normalize_vi_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0

    ta = set(tokenize_vi(a))
    tb = set(tokenize_vi(b))
    trigram_cos = _cosine_similarity(char_ngrams(a, 3), char_ngrams(b, 3))
    if not ta and not tb:
        return round(trigram_cos, 4)

    union = ta | tb
    jaccard = (len(ta & tb) / len(union)) if union else 0.0
    score = 0.60 * jaccard + 0.40 * trigram_cos
    return round(min(1.0, max(0.0, score)), 4)


def _read_json_safe(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def extract_project_fingerprint(slug: str, proj_dir: Path) -> dict[str, Any]:
    """Extract lightweight title/style/hook/duration fingerprint for a project folder."""
    data = _read_json_safe(proj_dir / "project.json")
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    title = str(meta.get("title") or slug).strip()
    style_ref = str(data.get("style_ref") or meta.get("style") or "").strip()
    archived = bool(meta.get("archived", False))

    hook_text = ""
    scenes = data.get("scenes") if isinstance(data.get("scenes"), list) else []
    if scenes and isinstance(scenes[0], dict):
        hook_text = str(scenes[0].get("narration") or "").strip()
        if not hook_text:
            first_sid = str(scenes[0].get("id") or "scene_01")
            locs = data.get("localizations") if isinstance(data.get("localizations"), dict) else {}
            vi_block = locs.get("vi") if isinstance(locs.get("vi"), dict) else {}
            scenes_text = vi_block.get("scenes_text") if isinstance(vi_block.get("scenes_text"), dict) else {}
            st = scenes_text.get(first_sid) if isinstance(scenes_text.get(first_sid), dict) else {}
            hook_text = str(st.get("narration") or "").strip()

    duration_s: float | None = None
    for qa_rel in (Path(".build_tmp") / "vi" / "qa_report.json", Path(".build_tmp") / "qa_report.json"):
        qa = _read_json_safe(proj_dir / qa_rel)
        metrics = qa.get("metrics") if isinstance(qa.get("metrics"), dict) else {}
        raw_dur = metrics.get("duration_s")
        if raw_dur is not None:
            try:
                duration_s = round(float(raw_dur), 1)
                break
            except (TypeError, ValueError):
                pass

    return {
        "slug": slug,
        "title": title,
        "style_ref": style_ref,
        "archived": archived,
        "hook_text": hook_text,
        "duration_s": duration_s,
    }


def scan_library_duplicates(
    fingerprints: list[dict[str, Any]],
    *,
    title_warn: float = 0.55,
    title_high: float = 0.75,
    hook_warn: float = 0.60,
) -> dict[str, Any]:
    """Compare all active projects pairwise by title and opening hook similarity."""
    active = [fp for fp in fingerprints if not fp.get("archived")]
    pairs: list[dict[str, Any]] = []
    peers_map: dict[str, list[dict[str, Any]]] = {}

    for i in range(len(active)):
        a = active[i]
        a_hook_tokens = tokenize_vi(str(a.get("hook_text") or ""))
        for j in range(i + 1, len(active)):
            b = active[j]
            title_sim = text_similarity(str(a.get("title") or ""), str(b.get("title") or ""))

            b_hook_tokens = tokenize_vi(str(b.get("hook_text") or ""))
            if len(a_hook_tokens) >= 4 and len(b_hook_tokens) >= 4:
                hook_sim = text_similarity(str(a.get("hook_text") or ""), str(b.get("hook_text") or ""))
            else:
                hook_sim = 0.0

            title_hit = title_sim >= title_warn
            hook_hit = hook_sim >= hook_warn
            if not title_hit and not hook_hit:
                continue

            score = max(title_sim, hook_sim * 0.95)
            similarity_pct = int(round(score * 100))
            severity = "high" if (title_sim >= title_high or hook_sim >= 0.80) else "warning"
            if title_hit and hook_hit:
                match_type = "both"
                reason_vi = f"Trùng cả tiêu đề và câu mở đầu ({similarity_pct}%)"
            elif title_hit:
                match_type = "title"
                pct_t = int(round(title_sim * 100))
                if severity == "high":
                    reason_vi = f"Tiêu đề trùng lặp cao ({pct_t}%)"
                else:
                    reason_vi = f"Tiêu đề gần giống nhau ({pct_t}%)"
            else:
                match_type = "hook"
                pct_h = int(round(hook_sim * 100))
                reason_vi = f"Câu mở đầu (Hook) tương đồng ({pct_h}%)"

            pair = {
                "slug_a": a["slug"],
                "title_a": a["title"],
                "slug_b": b["slug"],
                "title_b": b["title"],
                "similarity_pct": similarity_pct,
                "title_similarity_pct": int(round(title_sim * 100)),
                "hook_similarity_pct": int(round(hook_sim * 100)),
                "match_type": match_type,
                "severity": severity,
                "reason_vi": reason_vi,
            }
            pairs.append(pair)

            peers_map.setdefault(a["slug"], []).append(
                {
                    "slug": b["slug"],
                    "title": b["title"],
                    "similarity_pct": similarity_pct,
                    "match_type": match_type,
                    "severity": severity,
                }
            )
            peers_map.setdefault(b["slug"], []).append(
                {
                    "slug": a["slug"],
                    "title": a["title"],
                    "similarity_pct": similarity_pct,
                    "match_type": match_type,
                    "severity": severity,
                }
            )

    pairs.sort(key=lambda x: x["similarity_pct"], reverse=True)
    by_slug: dict[str, dict[str, Any]] = {}
    for slug, peers in peers_map.items():
        peers.sort(key=lambda x: x["similarity_pct"], reverse=True)
        max_pct = peers[0]["similarity_pct"]
        sev = "high" if any(p["severity"] == "high" for p in peers) else "warning"
        by_slug[slug] = {
            "max_similarity_pct": max_pct,
            "severity": sev,
            "peers": [
                {
                    "slug": p["slug"],
                    "title": p["title"],
                    "similarity_pct": p["similarity_pct"],
                    "match_type": p["match_type"],
                }
                for p in peers
            ],
        }

    high_count = sum(1 for p in pairs if p["severity"] == "high")
    warning_count = sum(1 for p in pairs if p["severity"] == "warning")
    return {
        "pair_count": len(pairs),
        "high_count": high_count,
        "warning_count": warning_count,
        "pairs": pairs,
        "by_slug": by_slug,
    }


def check_idea_duplicates(
    query_text: str,
    fingerprints: list[dict[str, Any]],
    schedules: list[dict[str, Any]] | None = None,
    *,
    threshold: float = 0.45,
    limit: int = 5,
    exclude_slug: str | None = None,
) -> dict[str, Any]:
    """Check a proposed idea/title/hook against existing projects and scheduled/published videos."""
    q = str(query_text or "").strip()
    if not q or not normalize_vi_text(q):
        return {"has_high_duplicate": False, "has_warning": False, "matches": []}

    best_by_slug: dict[str, dict[str, Any]] = {}

    def _record(
        *,
        slug: str,
        title: str,
        source: str,
        score: float,
        matched_on: str,
    ) -> None:
        if exclude_slug and slug == exclude_slug:
            return
        if score < threshold:
            return
        pct = int(round(score * 100))
        severity = "high" if pct >= 75 else ("warning" if pct >= 55 else "low")
        existing = best_by_slug.get(slug)
        if existing is None or pct > existing["similarity_pct"]:
            best_by_slug[slug] = {
                "slug": slug,
                "title": title,
                "source": source,
                "similarity_pct": pct,
                "severity": severity,
                "matched_on": matched_on,
            }

    for fp in fingerprints:
        slug = str(fp.get("slug") or "")
        title = str(fp.get("title") or slug)
        title_sim = text_similarity(q, title)
        hook_text = str(fp.get("hook_text") or "")
        hook_sim = text_similarity(q, hook_text) if len(tokenize_vi(hook_text)) >= 4 else 0.0
        if hook_sim > title_sim:
            _record(slug=slug, title=title, source="project", score=hook_sim, matched_on="hook")
        else:
            _record(slug=slug, title=title, source="project", score=title_sim, matched_on="title")

    for sched in schedules or []:
        slug = str(sched.get("project_slug") or "")
        title = str(sched.get("title") or slug)
        if not title:
            continue
        score = text_similarity(q, title)
        _record(slug=slug or title, title=title, source="youtube", score=score, matched_on="title")

    matches = sorted(best_by_slug.values(), key=lambda x: x["similarity_pct"], reverse=True)[:limit]
    return {
        "has_high_duplicate": any(m["severity"] == "high" for m in matches),
        "has_warning": any(m["severity"] in ("high", "warning") for m in matches),
        "matches": matches,
    }
