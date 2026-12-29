"""Static Shorts framing check for unsaved Storyboard drafts."""
from __future__ import annotations

import base64
import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from stickman_compositor import (
    SAFE_ZONE_X_MIN_RATIO, SAFE_ZONE_X_MAX_RATIO, SAFE_ZONE_Y_MIN_RATIO, SAFE_ZONE_Y_MAX_RATIO,
    fit_cover_rgba, render_stickman_rgba, resolve_scene_characters, scene_lighting,
)
from stickman_layout import face_box, placements


def _overlap(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def _captions(scene: dict, width: int, height: int, meta: dict | None = None):
    from render_short import ASSETS_FONTS_DIR, _build_subtitle_chunks, fit_subtitle_lines, resolve_subtitle_y_ratio

    text = scene.get("subtitle_text") or scene.get("narration") or ""
    words = [{"text": word, "startSec": i * .3, "endSec": (i + 1) * .3}
             for i, word in enumerate(text.replace("|", " | ").split())]
    chunks = _build_subtitle_chunks([meta or {**scene, "subtitle_text": text, "words": words}])
    ratio = (meta or {}).get("subtitle_y_ratio")
    if ratio is None:
        ratio = scene.get("subtitle_y_ratio")
    if ratio is None:
        ratio = resolve_subtitle_y_ratio(meta or scene)
    for chunk in chunks:
        tokens = [w["text"] for w in chunk["words"]]
        lines, size = fit_subtitle_lines(tokens, tokens)
        lines = lines.split(r"\N")
        try:
            font = ImageFont.truetype(str(ASSETS_FONTS_DIR / "BeVietnamPro-ExtraBold.ttf"), round(size * width / 1080))
        except OSError:
            font = ImageFont.load_default(size=round(size * width / 1080))
        line_h = round(size * width / 1080 * 1.28)
        span = max(font.getlength(line) for line in lines)
        extent = round(span * .54 + 5)
        y = round(height * ratio) if ratio is not None else round(height * (1 - 360 / 1920)) - line_h * len(lines) // 2
        half = line_h * len(lines) // 2 + 4
        yield (width // 2 - extent, y - half, width // 2 + extent, y + half), lines, font, line_h


def _camera_face_samples(face, motion, width, height):
    # shortcut: approximate the three camera landmarks, use tracked frame boxes for pixel-level QA.
    zoom = {"static": 1, "slow_zoom_in": 1.08, "punch_in": 1.15, "arc_dolly_in": 1.16,
            "shake": 1.14, "punch_shake": 1.16, "tail_zoom": 1.06}.get(motion, 1.18)
    for t in (0, .5, 1):
        scale = 1 + (zoom - 1) * (1 - t if motion == "zoom_out" else t)
        offset = 0
        if motion in ("pan_left", "pan_right"):
            scale = zoom
            offset = width * (zoom - 1) * (t - .5) * (1 if motion == "pan_left" else -1)
        cx, cy = width / 2, height / 2
        yield tuple(round((v - (cy if i % 2 else cx)) * scale + (cy if i % 2 else cx)
                          + (0 if i % 2 else offset)) for i, v in enumerate(face))


def _motion_warning(scene, faces, captions, width, height):
    motion = (scene.get("visual") or {}).get("motion") or scene.get("motion", "zoom_in")
    for face in faces:
        for sample in _camera_face_samples(face, motion, width, height):
            if any(_overlap(c[0], sample) for c in captions):
                return True
    return False


def has_caption_risk(project, scene, meta):
    width, height = 540, 960
    captions = list(_captions(scene, width, height, meta))
    if not captions:
        return False
    chars = resolve_scene_characters(project, scene)
    regions = []
    for spec, pos in zip(chars, placements(chars, scene.get("shot_type"), scene.get("ground_level_ratio"), width, height, scene.get("camera_angle"))):
        if spec["crowd"]:
            continue
        sprite = render_stickman_rgba(spec, target_height=pos.height, supersample=1)
        x, y = pos.x - sprite.width // 2, pos.top(sprite.height, height)
        # Include the hands and held objects, but exclude transparent sprite padding.
        bounds = sprite.getchannel("A").point(lambda a: 255 if a > 32 else 0).getbbox()
        if bounds:
            left, top, right, bottom = bounds
            regions.append((x + left, y + top, x + right, y + bottom))
    return _motion_warning(scene, regions, captions, width, height)


def preview_shorts(project: dict, scene: dict, background: Path) -> dict:
    width, height = 540, 960
    chars = resolve_scene_characters(project, scene)
    has_bg = background.is_file()
    if has_bg:
        with Image.open(background) as source:
            frame = fit_cover_rgba(source, width, height)
    else:
        frame = Image.new("RGBA", (width, height), "#E2E8F0")
    lighting = scene_lighting(frame, chars)
    safe = (round(width * SAFE_ZONE_X_MIN_RATIO), round(height * SAFE_ZONE_Y_MIN_RATIO),
            round(width * SAFE_ZONE_X_MAX_RATIO), round(height * SAFE_ZONE_Y_MAX_RATIO))
    warnings = []
    faces = []
    silhouettes = []
    for spec, pos in zip(chars, placements(chars, scene.get("shot_type"), scene.get("ground_level_ratio"), width, height, scene.get("camera_angle"))):
        sprite = render_stickman_rgba(spec, target_height=pos.height, supersample=2,
                                     lighting=lighting, talk_open=spec["is_speaking"])
        x, y = pos.x - sprite.width // 2, pos.top(sprite.height, height)
        if not spec["crowd"]:
            face = face_box(sprite, x, y)
            silhouettes.append((sprite.getchannel("A"), x, y))
            if face[0] < safe[0] or face[2] > safe[2] or face[1] < safe[1] or face[3] > safe[3]:
                warnings.append("Mặt nhân vật có thể bị giao diện Shorts che. Đổi vị trí hoặc góc máy.")
            for other in faces:
                box = sprite.getchannel("A").crop((other[0] - x, other[1] - y, other[2] - x, other[3] - y))
                if box.getbbox() or _overlap(face, other):
                    warnings.append("Hai nhân vật che mặt nhau. Đặt một người bên trái và một người bên phải.")
            faces.append(face)
        frame.alpha_composite(sprite, (x, y))

    draw = ImageDraw.Draw(frame)
    draw.rectangle(safe, outline="#4F46E5", width=3)
    captions = list(_captions(scene, width, height))
    if captions:
        def covers_face(caption):
            return any(_overlap(caption[0], face) for face in faces)

        if any(covers_face(c) for c in captions):
            warnings.append("Phụ đề che mặt nhân vật. Hãy đổi độ cao phụ đề hoặc góc máy.")
        elif _motion_warning(scene, faces, captions, width, height):
            warnings.append("Phụ đề có thể che mặt khi camera chuyển động. Kiểm tra bản xem thử.")
        elif any(alpha.crop((l - x, t - y, r - x, b - y)).getbbox()
                 for alpha, x, y in silhouettes for (l, t, r, b), *_ in captions):
            warnings.append("Phụ đề che thân, tay hoặc đạo cụ. Hãy đổi độ cao phụ đề hoặc góc máy.")
        if any(b[0] < safe[0] or b[2] > safe[2] or b[1] < safe[1] or b[3] > safe[3] for b, *_ in captions):
            warnings.append("Phụ đề có thể bị nút hoặc tiêu đề Shorts che. Hãy rút ngắn câu hoặc đổi độ cao.")
        box, lines, font, line_h = max(captions, key=lambda c: (covers_face(c), c[0][2] - c[0][0]))
        cy = (box[1] + box[3]) // 2
        for index, line in enumerate(lines):
            draw.text((width // 2, cy + (index - (len(lines) - 1) / 2) * line_h), line,
                      font=font, fill="white", anchor="mm", stroke_width=3, stroke_fill="black")
    out = io.BytesIO()
    frame.convert("RGB").resize((360, 640), Image.Resampling.LANCZOS).save(out, format="JPEG", quality=88)
    return {"image": "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii"),
            "has_background": has_bg, "warnings": list(dict.fromkeys(warnings))}
