"""Generate visual QA grids for Module 1 (14 characters) and Module 2 (8 true views)."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from stickman_archetypes import ARCHETYPES
from stickman_compositor import CHARACTER_VIEWS_8, render_stickman_rgba

BG_CARD = (18, 34, 52, 255)
BG_SHEET = (10, 18, 30, 255)
BORDER = (51, 82, 118, 255)
LABEL_BG = (12, 22, 36, 230)
TEXT_COL = (241, 245, 249, 255)
ACCENT = (249, 115, 22, 255)


def _load_font(size: int = 18) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for cand in (
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ):
        if cand.is_file():
            return ImageFont.truetype(str(cand), size=size)
    return ImageFont.load_default()


def _make_card(label: str, sp: Image.Image, cw: int = 260, ch: int = 340, font=None, accent: bool = False) -> Image.Image:
    card = Image.new("RGBA", (cw, ch), BG_CARD)
    d = ImageDraw.Draw(card)
    # Subtle studio floor line & glow matching dark navy shorts palette
    floor_y = int(ch * 0.84)
    d.line((18, floor_y, cw - 18, floor_y), fill=(48, 74, 106, 180), width=2)
    d.ellipse((cw * 0.25, floor_y - 8, cw * 0.75, floor_y + 10), fill=(8, 14, 24, 120))
    fit = ImageOps.contain(sp, (cw - 24, ch - 68), Image.Resampling.LANCZOS)
    px = (cw - fit.width) // 2
    py = floor_y - int(fit.height * 0.94)
    card.alpha_composite(fit, (px, max(40, py)))
    # Top label pill
    d.rounded_rectangle((10, 8, cw - 10, 36), radius=8, fill=LABEL_BG, outline=ACCENT if accent else BORDER, width=2)
    tw = d.textlength(label, font=font)
    d.text(((cw - tw) / 2, 12), label, fill=TEXT_COL, font=font)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=12, outline=ACCENT if accent else BORDER, width=2)
    return card


def main() -> None:
    out_dir = ROOT / "docs" / "qa_2d"
    out_dir.mkdir(parents=True, exist_ok=True)
    font = _load_font(16)
    title_font = _load_font(26)

    # 1. Module 1: 14 archetypes (2 rows x 7 cols)
    cast_ids = list(ARCHETYPES.keys())
    cw, ch, gap, pad, hdr = 250, 330, 14, 24, 60
    cols, rows = 7, 2
    sheet1 = Image.new("RGBA", (pad * 2 + cols * cw + (cols - 1) * gap, hdr + pad + rows * ch + (rows - 1) * gap), BG_SHEET)
    d1 = ImageDraw.Draw(sheet1)
    d1.text((pad, 16), "MODULE 1 — 14 NHÂN VẬT (CỔ TRẮNG · TAY ÁO DÀI + BO CHUN · CEL-SHADING · RIM LIGHT · CROWD_NPC)", fill=TEXT_COL, font=title_font)
    for idx, cid in enumerate(cast_ids):
        r, c = divmod(idx, cols)
        sp = render_stickman_rgba(
            {"character_archetype": cid, "pose": "standing", "expression": "neutral", "view_id": "front"},
            target_height=340, supersample=3,
        )
        card = _make_card(cid, sp, cw=cw, ch=ch, font=font, accent=(cid in {"host_cam", "crowd_npc", "villain_dark"}))
        sheet1.alpha_composite(card, (pad + c * (cw + gap), hdr + r * (ch + gap)))
    out1 = out_dir / "module1_cast_14_grid.png"
    sheet1.convert("RGB").save(out1, "PNG")

    # 2. Module 2: 8 true views of host_cam (2x4) + verification strip of boss_suit & villain_dark
    cols2, rows2 = 4, 3
    cw2, ch2 = 270, 350
    sheet2 = Image.new("RGBA", (pad * 2 + cols2 * cw2 + (cols2 - 1) * gap, hdr + pad + rows2 * ch2 + (rows2 - 1) * gap), BG_SHEET)
    d2 = ImageDraw.Draw(sheet2)
    d2.text((pad, 16), "MODULE 2 — 8 GÓC XOAY THẬT (host_cam + kiểm chứng boss_suit & villain_dark)", fill=TEXT_COL, font=title_font)
    for idx, vid in enumerate(CHARACTER_VIEWS_8):
        r, c = divmod(idx, cols2)
        sp = render_stickman_rgba(
            {"character_archetype": "host_cam", "pose": "standing", "expression": "neutral", "view_id": vid},
            target_height=340, supersample=3,
        )
        card = _make_card(f"host_cam · {vid}", sp, cw=cw2, ch=ch2, font=font, accent=(vid in {"side_left", "side_right", "back"}))
        sheet2.alpha_composite(card, (pad + c * (cw2 + gap), hdr + r * (ch2 + gap)))

    extras = [
        ("boss_suit · side_right", "boss_suit", "side_right"),
        ("boss_suit · back", "boss_suit", "back"),
        ("villain_dark · side_left", "villain_dark", "side_left"),
        ("villain_dark · back", "villain_dark", "back"),
    ]
    for c, (label, cid, vid) in enumerate(extras):
        sp = render_stickman_rgba(
            {"character_archetype": cid, "pose": "standing", "expression": "neutral", "view_id": vid},
            target_height=340, supersample=3,
        )
        card = _make_card(label, sp, cw=cw2, ch=ch2, font=font)
        sheet2.alpha_composite(card, (pad + c * (cw2 + gap), hdr + 2 * (ch2 + gap)))
    out2 = out_dir / "module2_views_8_grid.png"
    sheet2.convert("RGB").save(out2, "PNG")
    print(f"SAVED: {out1}")
    print(f"SAVED: {out2}")


if __name__ == "__main__":
    main()
