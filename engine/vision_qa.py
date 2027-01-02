"""Automated Vision QA gate and 2x5 contact sheet builder for integrated full-frame Shorts images."""
from __future__ import annotations

import base64
import json
from phase2_common import digest
from io import BytesIO
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageDraw, ImageFont, ImageOps

from phase2_common import ROOT, STRING, STRINGS, atomic_json, env, gemini_json, get_vision_qa_models, object_schema

VISION_QA_SCHEMA = object_schema(
    {
        "passed": {"type": "boolean"},
        "score": {"type": "integer"},
        "defects": STRINGS,
        "fix_instruction_en": STRING,
    }
)

DEFAULT_MASCOT_REF = ROOT / "assets" / "mascot" / "nguoi_que_giai_ma_ref.png"


def get_mascot_ref_path() -> Path | None:
    """Resolve optional mascot reference image from MASCOT_REF_IMAGE env or default repo path."""
    raw = env("MASCOT_REF_IMAGE")
    if raw:
        p = Path(raw)
        if p.is_file():
            return p
    if DEFAULT_MASCOT_REF.is_file():
        return DEFAULT_MASCOT_REF
    return None


def _encode_image_part(image_path: Path, max_side: int = 1024) -> dict[str, Any]:
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        rgb.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        buf = BytesIO()
        rgb.save(buf, format="JPEG", quality=85)
    return {
        "inlineData": {
            "mimeType": "image/jpeg",
            "data": base64.b64encode(buf.getvalue()).decode("ascii"),
        }
    }


def inspect_scene_image(
    image_path: str | Path,
    scene: dict[str, Any],
    mascot_ref_path: str | Path | None = None,
    llm_fn: Callable[..., dict[str, Any]] | None = None,
    render_mode: str = "sprite_overlay",
    cache_dir: Path | None = None,
) -> dict[str, Any]:
    """Inspect a generated 9:16 scene image (empty background in sprite_overlay, full-frame in integrated_ai)."""
    img_p = Path(image_path)
    if not img_p.is_file():
        return {
            "passed": False,
            "score": 0,
            "defects": ["Image file missing"],
            "fix_instruction_en": "Regenerate the complete vertical 9:16 scene image clearly.",
        }

    parts: list[dict[str, Any]] = [_encode_image_part(img_p)]
    summary = {
        "id": scene.get("id"),
        "narration": scene.get("narration", ""),
        "visual_action": scene.get("visual_action", ""),
        "cast_ids": scene.get("cast_ids") if isinstance(scene.get("cast_ids"), list) else scene.get("character_ids", []),
        "required_props": scene.get("required_props", []),
        "shot_type": scene.get("shot_type", ""),
    }

    if str(render_mode or "sprite_overlay").strip().lower() == "sprite_overlay":
        ctx_desc = str(((scene.get("image_prompt_context") or {}).get("description")) or "").strip()
        bg_summary = {
            "id": scene.get("id"),
            "location": scene.get("location_key") or scene.get("location_id") or "",
            "scene_mood_light": scene.get("scene_mood_light", ""),
            "shot_type": scene.get("shot_type", ""),
            "bg_description": ctx_desc,
        }
        requirements = json.dumps({k: v for k, v in bg_summary.items() if v}, ensure_ascii=False, separators=(",", ":"))
        prompt = (
            "You are a strict Empty-Background QA Inspector for 'Que Xưởng Phim' (2D stickmen, handheld props, and UI/graphic cards are composited LATER in code!).\n"
            "Inspect this vertical 9:16 EMPTY BACKGROUND image against ALL 4 mandatory criteria:\n"
            "1. ZERO PEOPLE / ZERO STICKMEN (CRITICAL): FAIL IMMEDIATELY if ANY person, human, stickman, cartoon character, face, silhouette, or hands appear anywhere in the image. "
            "If failed here, set fix_instruction_en = 'Remove ALL people, stickmen, and characters completely; render only the empty 2D background environment.'\n"
            "2. NO GARBAGE TEXT / HEX CODES: FAIL if ANY letters, numbers, rubber-stamp codes (like '2E10'), '#HEX', truncated English text, signage words, or AI gibberish appear.\n"
            "3. ENVIRONMENT & BACKGROUND SETTING (NEVER FAIL FOR OVERLAYS): Characters, handheld character props (smartphone/phone, wallet/ví_tiền, coffee, money, card, bag, box, watch), "
            "UI mockups (mockup_*), price tags/numbers/strikethroughs (600K, 50%, charts like biểu_đồ_giá), and text boards (bảng_phấn writing) are overlaid LATER in code and text/numbers are FORBIDDEN in AI backgrounds. "
            "NEVER fail an empty background for missing characters, handheld props, UI mockups, charts, price tags, or text. "
            "Background set-pieces and thematic storytelling objects (e.g. anchor, desk, bed, sofa, lamp, shelves, spotlight, cafe counter) placed cleanly on one side or in the background are ALLOWED and desirable — do NOT fail them for being present. "
            "Only FAIL here if the physical room/environment/lighting is completely wrong, blank/solid white, severely corrupted/unusable, or clashes with the bright orange hoodie (e.g. solid orange/red wall or harsh magenta neon).\n"
            "4. CLEAR OPEN FLOOR SPACE: FAIL if a table/desk/giant prop blocks the foreground character placement zone (when props sit on one side, the foreground floor where the stickman stands must be open and unobstructed).\n\n"
            "Return JSON {passed, score (1-10), defects (short list), fix_instruction_en (concise concrete English fix if failed, else empty)}.\n"
            f"Background scene requirements: {requirements}"
        )
    else:
        requirements = json.dumps({k: v for k, v in summary.items() if v}, ensure_ascii=False, separators=(",", ":"))
        ref_note = ""
        if mascot_ref_path and Path(mascot_ref_path).is_file():
            parts.append(_encode_image_part(Path(mascot_ref_path), max_side=512))
            ref_note = "The second image is the locked mascot reference (nguoi_que_giai_ma)."
        cast_ids = summary["cast_ids"] or []
        mascot_rule_line = (
            "3. MASCOT CONSISTENCY: 'nguoi_que_giai_ma' MUST be a 2D flat white stickman with thick black outline, bald smooth round white head (NO hair), head resting directly on the hoodie with no visible neck, round black glasses, plain bright orange pullover hoodie (no text), black pants.\n"
            if "nguoi_que_giai_ma" in cast_ids
            else "3. MASCOT CONSISTENCY: SKIP (main orange-hoodie mascot is NOT in this scene's cast_ids — do NOT require orange hoodie or bald head on side characters).\n"
        )
        prompt = (
            "You are a strict Visual QA Inspector for the Vietnamese YouTube Shorts channel 'Người Que Giải Mã'. "
            f"{ref_note}\n"
            "Inspect the generated vertical 9:16 frame against ALL 5 mandatory criteria:\n"
            "1. NO GARBAGE TEXT / HEX CODES: Fail if ANY letters, numbers, rubber-stamp codes (like '2E10'), '#HEX', truncated English text, signage words, or AI gibberish appear.\n"
            "2. 1-TO-1 PROPS & PHYSICAL STATE: Fail if a key object/state required by visual_action/required_props is missing or wrong (e.g., empty frying pan when egg is required, glossy intact car mirror when melted plastic is required, convex facade when concave is required).\n"
            + mascot_rule_line
            + "4. SIDE CHARACTER ROLE: Civilian side characters must match their role outfit (e.g. architect = dark turtleneck/suit + square glasses + blueprints, NEVER a police/security cap or badge).\n"
            "5. PHYSICS & 9:16 FRAMING: Characters must stand/sit firmly on the floor/ground (not tilted sideways floating mid-air, not clipping through tables/pans, head not cropped, no cropped horizontal diagram).\n\n"
            "Return JSON {passed, score (1-10), defects (short list), fix_instruction_en (concise concrete English fix if failed, else empty)}.\n"
            f"Scene requirements: {requirements}"
        )
    parts.append({"text": prompt})

    caller = llm_fn or gemini_json
    used_meta: dict[str, Any] = {}
    models = get_vision_qa_models()
    cached = None
    if cache_dir is not None and llm_fn is None:
        key = digest([parts, VISION_QA_SCHEMA, models, 0.1])
        cached = cache_dir / ("vision-" + key + ".json")
        try:
            hit = json.loads(cached.read_text(encoding="utf8"))
        except (OSError, ValueError):
            hit = {}
        if isinstance(hit, dict) and hit.get("key") == key and isinstance(hit.get("result"), dict) and hit.get("hash") == digest(hit["result"]):
            return hit["result"]
    if llm_fn is None:
        try:
            raw = caller(
                parts,
                VISION_QA_SCHEMA,
                temperature=0.1,
                model_candidates=models,
                used_model_out=used_meta,
            )
        except Exception as exc:
            print(f"[WARN] [VISION_QA] skipped for {summary.get('id')} ({type(exc).__name__}: {exc})", flush=True)
            return {
                "passed": False,
                "score": 0,
                "defects": [f"vision_qa_unavailable:{type(exc).__name__}"],
                "fix_instruction_en": "",
                "qa_skipped": True,
            }
    else:
        raw = caller(parts, VISION_QA_SCHEMA)

    if not isinstance(raw, dict):
        return {
            "passed": False,
            "score": 0,
            "defects": ["Invalid Vision QA response"],
            "fix_instruction_en": "Keep frame clean, strictly zero text, match action and props accurately.",
        }
    score = max(0, min(10, int(raw.get("score") or 0)))
    defects = [str(d).strip() for d in (raw.get("defects") or []) if str(d).strip()]
    passed = bool(raw.get("passed")) and score >= 7
    out: dict[str, Any] = {
        "passed": passed,
        "score": score,
        "defects": defects,
        "fix_instruction_en": str(raw.get("fix_instruction_en") or "").strip(),
    }
    if used_meta.get("model"):
        out["model"] = used_meta["model"]
    if cached is not None and out["passed"]:
        try:
            cached.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(cached, {"key":key,"result":out,"hash":digest(out)})
        except OSError:
            print("[WARN] Không lưu được cache Vision QA.", flush=True)
    return out


def save_qa_report(project_dir: Path, report: dict[str, Any]) -> Path:
    out = Path(project_dir) / "qa_report.json"
    atomic_json(out, report)
    return out


def build_contact_sheet(
    project_dir: Path,
    scenes: list[dict[str, Any]],
    qa_scenes: dict[str, dict[str, Any]] | None = None,
    out_path: Path | None = None,
    cols: int = 5,
    cell_size: tuple[int, int] = (270, 480),
) -> Path:
    """Build a 2x5 numbered JPEG contact sheet with [PASS]/[WARN] badges for quick 5-second human review."""
    pdir = Path(project_dir)
    scenes_dir = pdir / "scenes"
    qa_map = qa_scenes or {}
    count = max(1, len(scenes))
    rows = (count + cols - 1) // cols
    cw, ch = cell_size
    pad = 12
    sheet = Image.new("RGB", (cols * cw + (cols + 1) * pad, rows * ch + (rows + 1) * pad), (15, 23, 42))
    draw = ImageDraw.Draw(sheet)

    font_path = ROOT / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"
    try:
        font = ImageFont.truetype(str(font_path), 24) if font_path.is_file() else ImageFont.load_default()
    except OSError:
        font = ImageFont.load_default()

    for idx, sc in enumerate(scenes):
        sid = str(sc.get("id") or f"scene_{idx + 1:02d}")
        r, c = divmod(idx, cols)
        x0 = pad + c * (cw + pad)
        y0 = pad + r * (ch + pad)
        img_file = next(
            (scenes_dir / f"{sid}{ext}" for ext in (".png", ".jpg", ".jpeg", ".webp") if (scenes_dir / f"{sid}{ext}").is_file()),
            None,
        )
        if img_file:
            with Image.open(img_file) as im:
                thumb = ImageOps.fit(im.convert("RGB"), (cw, ch), method=Image.Resampling.LANCZOS)
            sheet.paste(thumb, (x0, y0))
        else:
            draw.rectangle((x0, y0, x0 + cw, y0 + ch), fill=(30, 41, 59))

        qa_entry = qa_map.get(sid) or {}
        if qa_entry.get("fallback"):
            label = f"{idx + 1:02d} [FALLBACK]"
            bg_col = (217, 119, 6)
        elif qa_entry.get("passed", True):
            label = f"{idx + 1:02d} [PASS]"
            bg_col = (22, 163, 74)
        else:
            label = f"{idx + 1:02d} [FAIL]"
            bg_col = (220, 38, 38)
        tw_lbl = draw.textlength(label, font=font)
        pill_x1 = min(x0 + cw - 8, int(round(x0 + 32 + tw_lbl)))
        draw.rounded_rectangle((x0 + 8, y0 + 8, pill_x1, y0 + 44), radius=8, fill=bg_col)
        draw.text((x0 + 16, y0 + 13), label, fill=(255, 255, 255), font=font)

    target = out_path or (pdir / "contact_sheet.jpg")
    sheet.save(target, format="JPEG", quality=88)
    return target


def render_procedural_cool_fallback_bg(
    out_path: str | Path,
    width: int = 1080,
    height: int = 1920,
    seed_idx: int = 0,
) -> Path:
    """Clean 100% full-bleed cool deep navy/slate/teal fallback when Vision QA exhausts retries."""
    import numpy as np
    from PIL import ImageFilter

    palettes = (
        ((10, 22, 42), (18, 44, 68), (34, 211, 238)),
        ((12, 28, 46), (14, 52, 62), (45, 212, 191)),
        ((14, 24, 48), (24, 42, 74), (56, 189, 248)),
    )
    top_rgb, bot_rgb, acc_rgb = palettes[int(seed_idx) % len(palettes)]
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    t = np.array(top_rgb, dtype=np.float32)[None, None, :]
    b = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    arr = np.broadcast_to(t * (1.0 - y) + b * y, (height, width, 3)).copy()
    xs = np.linspace(-1.0, 1.0, width, dtype=np.float32)[None, :, None]
    ys = np.linspace(-1.0, 1.0, height, dtype=np.float32)[:, None, None]
    vig = 1.0 - 0.22 * np.clip(xs * xs * 0.8 + ys * ys * 0.6, 0.0, 1.2)
    img = Image.fromarray(np.clip(arr * vig, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")

    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for k in range(4):
        cx = int(width * (0.18 + ((seed_idx * 3 + k * 23) % 64) / 100.0))
        cy = int(height * (0.14 + ((seed_idx * 7 + k * 19) % 48) / 100.0))
        r = int(min(width, height) * (0.10 + (k % 3) * 0.06))
        gd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(acc_rgb[0], acc_rgb[1], acc_rgb[2], 24))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=48))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(img, glow).convert("RGB").save(out, "PNG")
    return out


def validate_anti_repeat_backgrounds(
    scenes: list[dict[str, Any]],
    bg_paths: list[str | Path],
    *,
    max_consecutive_run: int = 2,
    max_usage_ratio: float = 0.30,
) -> dict[str, Any]:
    """Project-level anti-repeat validator for background files and location_keys."""
    from collections import Counter

    violations: list[str] = []
    norm_bgs = [str(Path(p).name if p else "") for p in bg_paths]
    if len(scenes) >= 2 and len(norm_bgs) >= 2:
        for i in range(1, len(norm_bgs)):
            if norm_bgs[i] and norm_bgs[i] == norm_bgs[i - 1]:
                violations.append(f"consecutive_duplicate_bg:scene_{i:02d}==scene_{i + 1:02d}({norm_bgs[i]})")

    best_run = 1 if norm_bgs else 0
    cur_run = 1
    for i in range(1, len(norm_bgs)):
        if norm_bgs[i] and norm_bgs[i] == norm_bgs[i - 1]:
            cur_run += 1
        else:
            cur_run = 1
        best_run = max(best_run, cur_run)
    if best_run > max_consecutive_run:
        violations.append(f"max_consecutive_bg_run:{best_run}>{max_consecutive_run}")

    loc_run = 1
    for i in range(1, len(scenes)):
        la = str(scenes[i - 1].get("location_key") or scenes[i - 1].get("location_id") or "").strip().lower()
        lb = str(scenes[i].get("location_key") or scenes[i].get("location_id") or "").strip().lower()
        if la and lb and la == lb:
            loc_run += 1
            if loc_run > max_consecutive_run:
                violations.append(f"max_consecutive_location_run:{lb}({loc_run}>{max_consecutive_run})")
        else:
            loc_run = 1

    counts = Counter(b for b in norm_bgs if b)
    total = max(1, len(norm_bgs))
    worst_ratio = max((c / float(total) for c in counts.values()), default=0.0)
    if len(norm_bgs) >= 4 and worst_ratio > max_usage_ratio:
        top_bg, top_c = counts.most_common(1)[0]
        violations.append(f"bg_usage_ratio:{top_bg}({top_c}/{total}={worst_ratio:.2f}>{max_usage_ratio:.2f})")

    return {
        "passed": not violations,
        "violations": violations,
        "max_consecutive_run": best_run,
        "max_usage_ratio": round(worst_ratio, 3),
    }


def check_bg_host_contrast(
    img_or_path: str | Path | Image.Image,
    *,
    host_zone: tuple[float, float, float, float] = (0.18, 0.25, 0.82, 0.72),
    max_orange_ratio: float = 0.20,
) -> dict[str, Any]:
    """Validate background behind host_cam is cool/contrasting (NO orange/red walls) and clean at top 3%."""
    import numpy as np

    img = Image.open(img_or_path) if not isinstance(img_or_path, Image.Image) else img_or_path
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    h, w, _ = rgb.shape
    x0, y0, x1, y1 = (
        int(round(w * host_zone[0])),
        int(round(h * host_zone[1])),
        int(round(w * host_zone[2])),
        int(round(h * host_zone[3])),
    )
    zone = rgb[max(0, y0):max(1, y1), max(0, x0):max(1, x1)]
    r, g, b = zone[..., 0], zone[..., 1], zone[..., 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin
    sat = np.where(cmax > 1e-4, delta / np.maximum(cmax, 1e-4), 0.0)
    # Hue in degrees [0, 360)
    hue = np.zeros_like(cmax)
    mask_r = (delta > 1e-4) & (cmax == r)
    hue[mask_r] = (60.0 * ((g[mask_r] - b[mask_r]) / delta[mask_r])) % 360.0
    is_orange_red = mask_r & ((hue <= 36.0) | (hue >= 332.0)) & (sat >= 0.28) & (cmax >= 0.42)
    orange_ratio = float(is_orange_red.mean())

    mean_r, mean_g, mean_b = float(r.mean() * 255), float(g.mean() * 255), float(b.mean() * 255)
    warm_dominant = (mean_r - mean_b > 42.0) and (mean_r - mean_g > 18.0) and (mean_r > 135.0)

    # Check top 3% edge strip for stray coral/orange leak or abrupt cut bar vs row band at 6%..12%
    top_h = max(4, int(round(h * 0.03)))
    inner_y0 = max(top_h + 2, int(round(h * 0.06)))
    inner_y1 = max(inner_y0 + 4, int(round(h * 0.12)))
    top_strip = rgb[:top_h] * 255.0
    inner_band = rgb[inner_y0:inner_y1] * 255.0
    top_mean = top_strip.mean(axis=(0, 1))
    inner_mean = inner_band.mean(axis=(0, 1))
    top_delta = float(np.linalg.norm(top_mean - inner_mean))
    top_warm = (top_mean[0] - top_mean[2] > 50.0) and (top_mean[0] > 140.0)
    top_strip_anomaly = bool(top_delta > 65.0 and top_warm)

    violations: list[str] = []
    if orange_ratio > max_orange_ratio or warm_dominant:
        violations.append(f"orange_red_bg_behind_host(orange_ratio={orange_ratio:.2f},mean_rgb=({mean_r:.0f},{mean_g:.0f},{mean_b:.0f}))")
    if top_strip_anomaly:
        violations.append(f"top_3pct_strip_anomaly(delta={top_delta:.1f},top_rgb=({top_mean[0]:.0f},{top_mean[1]:.0f},{top_mean[2]:.0f}))")

    return {
        "passed": not violations,
        "orange_ratio": round(orange_ratio, 4),
        "warm_dominant": bool(warm_dominant),
        "top_strip_anomaly": top_strip_anomaly,
        "violations": violations,
    }


def sanitize_bg_top_strip(img: Image.Image, strip_ratio: float = 0.045) -> Image.Image:
    """Crop away stray orange/cut artifact bars inside top 0..4% and rescale cleanly full-bleed."""
    report = check_bg_host_contrast(img)
    if not report.get("top_strip_anomaly"):
        return img
    w, h = img.size
    cut_y = max(4, int(round(h * strip_ratio)))
    return img.crop((0, cut_y, w, h)).resize((w, h), Image.Resampling.LANCZOS)
