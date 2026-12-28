"""Pure-code $0 Whiteboard Live Sketch renderer (SerialPen organic strokes, Pillow + FFmpeg pipe)."""
from __future__ import annotations

import math
import random
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from camera_motion import nvenc_available

ROOT_DIR = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT_DIR / "assets" / "fonts"

PAPER_BG = (253, 253, 252)
WHITE = (255, 255, 255)
GRID_LINE = (232, 237, 242)
INK_DARK = (24, 30, 44)
ACCENT_INDIGO = (79, 70, 229)
ACCENT_ORANGE = (249, 115, 22)
ACCENT_TEAL = (14, 165, 233)
ACCENT_RED = (220, 38, 38)
ACCENT_GREEN = (22, 163, 74)
CARD_FILL = (246, 248, 252)


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        FONT_DIR / ("BeVietnamPro-Bold.ttf" if bold else "BeVietnamPro-Regular.ttf"),
        FONT_DIR / "BeVietnamPro-Bold.ttf",
        Path(r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\segoeuib.ttf"),
    ]
    for p in candidates:
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def _sample_organic(pts: list[tuple[float, float]], density: float = 18.0, seed: int = 1, wobble: float = 1.6) -> list[tuple[float, float]]:
    if len(pts) < 2:
        return list(pts)
    rng = random.Random(seed)
    out: list[tuple[float, float]] = []
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        steps = max(1, int(round(dist / max(4.0, density))))
        nx, ny = (-dy / dist, dx / dist) if dist > 1e-4 else (0.0, 0.0)
        for s in range(steps):
            t = s / float(steps)
            w = math.sin(t * math.pi) * rng.uniform(-wobble, wobble)
            out.append((x0 + dx * t + nx * w, y0 + dy * t + ny * w))
    out.append(pts[-1])
    return out


def _rounded_rect_pts(x0: float, y0: float, x1: float, y1: float, r: float = 28.0, seed: int = 1) -> list[tuple[float, float]]:
    pts = [
        (x0 + r, y0), (x1 - r, y0), (x1, y0 + r),
        (x1, y1 - r), (x1 - r, y1), (x0 + r, y1),
        (x0, y1 - r), (x0, y0 + r), (x0 + r, y0),
    ]
    return _sample_organic(pts, density=22.0, seed=seed, wobble=1.5)


def _arrow_strokes(x0: float, y0: float, x1: float, y1: float, color: tuple[int, int, int], width: int, seed: int = 1) -> list[dict[str, Any]]:
    dx, dy = x1 - x0, y1 - y0
    ang = math.atan2(dy, dx)
    hl = 24.0
    a1 = (x1 - hl * math.cos(ang - 0.55), y1 - hl * math.sin(ang - 0.55))
    a2 = (x1 - hl * math.cos(ang + 0.55), y1 - hl * math.sin(ang + 0.55))
    return [
        {"type": "line", "pts": _sample_organic([(x0, y0), (x1, y1)], density=18.0, seed=seed, wobble=1.3), "color": color, "width": width},
        {"type": "line", "pts": _sample_organic([a1, (x1, y1), a2], density=14.0, seed=seed + 7, wobble=1.0), "color": color, "width": width},
    ]


def _extract_labels(scene: dict[str, Any]) -> tuple[str, list[str], str]:
    raw_items = scene.get("diagram_items")
    if isinstance(raw_items, list):
        items = [str(x).strip() for x in raw_items if str(x).strip()][:4]
    else:
        items = []

    hw = scene.get("highlight_words")
    if not items:
        if isinstance(hw, dict):
            items = [str(k).strip() for k in hw.keys() if str(k).strip()][:3]
        elif isinstance(hw, list):
            items = [str(x).strip() for x in hw if str(x).strip()][:3]

    narration = str(scene.get("narration") or "").strip()
    words = [w for w in narration.split() if w]
    if not items:
        # Derive 3 clean short chunks from Vietnamese narration
        chunk = max(2, len(words) // 3) if len(words) >= 6 else max(1, len(words))
        for i in range(0, len(words), chunk):
            items.append(" ".join(words[i : i + chunk]).rstrip(".,!?;:"))
            if len(items) >= 3:
                break
    while len(items) < 3:
        items.append(["Bước 1", "Cơ chế", "Kết quả"][len(items)])

    title_words = words[:6]
    title = " ".join(title_words).rstrip(".,!?;:") + ("…" if len(words) > 6 else "")
    if not title:
        title = items[0]

    raw_dtype = str(scene.get("diagram_type") or "").strip().lower()
    if raw_dtype in {"flow_3step", "compare_vs", "callout", "checklist", "cycle"}:
        dtype = raw_dtype
    else:
        low = narration.lower()
        if any(k in low for k in ("khác", "không phải", "nhưng", "trái lại", "so với")):
            dtype = "compare_vs"
        elif any(k in low for k in ("bước", "đầu tiên", "thứ nhất", "thứ hai", "sau đó")):
            dtype = "flow_3step"
        elif any(k in low for k in ("vòng lặp", "quay lại", "lặp")):
            dtype = "cycle"
        elif any(k in low for k in ("kiểm tra", "mẹo", "nhớ", "tránh")):
            dtype = "checklist"
        else:
            dtype = "callout"
    return title, items, dtype


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    words = str(text or "").split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        test = f"{cur} {w}"
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_w:
            cur = test
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines[:3]


def _build_diagram_strokes(scene: dict[str, Any], width: int = 1080, height: int = 1920) -> tuple[list[dict[str, Any]], tuple[str, list[str], str]]:
    title, items, dtype = _extract_labels(scene)
    s_seed = abs(hash(str(scene.get("id") or title))) % 10000
    strokes: list[dict[str, Any]] = []

    # Top title banner underline (kept safely in y=130..1240 above ASS MarginV=600)
    strokes.append({"type": "text", "text": title, "x": width // 2, "y": 195, "size": 50, "color": INK_DARK, "max_w": 900})
    strokes.append({"type": "line", "pts": _sample_organic([(170, 265), (910, 265)], density=24, seed=s_seed + 1, wobble=2.0), "color": ACCENT_ORANGE, "width": 8})

    if dtype == "flow_3step":
        ys = [340, 625, 910]
        colors = [ACCENT_TEAL, ACCENT_INDIGO, ACCENT_ORANGE]
        for idx, (y0, col) in enumerate(zip(ys, colors)):
            strokes.append({"type": "fill_box", "box": (135, y0, 945, y0 + 185), "color": CARD_FILL})
            strokes.append({"type": "line", "pts": _rounded_rect_pts(135, y0, 945, y0 + 185, r=30, seed=s_seed + idx * 10), "color": INK_DARK, "width": 7})
            strokes.append({"type": "badge", "cx": 225, "cy": y0 + 92, "r": 46, "label": str(idx + 1), "color": col})
            strokes.append({"type": "text", "text": items[idx].upper(), "x": 605, "y": y0 + 92, "size": 42, "color": INK_DARK, "max_w": 590})
            if idx < 2:
                strokes.extend(_arrow_strokes(540, y0 + 195, 540, ys[idx + 1] - 10, col, 8, seed=s_seed + 50 + idx))

    elif dtype == "compare_vs":
        # Left card (Myth / X) vs Right card (Truth / Check)
        strokes.append({"type": "fill_box", "box": (80, 380, 505, 1080), "color": (254, 242, 242)})
        strokes.append({"type": "line", "pts": _rounded_rect_pts(80, 380, 505, 1080, r=32, seed=s_seed + 11), "color": ACCENT_RED, "width": 7})
        strokes.append({"type": "line", "pts": _sample_organic([(235, 460), (350, 575)], density=16, seed=s_seed + 12), "color": ACCENT_RED, "width": 12})
        strokes.append({"type": "line", "pts": _sample_organic([(350, 460), (235, 575)], density=16, seed=s_seed + 13), "color": ACCENT_RED, "width": 12})
        strokes.append({"type": "text", "text": items[0], "x": 292, "y": 780, "size": 40, "color": INK_DARK, "max_w": 360})

        strokes.append({"type": "fill_box", "box": (575, 380, 1000, 1080), "color": (240, 253, 244)})
        strokes.append({"type": "line", "pts": _rounded_rect_pts(575, 380, 1000, 1080, r=32, seed=s_seed + 14), "color": ACCENT_GREEN, "width": 7})
        strokes.append({"type": "line", "pts": _sample_organic([(725, 520), (775, 575), (865, 460)], density=16, seed=s_seed + 15), "color": ACCENT_GREEN, "width": 12})
        strokes.append({"type": "text", "text": items[1], "x": 787, "y": 780, "size": 40, "color": INK_DARK, "max_w": 360})

        strokes.append({"type": "badge", "cx": 540, "cy": 725, "r": 50, "label": "VS", "color": ACCENT_ORANGE})

    elif dtype == "checklist":
        for idx in range(3):
            y0 = 365 + idx * 255
            strokes.append({"type": "fill_box", "box": (110, y0, 970, y0 + 185), "color": CARD_FILL})
            strokes.append({"type": "line", "pts": _rounded_rect_pts(110, y0, 970, y0 + 185, r=26, seed=s_seed + 20 + idx), "color": INK_DARK, "width": 6})
            strokes.append({"type": "line", "pts": _rounded_rect_pts(155, y0 + 52, 235, y0 + 132, r=14, seed=s_seed + 30 + idx), "color": ACCENT_GREEN, "width": 6})
            strokes.append({"type": "line", "pts": _sample_organic([(172, y0 + 92), (192, y0 + 112), (222, y0 + 70)], density=12, seed=s_seed + 40 + idx), "color": ACCENT_GREEN, "width": 9})
            strokes.append({"type": "text", "text": items[idx], "x": 600, "y": y0 + 92, "size": 40, "color": INK_DARK, "max_w": 640})

    elif dtype == "cycle":
        nodes = [(540, 420, ACCENT_INDIGO), (810, 920, ACCENT_TEAL), (270, 920, ACCENT_ORANGE)]
        for idx, (cx, cy, col) in enumerate(nodes):
            strokes.append({"type": "fill_box", "box": (cx - 195, cy - 90, cx + 195, cy + 90), "color": CARD_FILL})
            strokes.append({"type": "line", "pts": _rounded_rect_pts(cx - 195, cy - 90, cx + 195, cy + 90, r=32, seed=s_seed + 60 + idx), "color": col, "width": 7})
            strokes.append({"type": "text", "text": items[idx], "x": cx, "y": cy, "size": 36, "color": INK_DARK, "max_w": 330})
        strokes.extend(_arrow_strokes(690, 520, 775, 815, ACCENT_INDIGO, 7, seed=s_seed + 71))
        strokes.extend(_arrow_strokes(600, 925, 480, 925, ACCENT_TEAL, 7, seed=s_seed + 72))
        strokes.extend(_arrow_strokes(305, 815, 395, 520, ACCENT_ORANGE, 7, seed=s_seed + 73))

    else:  # callout (big central idea box + 2 radiating notes)
        strokes.append({"type": "fill_box", "box": (175, 355, 905, 605), "color": (238, 242, 255)})
        strokes.append({"type": "line", "pts": _rounded_rect_pts(175, 355, 905, 605, r=38, seed=s_seed + 81), "color": ACCENT_INDIGO, "width": 8})
        strokes.append({"type": "text", "text": items[0].upper(), "x": 540, "y": 480, "size": 48, "color": ACCENT_INDIGO, "max_w": 640})
        strokes.extend(_arrow_strokes(380, 620, 290, 760, ACCENT_TEAL, 7, seed=s_seed + 82))
        strokes.extend(_arrow_strokes(700, 620, 790, 760, ACCENT_ORANGE, 7, seed=s_seed + 83))

        for bx, col, label, sd in ((95, ACCENT_TEAL, items[1], 84), (565, ACCENT_ORANGE, items[2], 85)):
            strokes.append({"type": "fill_box", "box": (bx, 780, bx + 420, 1080), "color": CARD_FILL})
            strokes.append({"type": "line", "pts": _rounded_rect_pts(bx, 780, bx + 420, 1080, r=28, seed=s_seed + sd), "color": col, "width": 7})
            strokes.append({"type": "text", "text": label, "x": bx + 210, "y": 930, "size": 38, "color": INK_DARK, "max_w": 360})

    return strokes, (title, items, dtype)


def _create_paper_canvas(width: int = 1080, height: int = 1920) -> Image.Image:
    canvas = Image.new("RGB", (width, height), PAPER_BG)
    d = ImageDraw.Draw(canvas)
    step = 60
    for x in range(0, width, step):
        d.line((x, 0, x, height), fill=GRID_LINE, width=1)
    for y in range(0, height, step):
        d.line((0, y, width, y), fill=GRID_LINE, width=1)
    return canvas


def _draw_pen_tip(draw: ImageDraw.ImageDraw, x: float, y: float) -> None:
    # Minimal angled black ink pen cursor tracking active stroke
    body = [(x, y), (x + 26, y - 44), (x + 56, y - 28), (x + 14, y + 6)]
    draw.polygon(body, fill=INK_DARK, outline=WHITE)
    draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=ACCENT_ORANGE)


def _paint_whiteboard_frame(
    base_canvas: Image.Image,
    strokes: list[dict[str, Any]],
    progress: float,
    show_pen: bool = True,
) -> Image.Image:
    frame = base_canvas.copy()
    d = ImageDraw.Draw(frame)
    n = max(1, len(strokes))
    total_pos = max(0.0, min(1.0, progress)) * n
    pen_pos: tuple[float, float] | None = None

    for idx, st in enumerate(strokes):
        local_p = max(0.0, min(1.0, total_pos - idx))
        if local_p <= 0.0:
            break
        kind = st["type"]
        if kind == "fill_box":
            if local_p >= 0.4:
                x0, y0, x1, y1 = st["box"]
                d.rounded_rectangle((x0, y0, x1, y1), radius=28, fill=st["color"])
        elif kind == "line":
            pts = st["pts"]
            if len(pts) >= 2:
                k = max(2, int(round(local_p * len(pts))))
                sub = pts[:k]
                d.line(sub, fill=st["color"], width=st["width"], joint="curve")
                if local_p < 1.0:
                    pen_pos = sub[-1]
        elif kind == "badge":
            if local_p >= 0.2:
                cx, cy, r = st["cx"], st["cy"], st["r"]
                sc = min(1.0, local_p * 1.4)
                rr = int(round(r * sc))
                d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=st["color"], outline=INK_DARK, width=6)
                font = _load_font(int(round(r * 0.85 * sc)), bold=True)
                bbox = d.textbbox((0, 0), st["label"], font=font)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                d.text((cx - tw / 2, cy - th / 2 - 4), st["label"], fill=WHITE, font=font)
        elif kind == "text":
            txt = st["text"]
            font = _load_font(st["size"], bold=True)
            lines = _wrap_text(d, txt, font, st["max_w"])
            line_h = int(st["size"] * 1.24)
            start_y = st["y"] - (len(lines) * line_h) // 2
            revealed_chars = max(1, int(round(len(txt) * min(1.0, local_p * 1.15))))
            left = revealed_chars
            for li, line in enumerate(lines):
                if left <= 0:
                    break
                part = line[:left]
                left -= len(line) + 1
                bbox = d.textbbox((0, 0), line, font=font)
                lx = st["x"] - (bbox[2] - bbox[0]) / 2
                ly = start_y + li * line_h
                d.text((lx, ly), part, fill=st["color"], font=font)
                if local_p < 0.99:
                    pb = d.textbbox((0, 0), part, font=font)
                    pen_pos = (lx + (pb[2] - pb[0]), ly + line_h * 0.65)

    if show_pen and pen_pos is not None and progress < 0.99:
        _draw_pen_tip(d, pen_pos[0], pen_pos[1])
    return frame


def render_whiteboard_still(scene: dict[str, Any], out_png: Path, width: int = 1080, height: int = 1920) -> Path:
    """Render completed whiteboard frame PNG ($0 zero-API Storyboard preview)."""
    from phase2_common import safe_replace_file

    base = _create_paper_canvas(width, height)
    strokes, _ = _build_diagram_strokes(scene, width, height)
    img = _paint_whiteboard_frame(base, strokes, progress=1.0, show_pen=False)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_png.with_suffix(".wb.tmp.png")
    img.save(tmp, format="PNG")
    safe_replace_file(tmp, out_png)
    return out_png


def render_whiteboard_clip(
    ffmpeg_bin: str,
    scene: dict[str, Any],
    out_mp4: Path,
    frames: int,
    word_timestamps: list[dict[str, Any]] | None = None,  # noqa: ARG001
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Path:
    """Render 30fps SerialPen organic whiteboard live-drawing MP4 ($0 zero-API)."""
    base = _create_paper_canvas(width, height)
    strokes, _ = _build_diagram_strokes(scene, width, height)
    draw_end_frame = max(1, int(round(frames * 0.80)))

    def _encode(force_cpu: bool = False) -> tuple[int, bytes]:
        use_nvenc = (not force_cpu) and nvenc_available(ffmpeg_bin)
        codec_args = (
            ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "18"]
            if use_nvenc
            else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"]
        )
        cmd = [
            ffmpeg_bin, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
            *codec_args, "-pix_fmt", "yuv420p", "-an", str(out_mp4),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        stderr = b""
        try:
            assert proc.stdin is not None
            final_bytes: bytes | None = None
            for i in range(frames):
                if i >= draw_end_frame:
                    if final_bytes is None:
                        final_bytes = _paint_whiteboard_frame(base, strokes, 1.0, show_pen=False).tobytes()
                    raw = final_bytes
                else:
                    u = i / float(max(1, draw_end_frame))
                    raw = _paint_whiteboard_frame(base, strokes, u, show_pen=True).tobytes()
                try:
                    proc.stdin.write(raw)
                except BrokenPipeError:
                    break
        except BaseException:
            proc.kill()
            raise
        finally:
            if proc.stdin is not None:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            if proc.stderr is not None:
                stderr = proc.stderr.read()
                proc.stderr.close()
            rc = proc.wait()
        return rc, stderr

    rc, stderr = _encode(force_cpu=False)
    if rc != 0:
        rc, stderr = _encode(force_cpu=True)
    if rc != 0:
        raise RuntimeError(f"Whiteboard encode failed: {stderr.decode('utf-8', errors='replace')[-800:]}")
    return out_mp4
