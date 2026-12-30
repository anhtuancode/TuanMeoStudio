"""Generate visual QA grids for Module 3 (32 expressions), Module 4 (key actions),
Module 5 (6 showcase locations), and Module 6 (18 cel-shaded props)."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from actions_2d import PROPS_18, draw_readable_prop
from expressions_2d import EXPRESSIONS_32
from locations_2d import render_location_bg
from stage_2d import rig_frame
from stickman_compositor import render_stickman_rgba

BG_CARD = (18, 34, 52, 255)
BG_SHEET = (10, 18, 30, 255)
BORDER = (51, 82, 118, 255)
ACCENT = (249, 115, 22, 255)
LABEL_BG = (12, 22, 36, 230)
TEXT_COL = (241, 245, 249, 255)


def _font(size: int = 16) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arial.ttf"):
        if Path(p).is_file():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def _frame_card(label: str, img: Image.Image, cw: int, ch: int, fnt, accent: bool = False) -> Image.Image:
    card = Image.new("RGBA", (cw, ch), BG_CARD)
    d = ImageDraw.Draw(card)
    fit = ImageOps.contain(img.convert("RGBA"), (cw - 16, ch - 46), Image.Resampling.LANCZOS)
    card.alpha_composite(fit, ((cw - fit.width) // 2, 38 + (ch - 44 - fit.height) // 2))
    d.rounded_rectangle((8, 6, cw - 8, 32), radius=7, fill=LABEL_BG, outline=ACCENT if accent else BORDER, width=2)
    tw = d.textlength(label, font=fnt)
    d.text(((cw - tw) / 2, 10), label, fill=TEXT_COL, font=fnt)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=10, outline=ACCENT if accent else BORDER, width=2)
    return card


def main() -> None:
    out_dir = ROOT / "docs" / "qa_2d"
    out_dir.mkdir(parents=True, exist_ok=True)
    fnt = _font(15)
    tfnt = _font(25)
    gap, pad, hdr = 12, 20, 56

    # --- MODULE 3: 32 expressions (4 rows x 8 cols, head zoomed nicely) ---
    cw, ch, cols, rows = 200, 225, 8, 4
    s3 = Image.new("RGBA", (pad * 2 + cols * cw + (cols - 1) * gap, hdr + pad + rows * ch + (rows - 1) * gap), BG_SHEET)
    ImageDraw.Draw(s3).text((pad, 14), "MODULE 3 — 32 BIỂU CẢM PHÓNG ĐẠI (host_cam · CẬN KHUÔN MẶT · TƯƠNG PHẢN CAO)", fill=TEXT_COL, font=tfnt)
    highlight_expr = {"focused", "bored", "startled", "shocked", "jaw_drop", "frozen", "blushing_mad", "angry_purple", "embarrassed", "slumped"}
    for i, expr in enumerate(EXPRESSIONS_32):
        r, c = divmod(i, cols)
        sp = render_stickman_rgba(
            {"character_archetype": "host_cam", "pose": "standing", "expression": expr, "view_id": "front"},
            target_height=340, supersample=3,
        )
        # Crop cleanly around head + collar/upper shoulders for crisp mobile readability check
        w, h = sp.size
        crop = sp.crop((int(w * 0.14), int(h * 0.11), int(w * 0.86), int(h * 0.62)))
        card = _frame_card(expr, crop, cw, ch, fnt, accent=(expr in highlight_expr))
        s3.alpha_composite(card, (pad + c * (cw + gap), hdr + r * (ch + gap)))
    p3 = out_dir / "module3_expressions_32_grid.png"
    s3.convert("RGB").save(p3, "PNG")

    # --- MODULE 4: 15 key actions (3 rows x 5 cols) ---
    key_actions = [
        "walk", "run", "sprint", "jump", "slump_collapse",
        "cross_arms", "clutch_wallet", "drink", "use_phone", "count_money",
        "hands_on_head", "check_watch", "carry_bags", "drive_car", "flee",
    ]
    base_sp = render_stickman_rgba(
        {"character_archetype": "host_cam", "_rig_body": True, "pose": "standing", "expression": "neutral"},
        target_height=210, supersample=3,
    )
    cw4, ch4, cols4, rows4 = 250, 290, 5, 3
    s4 = Image.new("RGBA", (pad * 2 + cols4 * cw4 + (cols4 - 1) * gap, hdr + pad + rows4 * ch4 + (rows4 - 1) * gap), BG_SHEET)
    ImageDraw.Draw(s4).text((pad, 14), "MODULE 4 — 15 HÀNH ĐỘNG TIÊU BIỂU (LEAN · SPEED/GLOOM LINES · TAY ÁO DÀI · PROP +22%)", fill=TEXT_COL, font=tfnt)
    for i, act in enumerate(key_actions):
        r, c = divmod(i, cols4)
        tile = Image.new("RGBA", (240, 270), BG_CARD)
        d = ImageDraw.Draw(tile)
        d.line((16, 232, 224, 232), fill=(51, 82, 118, 180), width=2)
        actor = {"id": "host", "character_archetype": "host_cam", "pose": "sitting" if act == "drive_car" else "standing",
                 "facing": "right", "world_x": 0.0, "world_y": 98.0, "prop": "none"}
        scene = {"action_tracks": [{"actor": "host", "action": act, "start": 0.0, "end": 1.0}]}
        rig_frame(tile, base_sp, actor, scene, 0.5)
        card = _frame_card(act, tile, cw4, ch4, fnt, accent=(act in {"run", "sprint", "jump", "slump_collapse", "cross_arms", "clutch_wallet"}))
        s4.alpha_composite(card, (pad + c * (cw4 + gap), hdr + r * (ch4 + gap)))
    p4 = out_dir / "module4_actions_key_grid.png"
    s4.convert("RGB").save(p4, "PNG")

    # --- MODULE 5: 6 showcase locations (2 rows x 3 cols) ---
    locs_6 = ["bedroom", "living_room", "kitchen", "office_open", "city_street", "restaurant"]
    cw5, ch5, cols5, rows5 = 300, 520, 3, 2
    s5 = Image.new("RGBA", (pad * 2 + cols5 * cw5 + (cols5 - 1) * gap, hdr + pad + rows5 * ch5 + (rows5 - 1) * gap), BG_SHEET)
    ImageDraw.Draw(s5).text((pad, 14), "MODULE 5 — 6 BỐI CẢNH 3 LỚP (ĐẠO CỤ · ÁNH SÁNG · y=79%)", fill=TEXT_COL, font=tfnt)
    for i, lid in enumerate(locs_6):
        r, c = divmod(i, cols5)
        bg = render_location_bg(lid, "wide", "cool_studio", width=360, height=640, blur_radius=2.0).convert("RGBA")
        # Composite faint mascot silhouette check at ground_level_ratio = 0.79 to confirm scale & contrast
        host = render_stickman_rgba({"character_archetype": "host_cam", "pose": "standing", "expression": "neutral"},
                                    target_height=220, supersample=2)
        bg.alpha_composite(host, (int(360 * 0.62), int(640 * 0.79 - host.height * 0.94)))
        card = _frame_card(lid, bg, cw5, ch5, fnt)
        s5.alpha_composite(card, (pad + c * (cw5 + gap), hdr + r * (ch5 + gap)))
    p5 = out_dir / "module5_locations_6_grid.png"
    s5.convert("RGB").save(p5, "PNG")

    # --- MODULE 6: 18 cel-shaded props (3 rows x 6 cols) ---
    cw6, ch6, cols6, rows6 = 220, 220, 6, 3
    s6 = Image.new("RGBA", (pad * 2 + cols6 * cw6 + (cols6 - 1) * gap, hdr + pad + rows6 * ch6 + (rows6 - 1) * gap), BG_SHEET)
    ImageDraw.Draw(s6).text((pad, 14), "MODULE 6 — 18 ĐẠO CỤ CEL-SHADING (10 ĐẠO CỤ CŨ NÂNG CẤP + 8 ĐẠO CỤ MỚI)", fill=TEXT_COL, font=tfnt)
    new_8 = {"cup_sml", "price_tag", "stamp_red", "magnifying_glass", "megaphone", "stopwatch", "brain_bulb", "calendar_alert"}
    for i, pid in enumerate(PROPS_18):
        r, c = divmod(i, cols6)
        tile = Image.new("RGBA", (220, 200), BG_CARD)
        d = ImageDraw.Draw(tile)
        d.ellipse((46, 140, 174, 170), fill=(10, 18, 30, 180))
        draw_readable_prop(d, pid, 110.0, 102.0, 660.0, 1, "#0f172a", 4)
        card = _frame_card(pid, tile, cw6, ch6, fnt, accent=(pid in new_8))
        s6.alpha_composite(card, (pad + c * (cw6 + gap), hdr + r * (ch6 + gap)))
    p6 = out_dir / "module6_props_18_grid.png"
    s6.convert("RGB").save(p6, "PNG")

    for p in (p3, p4, p5, p6):
        print(f"SAVED: {p}")


if __name__ == "__main__":
    main()
